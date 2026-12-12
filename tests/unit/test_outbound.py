"""Outbound-address guard of the source clients (ADR 0013; spec stage 9, AC-1 .. AC-6).

No network: DNS and TCP connect are replaced by the `outbound_net` fixture.
"""

from __future__ import annotations

import socket

import httpcore
import httpx
import pytest

from apps.core import outbound
from apps.core.outbound import (
    IDENTITY_ENCODING,
    BlockedAddressError,
    PublicOnlyNetworkBackend,
    check_content_encoding,
    is_public_address,
    make_source_http_client,
)

pytestmark = pytest.mark.unit

PUBLIC = "93.184.215.14"


# --- AC-1: which addresses are public ----------------------------------------------------------


@pytest.mark.parametrize(
    "address",
    ["8.8.8.8", "1.1.1.1", "93.184.215.14", "2606:4700:4700::1111"],
    ids=["google-dns", "cloudflare-dns", "example-host", "cloudflare-ipv6"],
)
def test_is_public_address_global_unicast_returns_true(address):
    assert is_public_address(address) is True


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.65.254",
        "100.64.0.1",
        "100.100.100.100",
        "169.254.169.254",
        "0.0.0.0",  # noqa: S104 - the value under test
        "255.255.255.255",
        "224.0.0.1",
        "192.0.2.1",
        "198.18.0.1",
        "::1",
        "::",
        "fe80::1",
        "fc00::1",
        "fd7a:115c:a1e0::1",
        "ff02::1",
        "::ffff:127.0.0.1",
        "::ffff:10.0.0.1",
        "",
        "mars.nasa.gov",
    ],
    ids=[
        "loopback",
        "rfc1918-10",
        "rfc1918-172",
        "docker-desktop-host",
        "cgnat",
        "tailscale-magicdns",
        "cloud-metadata",
        "unspecified",
        "broadcast",
        "multicast-v4",
        "documentation-192.0.2",
        "benchmark-198.18",
        "loopback-v6",
        "unspecified-v6",
        "link-local-v6",
        "ula-fc00",
        "tailscale-ula",
        "multicast-v6",
        "mapped-loopback",
        "mapped-private",
        "empty-string",
        "host-name",
    ],
)
def test_is_public_address_internal_or_malformed_returns_false(address):
    assert is_public_address(address) is False


@pytest.mark.parametrize(
    "address",
    [
        "64:ff9b::7f00:1",
        "64:ff9b::a9fe:a9fe",
        "64:ff9b::a00:1",
        "::127.0.0.1",
        "::ffff:0:7f00:1",
        "2002:7f00:1::1",
        "2002:a00:1::",
        "2001:0:4136:e378::1",
        "fec0::1",
        "64:ff9b:1::1",
    ],
    ids=[
        "nat64-loopback",
        "nat64-metadata",
        "nat64-private-10",
        "ipv4-compatible-loopback",
        "ipv4-translated-loopback",
        "6to4-loopback",
        "6to4-private-10",
        "teredo",
        "site-local",
        "nat64-local-use-prefix",
    ],
)
def test_is_public_address_embedded_or_tunnelled_internal_ipv4_returns_false(address):
    assert is_public_address(address) is False


@pytest.mark.parametrize(
    "address",
    ["64:ff9b::808:808", "2002:808:808::1"],
    ids=["nat64-public-8.8.8.8", "6to4-public-8.8.8.8"],
)
def test_is_public_address_embedded_public_ipv4_returns_true(address):
    assert is_public_address(address) is True


# --- AC-2 .. AC-5: the network backend ---------------------------------------------------------


def test_connect_tcp_public_address_connects_to_the_ip_not_to_the_name(outbound_net):
    outbound_net.resolve_to(PUBLIC)

    PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert outbound_net.resolve_calls == [("img.example", 443)]
    assert len(outbound_net.connect_calls) == 1
    call = outbound_net.connect_calls[0]
    assert (call["host"], call["port"], call["timeout"]) == (PUBLIC, 443, 5)


@pytest.mark.parametrize(
    "addresses",
    [
        [PUBLIC, "10.0.0.5"],
        ["10.0.0.5", PUBLIC],
        ["127.0.0.1"],
        ["::ffff:169.254.169.254"],
    ],
    ids=["public-then-private", "private-then-public", "loopback", "mapped-metadata"],
)
def test_connect_tcp_any_non_public_address_raises_blocked_and_does_not_connect(
    outbound_net, addresses
):
    outbound_net.resolve_to(*addresses)

    with pytest.raises(BlockedAddressError) as caught:
        PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert caught.value.host == "img.example"
    assert str(caught.value) == "img.example resolves to a non-public address"
    assert not isinstance(caught.value, OSError | httpx.HTTPError | httpcore.ConnectError)
    assert outbound_net.connect_calls == []


