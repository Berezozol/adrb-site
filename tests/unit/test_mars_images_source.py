"""`ImageDownloader`: the only client of the image host (spec stage-5, 6.4.1; AC-22, section 12.1).

The network is `respx` with `assert_all_mocked`; a request to an address without a route would
fail the test, and the number of requests is checked on every path.
"""

from __future__ import annotations

from collections.abc import Iterator

import httpx
import pytest
import respx

from apps.mars.sources import images as images_module
from apps.mars.sources.images import PREVIEW_MAX_BYTES, ImageDownloader, MarsImageError

pytestmark = pytest.mark.unit

HOST = "mars.nasa.gov"
URL = f"https://{HOST}/a.jpg"
BODY = b"\xff\xd8not-checked-here"


@pytest.fixture
def router() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        yield mock


@pytest.fixture
def downloader() -> Iterator[ImageDownloader]:
    with ImageDownloader([HOST], user_agent="adrb-site/test") as d:
        yield d


def _redirect(location: str) -> httpx.Response:
    return httpx.Response(302, headers={"Location": location})


def test_fetch_allowed_host_returns_the_body_and_sends_the_user_agent(router, downloader):
    route = router.get(URL).mock(return_value=httpx.Response(200, content=BODY))
    assert downloader.fetch(URL) == BODY
    assert route.call_count == 1
    assert route.calls[0].request.headers["User-Agent"] == "adrb-site/test"
    assert route.calls[0].request.headers["Accept-Encoding"] == "identity"


def test_fetch_explicit_port_443_is_allowed(router, downloader):
    route = router.get(f"https://{HOST}:443/a.jpg").mock(
        return_value=httpx.Response(200, content=BODY)
    )
    assert downloader.fetch(f"https://{HOST}:443/a.jpg") == BODY
    assert route.call_count == 1


@pytest.mark.parametrize(
    "url",
    [
        f"http://{HOST}/a.jpg",
        "https://evil.test/a.jpg",
        f"https://{HOST}:8443/a.jpg",
        f"https://sub.{HOST}/a.jpg",
        f"https://{HOST}.evil.test/a.jpg",
        f"https://{HOST}@evil.test/a.jpg",
        f"ftp://{HOST}/a.jpg",
        "file:///etc/passwd",
        "",
        "not a url",
    ],
    ids=[
        "http",
        "other-host",
        "other-port",
        "subdomain",
        "suffix-host",
        "userinfo-trick",
        "ftp",
        "file",
        "empty",
        "garbage",
    ],
)
def test_fetch_forbidden_address_raises_without_any_request(router, downloader, url):
    with pytest.raises(MarsImageError):
        downloader.fetch(url)
    assert router.calls.call_count == 0


def test_fetch_redirect_to_the_same_host_is_followed(router, downloader):
    router.get(URL).mock(return_value=_redirect(f"https://{HOST}/b.jpg"))
    router.get(f"https://{HOST}/b.jpg").mock(return_value=httpx.Response(200, content=BODY))
    assert downloader.fetch(URL) == BODY
    assert router.calls.call_count == 2


def test_fetch_redirect_to_another_host_raises_after_one_request(router, downloader):
    router.get(URL).mock(return_value=_redirect("https://cdn.other/b.jpg"))
    with pytest.raises(MarsImageError):
        downloader.fetch(URL)
    assert router.calls.call_count == 1
    assert [c.request.url.host for c in router.calls] == [HOST]


def test_fetch_redirect_to_plain_http_raises_without_following(router, downloader):
    router.get(URL).mock(return_value=_redirect(f"http://{HOST}/b.jpg"))
    with pytest.raises(MarsImageError):
        downloader.fetch(URL)
    assert router.calls.call_count == 1


def _chain(router, hops: int) -> None:
    """`hops` redirects in a row, then a 200."""
    for n in range(hops):
        here = URL if n == 0 else f"https://{HOST}/r{n}.jpg"
        router.get(here).mock(return_value=_redirect(f"https://{HOST}/r{n + 1}.jpg"))
    router.get(f"https://{HOST}/r{hops}.jpg").mock(return_value=httpx.Response(200, content=BODY))


def test_fetch_three_redirects_in_a_row_are_followed(router, downloader):
    _chain(router, 3)
    assert downloader.fetch(URL) == BODY
    assert router.calls.call_count == 4


def test_fetch_four_redirects_in_a_row_raise_within_four_requests(router, downloader):
    _chain(router, 4)
    with pytest.raises(MarsImageError):
        downloader.fetch(URL)
    assert router.calls.call_count <= 4


