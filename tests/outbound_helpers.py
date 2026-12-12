"""Stage 9: a fake DNS resolver and a fake TCP connect for the outbound-address guard (ADR 0013).

No test using these touches the network: `apps.core.outbound.resolve_host` and
`httpcore.SyncBackend.connect_tcp` are replaced, and the fake connect never opens a socket.
"""

from __future__ import annotations

import socket
import ssl
from dataclasses import dataclass, field
from typing import Any

import httpcore
import pytest


class FakeStream(httpcore.NetworkStream):
    """A network stream whose TLS handshake is recorded and then refused."""

    def __init__(self, owner: OutboundNet, host: str) -> None:
        self.owner = owner
        self.host = host
        self.closed = False

    def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        raise httpcore.ReadError("fake stream has no data")

    def write(self, buffer: bytes, timeout: float | None = None) -> None:
        raise httpcore.WriteError("fake stream cannot be written to")

    def close(self) -> None:
        self.closed = True

    def start_tls(
        self,
        ssl_context: ssl.SSLContext,
        server_hostname: str | None = None,
        timeout: float | None = None,
    ) -> httpcore.NetworkStream:
        self.owner.tls_calls.append(
            {"host": self.host, "server_hostname": server_hostname, "timeout": timeout}
        )
        raise httpcore.ConnectError("fake TLS handshake refused")

    def get_extra_info(self, info: str) -> Any:
        return None


@dataclass
class OutboundNet:
    """What the tests of the guard control and read."""

    addresses: list[str] = field(default_factory=list)
    resolve_error: Exception | None = None
    resolve_calls: list[tuple[str, int]] = field(default_factory=list)
    connect_calls: list[dict[str, Any]] = field(default_factory=list)
    tls_calls: list[dict[str, Any]] = field(default_factory=list)
    # One outcome per connect_tcp call, in order: an exception to raise or a stream to return.
    # When the queue is empty every connect returns a `FakeStream` (its TLS handshake is refused).
    outcomes: list[Exception | httpcore.NetworkStream] = field(default_factory=list)

    def resolve_to(self, *addresses: str) -> None:
        self.addresses = list(addresses)
        self.resolve_error = None

    def resolve_fails(self) -> None:
        self.resolve_error = socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    def resolve(self, host: str, port: int) -> list[str]:
        self.resolve_calls.append((host, port))
        if self.resolve_error is not None:
            raise self.resolve_error
        return list(self.addresses)

    def connect(
        self,
        backend: Any,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Any = None,
    ) -> httpcore.NetworkStream:
        self.connect_calls.append({"host": host, "port": port, "timeout": timeout})
        if self.outcomes:
            outcome = self.outcomes.pop(0)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        return FakeStream(self, host)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr("apps.core.outbound.resolve_host", self.resolve)
        net = self

        def connect_tcp(
            backend: Any,
            host: str,
            port: int,
            timeout: float | None = None,
            local_address: str | None = None,
            socket_options: Any = None,
        ) -> httpcore.NetworkStream:
            return net.connect(backend, host, port, timeout, local_address, socket_options)

        monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", connect_tcp)


def install_outbound_net(monkeypatch: pytest.MonkeyPatch) -> OutboundNet:
    net = OutboundNet()
    net.install(monkeypatch)
    return net