def test_connect_tcp_ip_literal_loopback_is_blocked_with_the_real_resolver(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a blocked address must not be connected to")

    monkeypatch.setattr(httpcore.SyncBackend, "connect_tcp", refuse)

    with pytest.raises(BlockedAddressError) as caught:
        PublicOnlyNetworkBackend().connect_tcp("127.0.0.1", 443, timeout=5)

    assert caught.value.host == "127.0.0.1"


def test_connect_tcp_dns_failure_raises_connect_error(outbound_net):
    outbound_net.resolve_fails()

    with pytest.raises(httpcore.ConnectError):
        PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert outbound_net.connect_calls == []


def test_connect_tcp_no_addresses_raises_connect_error(outbound_net):
    outbound_net.resolve_to()

    with pytest.raises(httpcore.ConnectError):
        PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert outbound_net.connect_calls == []


def test_connect_tcp_first_address_fails_second_succeeds_returns_second_stream(outbound_net):
    from tests.outbound_helpers import FakeStream

    outbound_net.resolve_to("93.184.215.14", "93.184.215.15")
    second = FakeStream(outbound_net, "93.184.215.15")
    outbound_net.outcomes = [httpcore.ConnectError("refused"), second]

    stream = PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert stream is second
    assert [c["host"] for c in outbound_net.connect_calls] == ["93.184.215.14", "93.184.215.15"]


def test_connect_tcp_all_addresses_fail_raises_the_last_connect_error(outbound_net):
    outbound_net.resolve_to("93.184.215.14", "93.184.215.15")
    outbound_net.outcomes = [httpcore.ConnectError("first"), httpcore.ConnectError("second")]

    with pytest.raises(httpcore.ConnectError, match="second"):
        PublicOnlyNetworkBackend().connect_tcp("img.example", 443, timeout=5)

    assert len(outbound_net.connect_calls) == 2


def test_resolve_host_returns_unique_addresses_in_the_order_of_the_answer(monkeypatch):
    answer = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 443)),
        (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2606:4700:4700::1111", 443, 0, 0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.215.14", 443)),
    ]
    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: answer)

    assert outbound.resolve_host("img.example", 443) == ["93.184.215.14", "2606:4700:4700::1111"]


# --- AC-6: the client factory ------------------------------------------------------------------


def test_make_source_http_client_sets_the_policy_and_keeps_the_given_headers():
    client = make_source_http_client(
        headers={"User-Agent": "x", "Accept": "application/json"},
        timeout=httpx.Timeout(10, connect=5),
    )
    try:
        assert client.trust_env is False
        assert client.follow_redirects is False
        assert client.headers["Accept-Encoding"] == "identity"
        assert client.headers["User-Agent"] == "x"
        assert client.headers["Accept"] == "application/json"
        assert client.timeout == httpx.Timeout(10, connect=5)
    finally:
        client.close()


def test_make_source_http_client_given_gzip_accept_encoding_still_sends_identity():
    client = make_source_http_client(
        headers={"User-Agent": "x", "Accept-Encoding": "gzip"},
        timeout=httpx.Timeout(10),
    )
    try:
        assert client.headers["Accept-Encoding"] == "identity"
    finally:
        client.close()


def test_make_source_http_client_ignores_the_proxy_variables_of_the_environment(monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:3128")
    client = make_source_http_client(headers={"User-Agent": "x"}, timeout=httpx.Timeout(10))
    try:
        assert client.trust_env is False
    finally:
        client.close()


def test_identity_encoding_constant_is_identity():
    assert IDENTITY_ENCODING == "identity"


# --- check_content_encoding --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("gzip", "gzip"),
        ("  GZip ", "gzip"),
        ("br", "br"),
        ("deflate", "deflate"),
        ("identity", None),
        ("Identity", None),
        (" identity ", None),
        ("", None),
        ("   ", None),
        (None, None),
    ],
    ids=[
        "gzip",
        "mixed-case-padded",
        "brotli",
        "deflate",
        "identity",
        "identity-capitalised",
        "identity-padded",
        "empty",
        "blank",
        "absent",
    ],
)
def test_check_content_encoding_returns_the_encoding_only_when_it_is_not_identity(header, expected):
    headers = {} if header is None else {"Content-Encoding": header}
    assert check_content_encoding(httpx.Response(200, headers=headers)) == expected
