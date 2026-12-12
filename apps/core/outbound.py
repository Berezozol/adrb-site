"""Outgoing HTTP of the data sources (ADR 0013): public addresses only, no environment proxy,
no compressed responses.

Every source client builds its ``httpx.Client`` through ``make_source_http_client``. With
``public_only`` the connection layer resolves the host name once, refuses the connection if any
address is not public and connects to the very address it checked (no DNS rebinding window).
TLS still runs against the host name from the URL, so SNI and certificate checks are unchanged.
"""

from __future__ import annotations

import ipaddress
import socket
import ssl
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import httpcore
import httpx

IDENTITY_ENCODING = "identity"
# httpx defaults (httpx._config.DEFAULT_LIMITS), spelled out so both branches match.
DEFAULT_LIMITS = httpx.Limits(
    max_connections=100, max_keepalive_connections=20, keepalive_expiry=5.0
)


class BlockedAddressError(Exception):
    """The host name resolves to an address that is not public. Not a network error: no retry."""

    def __init__(self, host: str, addresses: Sequence[str] = ()) -> None:
        super().__init__(f"{host} resolves to a non-public address")
        self.host = host
        self.addresses = tuple(addresses)


def resolve_host(host: str, port: int) -> list[str]:
    """Unique IP addresses of ``host`` in the order of the resolver's answer.

    A module attribute on purpose: tests replace ``apps.core.outbound.resolve_host``.
    """
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses: list[str] = []
    for info in infos:
        address = str(info[4][0])
        if address not in addresses:
            addresses.append(address)
    return addresses


def is_public_address(ip: str) -> bool:
    """True for a globally routable unicast address; False for anything else, even non-IP text."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address):
        if any(address in network for network in _ALWAYS_BLOCKED_V6):
            return False
        embedded = _embedded_ipv4(address)
        if embedded is not None:
            return is_public_address(str(embedded))
    return address.is_global and not address.is_multicast


_ALWAYS_BLOCKED_V6 = (
    ipaddress.ip_network("64:ff9b:1::/48"),  # local-use NAT64
    ipaddress.ip_network("2001::/32"),  # Teredo
    ipaddress.ip_network("fec0::/10"),  # deprecated site-local
)
_SIIT = ipaddress.ip_network("::ffff:0:0:0/96")
_NAT64 = ipaddress.ip_network("64:ff9b::/96")
_IPV4_COMPATIBLE = ipaddress.ip_network("::/96")
_SIX_TO_FOUR = ipaddress.ip_network("2002::/16")


def _embedded_ipv4(address: ipaddress.IPv6Address) -> ipaddress.IPv4Address | None:
    """The IPv4 address carried inside an IPv6 one (mapped, SIIT, NAT64, compatible, 6to4)."""
    if address.ipv4_mapped is not None:
        return address.ipv4_mapped
    packed = int(address)
    if address in _SIX_TO_FOUR:
        return ipaddress.IPv4Address((packed >> 80) & 0xFFFFFFFF)
    if address in _SIIT or address in _NAT64 or address in _IPV4_COMPATIBLE:
        return ipaddress.IPv4Address(packed & 0xFFFFFFFF)
    return None


class PublicOnlyNetworkBackend(httpcore.SyncBackend):
    """Network backend that refuses to connect to non-public addresses."""

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[Any] | None = None,
    ) -> httpcore.NetworkStream:
        try:
            addresses = resolve_host(host, port)
        except socket.gaierror as exc:
            raise httpcore.ConnectError(f"cannot resolve {host}: {exc}") from exc
        if not addresses:
            raise httpcore.ConnectError(f"cannot resolve {host}")
        if not all(is_public_address(address) for address in addresses):
            raise BlockedAddressError(host, addresses)
        last_error: httpcore.ConnectError | None = None
        for address in addresses:
            try:
                return super().connect_tcp(
                    address,
                    port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except httpcore.ConnectError as exc:
                last_error = exc
        assert last_error is not None  # noqa: S101 - addresses is not empty
        raise last_error


class PublicOnlyTransport(httpx.HTTPTransport):
    """``HTTPTransport`` whose connection pool uses ``PublicOnlyNetworkBackend``.

    httpx has no public parameter for a network backend, so the pool built by the parent is
    replaced; ``pyproject.toml`` pins ``httpx<0.29`` for this reason (ADR 0013).
    """

    def __init__(
        self,
        verify: ssl.SSLContext | str | bool = True,
        cert: Any = None,
        http1: bool = True,
        http2: bool = False,
        limits: httpx.Limits = DEFAULT_LIMITS,
        uds: str | None = None,
        local_address: str | None = None,
        retries: int = 0,
        socket_options: Iterable[Any] | None = None,
    ) -> None:
        # No ``proxy`` parameter on purpose: a proxy would bypass the address check.
        super().__init__(
            verify=verify,
            cert=cert,
            trust_env=False,
            http1=http1,
            http2=http2,
            limits=limits,
            uds=uds,
            local_address=local_address,
            retries=retries,
            socket_options=socket_options,
        )
        self._pool.close()
        self._pool = httpcore.ConnectionPool(
            ssl_context=httpx.create_ssl_context(verify=verify, cert=cert, trust_env=False),
            max_connections=limits.max_connections,
            max_keepalive_connections=limits.max_keepalive_connections,
            keepalive_expiry=limits.keepalive_expiry,
            http1=http1,
            http2=http2,
            uds=uds,
            local_address=local_address,
            retries=retries,
            socket_options=socket_options,
            network_backend=PublicOnlyNetworkBackend(),
        )


def make_source_http_client(
    *,
    headers: Mapping[str, str],
    timeout: httpx.Timeout,
    public_only: bool = True,
) -> httpx.Client:
    """The one way to build an ``httpx.Client`` for a data source."""
    transport: httpx.BaseTransport = (
        PublicOnlyTransport() if public_only else httpx.HTTPTransport(trust_env=False)
    )
    client = httpx.Client(
        headers=dict(headers),
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
        transport=transport,
    )
    client.headers["Accept-Encoding"] = IDENTITY_ENCODING
    return client


def check_content_encoding(response: httpx.Response) -> str | None:
    """The ``Content-Encoding`` value if the response is compressed, else None."""
    value: str = str(response.headers.get("Content-Encoding", "")).strip().lower()
    if not value or value == IDENTITY_ENCODING:
        return None
    return value