@pytest.mark.parametrize("status", [404, 403, 500, 503, 204, 206])
def test_fetch_status_other_than_200_raises_with_the_status(router, downloader, status):
    route = router.get(URL).mock(return_value=httpx.Response(status, content=b"x"))
    with pytest.raises(MarsImageError) as caught:
        downloader.fetch(URL)
    assert caught.value.status == status
    assert route.call_count == 1  # no retries


def test_fetch_content_length_over_the_limit_raises():
    with (
        respx.mock(assert_all_mocked=True) as router,
        ImageDownloader([HOST], max_bytes=50) as small,
    ):
        router.get(URL).mock(return_value=httpx.Response(200, content=b"x" * 100))
        with pytest.raises(MarsImageError):
            small.fetch(URL)


def test_fetch_stream_over_the_limit_without_content_length_raises():
    def body() -> Iterator[bytes]:
        for _ in range(10):
            yield b"x" * 30

    with (
        respx.mock(assert_all_mocked=True) as router,
        ImageDownloader([HOST], max_bytes=50) as small,
    ):
        route = router.get(URL).mock(return_value=httpx.Response(200, content=body()))
        with pytest.raises(MarsImageError):
            small.fetch(URL)
        assert "content-length" not in route.calls[0].response.headers


def test_fetch_body_exactly_at_the_limit_is_returned():
    with (
        respx.mock(assert_all_mocked=True) as router,
        ImageDownloader([HOST], max_bytes=50) as small,
    ):
        router.get(URL).mock(return_value=httpx.Response(200, content=b"x" * 50))
        assert small.fetch(URL) == b"x" * 50


def test_default_limit_is_ten_megabytes():
    assert PREVIEW_MAX_BYTES == 10_000_000


@pytest.mark.parametrize(
    "error",
    [httpx.ReadTimeout("slow"), httpx.ConnectError("down"), httpx.RemoteProtocolError("bad")],
    ids=["read-timeout", "connect-error", "protocol-error"],
)
def test_fetch_transport_error_is_a_mars_image_error_without_retry(router, downloader, error):
    route = router.get(URL).mock(side_effect=error)
    with pytest.raises(MarsImageError) as caught:
        downloader.fetch(URL)
    assert not isinstance(caught.value, httpx.HTTPError)
    assert route.call_count == 1


# --- section 12.1 / 13.1: one deadline for a whole picture -------------------------------------


class FakeClock:
    """A clock that moves only when a test moves it: no waiting, no wall clock."""

    def __init__(self) -> None:
        self.now = 500.0

    def __call__(self) -> float:
        return self.now


def _pieces(clock: FakeClock, count: int, step: float) -> Iterator[bytes]:
    """`count` pieces of a body; the clock moves `step` seconds before each piece."""
    for _ in range(count):
        clock.now += step
        yield b"x" * 10


def test_deadline_constant_is_thirty_seconds():
    assert images_module.PREVIEW_DEADLINE_SECONDS == 30


def test_fetch_body_that_trickles_past_the_deadline_raises_the_slow_error(router):
    clock = FakeClock()
    route = router.get(URL).mock(
        return_value=httpx.Response(200, content=_pieces(clock, 100, step=10.0))
    )
    with (
        ImageDownloader([HOST], clock=clock, deadline=30.0) as slow,
        pytest.raises(MarsImageError) as caught,
    ):
        slow.fetch(URL)
    assert caught.value.message == "image download is too slow"
    assert route.call_count == 1  # no retry


def test_fetch_same_body_without_the_clock_moving_is_returned_whole(router):
    clock = FakeClock()
    router.get(URL).mock(return_value=httpx.Response(200, content=_pieces(clock, 100, step=0.0)))
    with ImageDownloader([HOST], clock=clock, deadline=30.0) as fast:
        assert fast.fetch(URL) == b"x" * 1000


def test_fetch_deadline_counts_all_redirect_steps_together(router):
    clock = FakeClock()

    def hop(request: httpx.Request) -> httpx.Response:
        clock.now += 12.0  # every step is quick enough alone, three of them are not
        return _redirect(f"https://{HOST}/r{clock.now:.0f}.jpg")

    router.route(host=HOST).mock(side_effect=hop)
    with (
        ImageDownloader([HOST], clock=clock, deadline=30.0) as downloader,
        pytest.raises(MarsImageError) as caught,
    ):
        downloader.fetch(URL)
    assert caught.value.message == "image download is too slow"
    assert router.calls.call_count <= 4


