"""The guard through the real `httpx` client and `httpcore` pool (ADR 0013; stage 9, AC-7, AC-8).

Without `respx`: the request travels through the transport built by `make_source_http_client`
down to the fake `SyncBackend.connect_tcp`. This is also the guard against a future `httpx`
that stops using `HTTPTransport._pool`: such a change would make the first test fail.
"""

from __future__ import annotations

import ssl

import httpx
import pytest

from apps.core.outbound import BlockedAddressError, make_source_http_client

pytestmark = pytest.mark.integration

URL = "https://mars.nasa.gov/a.jpg"
TIMEOUT = httpx.Timeout(10, connect=5)
HEADERS = {"User-Agent": "adrb-site/test", "Accept": "image/jpeg"}


def _client(*, public_only: bool) -> httpx.Client:
    return make_source_http_client(headers=HEADERS, timeout=TIMEOUT, public_only=public_only)


def test_public_only_client_connects_to_the_resolved_ip_and_verifies_tls_by_name(outbound_net):
    outbound_net.resolve_to("93.184.215.14")

    with _client(public_only=True) as client, pytest.raises(httpx.ConnectError):
        client.get(URL)

    assert outbound_net.resolve_calls == [("mars.nasa.gov", 443)]
    assert len(outbound_net.connect_calls) == 1
    call = outbound_net.connect_calls[0]
    assert (call["host"], call["port"], call["timeout"]) == ("93.184.215.14", 443, 5.0)
    assert [t["server_hostname"] for t in outbound_net.tls_calls] == ["mars.nasa.gov"]


def test_public_only_client_private_address_raises_blocked_through_httpx_unchanged(outbound_net):
    outbound_net.resolve_to("10.0.0.5")

    with _client(public_only=True) as client, pytest.raises(BlockedAddressError) as caught:
        client.get(URL)

    assert caught.value.host == "mars.nasa.gov"
    assert outbound_net.connect_calls == []


def test_public_only_client_second_address_private_blocks_the_whole_name(outbound_net):
    outbound_net.resolve_to("93.184.215.14", "192.168.65.254")

    with _client(public_only=True) as client, pytest.raises(BlockedAddressError):
        client.get(URL)

    assert outbound_net.connect_calls == []


def test_public_only_client_ignores_proxy_variables_and_resolves_the_source_itself(
    outbound_net, monkeypatch
):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:3128")
    outbound_net.resolve_to("93.184.215.14")

    with _client(public_only=True) as client, pytest.raises(httpx.ConnectError):
        client.get(URL)

    assert outbound_net.resolve_calls == [("mars.nasa.gov", 443)]
    assert [t["server_hostname"] for t in outbound_net.tls_calls] == ["mars.nasa.gov"]


def test_open_client_connects_by_name_without_resolving_or_checking(outbound_net):
    outbound_net.resolve_to("10.0.0.5")

    with _client(public_only=False) as client, pytest.raises(httpx.ConnectError):
        client.get(URL)

    assert outbound_net.resolve_calls == []
    assert [c["host"] for c in outbound_net.connect_calls] == ["mars.nasa.gov"]


def _pool_facts(client: httpx.Client) -> tuple[int | None, int | None, float | None, int]:
    # Guard on the reliance on _pool (ADR 0013): httpx has no public API for the pool settings.
    pool = client._transport._pool  # type: ignore[attr-defined]
    return (
        pool._max_connections,
        pool._max_keepalive_connections,
        pool._keepalive_expiry,
        pool._ssl_context.verify_mode,
    )


@pytest.mark.parametrize("public_only", [True, False], ids=["public-only", "open"])
def test_source_client_pool_has_the_httpx_default_limits_and_verifies_certificates(public_only):
    with _client(public_only=public_only) as client:
        assert _pool_facts(client) == (100, 20, 5.0, ssl.CERT_REQUIRED)


def test_open_client_ignores_proxy_variables(outbound_net, monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:3128")

    with _client(public_only=False) as client, pytest.raises(httpx.ConnectError):
        client.get(URL)

    assert [c["host"] for c in outbound_net.connect_calls] == ["mars.nasa.gov"]