def test_fetch_each_picture_has_its_own_deadline(router):
    clock = FakeClock()
    router.get(URL).mock(return_value=httpx.Response(200, content=_pieces(clock, 2, step=20.0)))
    second = f"https://{HOST}/b.jpg"
    router.get(second).mock(return_value=httpx.Response(200, content=BODY))
    with ImageDownloader([HOST], clock=clock, deadline=30.0) as downloader:
        with pytest.raises(MarsImageError):
            downloader.fetch(URL)  # 40 s in total
        assert downloader.fetch(second) == BODY  # the clock is far ahead, the new budget is fresh


def test_fetch_request_timeout_is_cut_to_the_time_left(router):
    clock = FakeClock()
    route = router.get(URL).mock(return_value=httpx.Response(200, content=BODY))
    with ImageDownloader([HOST], clock=clock, deadline=10.0) as short:
        short.fetch(URL)
    timeout = route.calls[0].request.extensions["timeout"]
    assert timeout["read"] == 10.0  # min(15, remaining)
    assert timeout["connect"] == 5.0


def test_fetch_after_a_deadline_error_the_same_downloader_serves_the_next_picture(router):
    clock = FakeClock()
    slow = router.get(URL).mock(
        return_value=httpx.Response(200, content=_pieces(clock, 100, step=10.0))
    )
    fast = router.get(f"https://{HOST}/b.jpg").mock(return_value=httpx.Response(200, content=BODY))
    with ImageDownloader([HOST], clock=clock, deadline=30.0) as downloader:
        with pytest.raises(MarsImageError) as caught:
            downloader.fetch(URL)
        assert caught.value.message == "image download is too slow"
        assert downloader.fetch(f"https://{HOST}/b.jpg") == BODY
    assert (slow.call_count, fast.call_count) == (1, 1)


# --- Stage 9: no compression, no internal addresses (ADR 0013; AC-9 .. AC-13) -------------------


def test_fetch_sends_the_image_accept_and_identity_encoding_headers(router, downloader):
    route = router.get(URL).mock(return_value=httpx.Response(200, content=BODY))
    downloader.fetch(URL)
    headers = route.calls[0].request.headers
    assert headers["Accept"] == "image/jpeg,image/png"
    assert headers["Accept-Encoding"] == "identity"


def test_from_settings_downloader_sends_the_versioned_user_agent_and_identity_encoding(
    router, settings
):
    route = router.get(URL).mock(return_value=httpx.Response(200, content=BODY))
    with ImageDownloader.from_settings() as downloader:
        downloader.fetch(URL)
    headers = route.calls[0].request.headers
    assert headers["User-Agent"] == f"adrb-site/{settings.APP_VERSION}"
    assert headers["Accept-Encoding"] == "identity"


def test_fetch_compressed_response_is_refused_naming_the_content_encoding(router, downloader):
    import gzip

    route = router.get(URL).mock(
        return_value=httpx.Response(
            200, content=gzip.compress(BODY), headers={"Content-Encoding": "gzip"}
        )
    )
    with pytest.raises(MarsImageError) as caught:
        downloader.fetch(URL)
    assert caught.value.message == "image response has Content-Encoding gzip"
    assert caught.value.status == 200
    assert route.call_count == 1


@pytest.mark.parametrize("encoding", ["identity", ""], ids=["identity", "empty"])
def test_fetch_identity_or_empty_content_encoding_is_accepted(router, downloader, encoding):
    router.get(URL).mock(
        return_value=httpx.Response(200, content=BODY, headers={"Content-Encoding": encoding})
    )
    assert downloader.fetch(URL) == BODY


def test_fetch_redirect_is_followed_by_hand_and_both_steps_send_identity_encoding(
    router, downloader
):
    first = router.get(URL).mock(return_value=_redirect(f"https://{HOST}/b.jpg"))
    second = router.get(f"https://{HOST}/b.jpg").mock(
        return_value=httpx.Response(200, content=BODY)
    )
    assert downloader.fetch(URL) == BODY
    assert (first.call_count, second.call_count) == (1, 1)
    assert first.calls[0].request.headers["Accept-Encoding"] == "identity"
    assert second.calls[0].request.headers["Accept-Encoding"] == "identity"


@pytest.mark.parametrize("flag", [False, True], ids=["flag-off", "flag-on"])
def test_fetch_host_resolving_to_a_private_address_is_refused_whatever_the_mars_api_flag(
    outbound_net, settings, flag
):
    settings.MARS_API_ALLOW_PRIVATE_ADDRESS = flag
    outbound_net.resolve_to("10.0.0.5")
    with ImageDownloader.from_settings() as downloader, pytest.raises(MarsImageError) as caught:
        downloader.fetch(URL)
    assert caught.value.message == "image host resolves to a non-public address"
    assert outbound_net.connect_calls == []
    assert len(outbound_net.resolve_calls) == 1
