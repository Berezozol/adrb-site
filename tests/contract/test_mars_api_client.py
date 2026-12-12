"""Mars API client against recorded and synthetic fixtures (docs/MARS-API.md, stage 1 AC-2..12)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import httpx
import pytest
import respx
from django.conf import settings

from apps.mars.sources.mars_api import (
    DEFAULT_PER_PAGE,
    ROVERS,
    MarsApiClient,
    MarsApiContractError,
    MarsApiError,
    MarsApiRateLimited,
    MarsApiRequestError,
    MarsApiUnavailable,
)
from tests.contract.helpers import BASE_URL, assert_full_photo_page_properties, load_fixture

pytestmark = pytest.mark.contract

Fixture = Callable[[str], dict[str, Any]]
PhotosRoute = Callable[[str], respx.Route]


def _json(status: int, body: object, **headers: str) -> httpx.Response:
    return httpx.Response(status, json=body, headers=headers)


# --- AC-2: parsing a recorded page ---------------------------------------------------------


def test_recent_full_photos_perseverance_fixture_maps_all_fields(
    client, photos_route, fixture_json
):
    data = fixture_json("photos_full_perseverance.json")
    photos_route("perseverance").mock(return_value=_json(200, data))

    page = client.recent_full_photos("perseverance")

    assert len(page.items) == len(data["items"]) == 50
    assert page.total == data["total"] == 579521
    assert (page.page, page.per_page) == (data["page"], data["per_page"])
    raw = data["items"][0]
    first = page.items[0]
    assert first.id == raw["id"] == 1723130
    assert first.rover == "perseverance"
    assert first.sol == raw["sol"] == 2032
    assert first.earth_date == date(2026, 11, 7)
    assert first.taken_at == datetime(2026, 11, 7, 11, 12, 25, tzinfo=UTC)
    assert first.taken_at.utcoffset() is not None
    assert first.taken_at.utcoffset().total_seconds() == 0
    assert (first.camera.code, first.camera.name) == ("SKYCAM", "MEDA Skycam")
    assert first.sample_type == "full"
    assert first.title == raw["title"] == "Mars Perseverance Sol 2032: SkyCam Camera"
    assert first.img_src == raw["img_src"] == raw["images"]["full"]
    assert (first.images.small, first.images.medium, first.images.large, first.images.full) == (
        raw["images"]["small"],
        raw["images"]["medium"],
        raw["images"]["large"],
        raw["images"]["full"],
    )
    assert first.credit == "NASA/JPL-Caltech/CAB"
    assert first.source_link == raw["source"]["link"]
    assert (first.width, first.height) == (raw["width"], raw["height"])
    assert isinstance(first.width, int)
    assert isinstance(first.height, int)


def test_recent_full_photos_fixture_keeps_server_order_and_ids(client, photos_route, fixture_json):
    data = fixture_json("photos_full_curiosity.json")
    photos_route("curiosity").mock(return_value=_json(200, data))

    page = client.recent_full_photos("curiosity")

    assert [p.id for p in page.items] == [raw["id"] for raw in data["items"]]
    assert page.total == 156464


# --- AC-3: Curiosity has no thumbnails and no dimensions ------------------------------------


def test_recent_full_photos_curiosity_fixture_has_no_thumbnails_or_dimensions(
    client, photos_route, fixture_json
):
    photos_route("curiosity").mock(
        return_value=_json(200, fixture_json("photos_full_curiosity.json"))
    )

    page = client.recent_full_photos("curiosity")

    assert len(page.items) == 50
    for photo in page.items:
        assert photo.images.small is None
        assert photo.images.medium is None
        assert photo.images.large is None
        assert photo.width is None
        assert photo.height is None
        assert photo.img_src
        assert photo.img_src == photo.images.full


# --- AC-4: shape of the request ------------------------------------------------------------


@pytest.mark.parametrize("rover", ROVERS)
def test_recent_full_photos_any_rover_sends_one_exact_get_request(
    rover, photos_route, fixture_json
):
    route = photos_route(rover)
    route.mock(return_value=_json(200, fixture_json("synthetic_photos_empty.json")))

    with MarsApiClient.from_settings() as client:
        client.recent_full_photos(rover)

    assert route.call_count == 1
    request = route.calls.last.request
    assert request.method == "GET"
    assert request.url.path == f"/api/v2/rovers/{rover}/photos"
    assert request.url.query == b"sample_type=full&per_page=50"
    assert request.headers["User-Agent"] == f"adrb-site/{settings.APP_VERSION}"
    assert request.headers["Accept"] == "application/json"
    assert request.headers["Accept-Encoding"] == "identity"
    assert "if-none-match" not in request.headers
    assert b"api_key" not in request.url.query


def test_recent_full_photos_custom_per_page_is_sent_in_query(client, photos_route, fixture_json):
    route = photos_route("curiosity")
    route.mock(return_value=_json(200, fixture_json("synthetic_photos_empty.json")))

    client.recent_full_photos("curiosity", per_page=7)

    assert route.calls.last.request.url.query == b"sample_type=full&per_page=7"


def test_recent_full_photos_request_uses_documented_timeouts(client, photos_route, fixture_json):
    route = photos_route("curiosity")
    route.mock(return_value=_json(200, fixture_json("synthetic_photos_empty.json")))

    client.recent_full_photos("curiosity")

    timeout = route.calls.last.request.extensions["timeout"]
    assert timeout["connect"] == 5.0
    assert timeout["read"] == 10.0


def test_module_constants_match_documented_values():
    assert DEFAULT_PER_PAGE == 50
    assert ROVERS == ("perseverance", "curiosity")


# --- AC-5: contract properties of the recorded fixtures -------------------------------------


@pytest.mark.parametrize("rover", ROVERS)
def test_recorded_fixture_page_satisfies_contract_properties(
    rover, client, photos_route, fixture_json
):
    photos_route(rover).mock(return_value=_json(200, fixture_json(f"photos_full_{rover}.json")))

    page = client.recent_full_photos(rover)

    assert_full_photo_page_properties(page, rover)


def test_recorded_perseverance_fixture_has_known_frame_sizes(client, photos_route, fixture_json):
    photos_route("perseverance").mock(
        return_value=_json(200, fixture_json("photos_full_perseverance.json"))
    )

    page = client.recent_full_photos("perseverance")

    assert {(p.width, p.height) for p in page.items} == {(1648, 1200), (2048, 2048), (1056, 1024)}


# --- AC-6 / AC-7: nulls and empty page -----------------------------------------------------


def test_synthetic_nulls_page_parses_with_none_fields(client, photos_route, fixture_json):
    photos_route("perseverance").mock(
        return_value=_json(200, fixture_json("synthetic_photos_nulls.json"))
    )

    page = client.recent_full_photos("perseverance")

    assert len(page.items) == 1
    photo = page.items[0]
    assert photo.title is None
    assert photo.credit is None
    assert photo.source_link is None
    assert (photo.images.small, photo.images.medium, photo.images.large) == (None, None, None)
    assert (photo.width, photo.height) == (None, None)
    # Non-nullable fields stay intact.
    assert photo.id == 1723130
    assert photo.images.full == photo.img_src


def test_synthetic_empty_page_returns_empty_tuple_without_error(client, photos_route, fixture_json):
    route = photos_route("curiosity")
    route.mock(return_value=_json(200, fixture_json("synthetic_photos_empty.json")))

    page = client.recent_full_photos("curiosity")

    assert page.items == ()
    assert page.total == 0
    assert route.call_count == 1


# --- AC-8: 429 -----------------------------------------------------------------------------


def test_rate_limited_response_raises_with_retry_after_and_no_retry(
    client, photos_route, fixture_json
):
    route = photos_route("perseverance")
    route.mock(
        return_value=_json(429, fixture_json("synthetic_error_429.json"), **{"Retry-After": "17"})
    )

    with pytest.raises(MarsApiRateLimited) as info:
        client.recent_full_photos("perseverance")

    assert info.value.status == 429
    assert info.value.code == "rate_limited"
    assert info.value.retry_after == 17
    assert isinstance(info.value, MarsApiError)
    assert route.call_count == 1


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param({}, id="missing"),
        pytest.param({"Retry-After": "soon"}, id="not-a-number"),
        pytest.param({"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}, id="http-date"),
    ],
)
def test_rate_limited_response_without_usable_retry_after_gives_none(
    headers, client, photos_route, fixture_json
):
    route = photos_route("perseverance")
    route.mock(return_value=_json(429, fixture_json("synthetic_error_429.json"), **headers))

    with pytest.raises(MarsApiRateLimited) as info:
        client.recent_full_photos("perseverance")

    assert info.value.retry_after is None
    assert info.value.code == "rate_limited"
    assert route.call_count == 1


# --- AC-9: 5xx, timeouts, connection errors: three attempts --------------------------------


def test_unavailable_503_three_times_raises_after_three_requests(
    client, photos_route, fixture_json
):
    route = photos_route("curiosity")
    route.mock(return_value=_json(503, fixture_json("synthetic_error_503.json")))

    with pytest.raises(MarsApiUnavailable) as info:
        client.recent_full_photos("curiosity")

    assert info.value.status == 503
    assert info.value.code == "db_unavailable"
    assert route.call_count == 3


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_server_error_status_is_retried_up_to_three_attempts(
    status, client, photos_route, fixture_json
):
    route = photos_route("curiosity")
    route.mock(return_value=_json(status, fixture_json("synthetic_error_503.json")))

    with pytest.raises(MarsApiUnavailable) as info:
        client.recent_full_photos("curiosity")

    assert info.value.status == status
    assert route.call_count == 3


def test_unavailable_then_ok_returns_page_after_two_requests(client, photos_route, fixture_json):
    route = photos_route("perseverance")
    route.mock(
        side_effect=[
            _json(503, fixture_json("synthetic_error_503.json")),
            _json(200, fixture_json("photos_full_perseverance.json")),
        ]
    )

    page = client.recent_full_photos("perseverance")

    assert len(page.items) == 50
    assert route.call_count == 2


def test_unavailable_then_timeout_then_ok_returns_page_after_three_requests(
    client, photos_route, fixture_json
):
    route = photos_route("perseverance")
    route.mock(
        side_effect=[
            _json(503, fixture_json("synthetic_error_503.json")),
            httpx.ReadTimeout("slow"),
            _json(200, fixture_json("synthetic_photos_empty.json")),
        ]
    )

    page = client.recent_full_photos("perseverance")

    assert page.total == 0
    assert route.call_count == 3


@pytest.mark.parametrize(
    "error",
    [
        pytest.param(httpx.ConnectTimeout("t"), id="connect-timeout"),
        pytest.param(httpx.ReadTimeout("t"), id="read-timeout"),
        pytest.param(httpx.ConnectError("refused"), id="connect-error"),
    ],
)
def test_transport_error_three_times_raises_unavailable_without_status(error, client, photos_route):
    route = photos_route("perseverance")
    route.mock(side_effect=error)

    with pytest.raises(MarsApiUnavailable) as info:
        client.recent_full_photos("perseverance")

    assert info.value.status is None
    assert route.call_count == 3


def test_bad_gateway_with_html_body_raises_unavailable_without_code(client, photos_route):
    route = photos_route("perseverance")
    route.mock(
        return_value=httpx.Response(
            502, text="<html><body>Bad Gateway</body></html>", headers={"Content-Type": "text/html"}
        )
    )

    with pytest.raises(MarsApiUnavailable) as info:
        client.recent_full_photos("perseverance")

    assert info.value.status == 502
    assert info.value.code is None
    assert route.call_count == 3


# --- AC-10: other 4xx and 3xx: one request, no retry ---------------------------------------


def test_rover_not_found_fixture_raises_request_error_with_code(client, mars_mock, fixture_json):
    route = mars_mock.get(f"{BASE_URL}/api/v2/rovers/notarover/photos")
    route.mock(return_value=_json(404, fixture_json("error_404_rover_not_found.json")))

    with pytest.raises(MarsApiRequestError) as info:
        client._get_json("/api/v2/rovers/notarover/photos", {"sample_type": "full", "per_page": 1})

    assert info.value.status == 404
    assert info.value.code == "rover_not_found"
    assert info.value.message
    assert route.call_count == 1


def test_validation_error_422_raises_request_error_without_retry(client, photos_route):
    route = photos_route("perseverance")
    body = {"error": {"code": "validation_error", "message": "bad per_page", "details": []}}
    route.mock(return_value=_json(422, body))

    with pytest.raises(MarsApiRequestError) as info:
        client.recent_full_photos("perseverance")

    assert info.value.status == 422
    assert info.value.code == "validation_error"
    assert route.call_count == 1


def test_redirect_301_raises_request_error_and_is_not_followed(client, photos_route):
    route = photos_route("perseverance")
    route.mock(return_value=httpx.Response(301, headers={"Location": f"{BASE_URL}/elsewhere"}))

    with pytest.raises(MarsApiRequestError) as info:
        client.recent_full_photos("perseverance")

    assert info.value.status == 301
    assert route.call_count == 1


# --- AC-11: 200 that violates the contract -------------------------------------------------


def _drop_credit(data: dict[str, Any]) -> None:
    del data["items"][0]["credit"]


def _height_null_width_set(data: dict[str, Any]) -> None:
    data["items"][0]["width"] = 1056
    data["items"][0]["height"] = None


def _bad_taken_at(data: dict[str, Any]) -> None:
    data["items"][0]["taken_at"] = "yesterday evening"


def _drop_items(data: dict[str, Any]) -> None:
    del data["items"]


def _drop_camera_code(data: dict[str, Any]) -> None:
    del data["items"][0]["camera"]["code"]


def _id_is_string(data: dict[str, Any]) -> None:
    data["items"][0]["id"] = "1723130"


def _bad_earth_date(data: dict[str, Any]) -> None:
    data["items"][0]["earth_date"] = "07.11.2026"


def _drop_images_full(data: dict[str, Any]) -> None:
    del data["items"][0]["images"]["full"]


def _drop_total(data: dict[str, Any]) -> None:
    del data["total"]


def _taken_at_naive(data: dict[str, Any]) -> None:
    data["items"][0]["taken_at"] = "2026-11-07T11:12:25"


def _taken_at_null(data: dict[str, Any]) -> None:
    data["items"][0]["taken_at"] = None


def _img_src_null(data: dict[str, Any]) -> None:
    data["items"][0]["img_src"] = None


def _camera_null(data: dict[str, Any]) -> None:
    data["items"][0]["camera"] = None


def _height_set_width_null(data: dict[str, Any]) -> None:
    data["items"][0]["width"] = None
    data["items"][0]["height"] = 1024


def _width_zero(data: dict[str, Any]) -> None:
    data["items"][0]["width"] = 0


def _width_true(data: dict[str, Any]) -> None:
    data["items"][0]["width"] = True


def _earth_date_compact(data: dict[str, Any]) -> None:
    data["items"][0]["earth_date"] = "20261107"


def _per_page_zero(data: dict[str, Any]) -> None:
    data["per_page"] = 0


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(_drop_credit, id="missing-credit-key"),
        pytest.param(_height_null_width_set, id="width-without-height"),
        pytest.param(_bad_taken_at, id="taken-at-not-iso"),
        pytest.param(_drop_items, id="missing-items-key"),
        pytest.param(_drop_camera_code, id="missing-camera-code"),
        pytest.param(_id_is_string, id="id-wrong-type"),
        pytest.param(_bad_earth_date, id="earth-date-not-iso"),
        pytest.param(_drop_images_full, id="missing-images-full"),
        pytest.param(_drop_total, id="missing-total"),
        pytest.param(_taken_at_naive, id="taken-at-without-timezone"),
        pytest.param(_taken_at_null, id="taken-at-null"),
        pytest.param(_img_src_null, id="img-src-null"),
        pytest.param(_camera_null, id="camera-null"),
        pytest.param(_height_set_width_null, id="height-without-width"),
        pytest.param(_width_zero, id="width-zero"),
        pytest.param(_width_true, id="width-bool"),
        pytest.param(_earth_date_compact, id="earth-date-compact"),
        pytest.param(_per_page_zero, id="response-per-page-zero"),
    ],
)
def test_contract_violation_in_200_raises_contract_error_without_retry(
    mutate, client, photos_route, fixture_json
):
    data = fixture_json("photos_full_perseverance.json")
    mutate(data)
    route = photos_route("perseverance")
    route.mock(return_value=_json(200, data))

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("perseverance")

    assert route.call_count == 1


def test_non_json_200_raises_contract_error_without_retry(client, photos_route):
    route = photos_route("perseverance")
    route.mock(return_value=httpx.Response(200, text="<html>maintenance</html>"))

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("perseverance")

    assert route.call_count == 1


def test_top_level_json_array_raises_contract_error(client, photos_route):
    route = photos_route("perseverance")
    route.mock(return_value=_json(200, []))

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("perseverance")

    assert route.call_count == 1


def test_unknown_keys_are_ignored_at_photo_and_top_level(client, photos_route, fixture_json):
    data = fixture_json("photos_full_perseverance.json")
    data["brand_new_top_level"] = {"x": 1}
    data["items"][0]["future_field"] = "value"
    data["items"][0]["camera"]["future_camera_field"] = 1
    photos_route("perseverance").mock(return_value=_json(200, data))

    page = client.recent_full_photos("perseverance")

    assert len(page.items) == 50
    assert page.items[0].id == 1723130
    assert page.total == 579521


# --- AC-12: input validation before any request --------------------------------------------


@pytest.mark.parametrize(
    ("rover", "per_page"),
    [
        pytest.param("spirit", 50, id="unknown-rover"),
        pytest.param("Perseverance", 50, id="rover-case-sensitive"),
        pytest.param("curiosity", 0, id="per-page-zero"),
        pytest.param("curiosity", 101, id="per-page-over-limit"),
        pytest.param("curiosity", -5, id="per-page-negative"),
    ],
)
def test_invalid_arguments_raise_value_error_without_any_request(
    rover, per_page, client, mars_mock
):
    with pytest.raises(ValueError):
        client.recent_full_photos(rover, per_page=per_page)

    assert mars_mock.calls.call_count == 0


@pytest.mark.parametrize("per_page", [1, 100])
def test_per_page_boundaries_are_accepted(per_page, client, photos_route, fixture_json):
    route = photos_route("perseverance")
    route.mock(return_value=_json(200, fixture_json("synthetic_photos_empty.json")))

    client.recent_full_photos("perseverance", per_page=per_page)

    assert route.calls.last.request.url.params["per_page"] == str(per_page)


def test_fixture_loader_returns_independent_copies(fixture_json):
    first = fixture_json("synthetic_photos_empty.json")
    first["total"] = 99

    assert load_fixture("synthetic_photos_empty.json")["total"] == 0


def test_taken_at_with_offset_is_converted_to_utc(client, photos_route, fixture_json):
    data = fixture_json("photos_full_perseverance.json")
    data["items"][0]["taken_at"] = "2026-11-07T13:12:25+02:00"
    photos_route("perseverance").mock(return_value=_json(200, data))

    page = client.recent_full_photos("perseverance")

    assert page.items[0].taken_at == datetime(2026, 11, 7, 11, 12, 25, tzinfo=UTC)
    assert page.items[0].taken_at.utcoffset().total_seconds() == 0


# --- Status classes outside the documented table -------------------------------------------


@pytest.mark.parametrize("status", [501, 507])
def test_other_5xx_raises_unavailable_immediately_without_retry(status, client, photos_route):
    route = photos_route("curiosity")
    route.mock(return_value=httpx.Response(status, text="nope"))

    with pytest.raises(MarsApiUnavailable) as info:
        client.recent_full_photos("curiosity")

    assert info.value.status == status
    assert route.call_count == 1


def test_unexpected_204_raises_contract_error_without_retry(client, photos_route):
    route = photos_route("curiosity")
    route.mock(return_value=httpx.Response(204))

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("curiosity")

    assert route.call_count == 1


def test_corrupted_body_raises_contract_error_without_retry(client, photos_route):
    route = photos_route("curiosity")
    route.mock(side_effect=httpx.DecodingError("bad gzip"))

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("curiosity")

    assert route.call_count == 1


def test_base_url_without_scheme_raises_request_error_without_status_or_retry(monkeypatch):
    # No respx: httpx rejects a scheme-less URL before any transport is used (no network).
    # A retry would sleep (backoff 1 s), so recorded pauses prove there was none.
    pauses: list[float] = []
    monkeypatch.setattr("time.sleep", lambda seconds: pauses.append(float(seconds)))

    with (
        MarsApiClient("mars-api.test", backoff_seconds=1) as broken,
        pytest.raises(MarsApiRequestError) as info,
    ):
        broken.recent_full_photos("curiosity")

    assert info.value.status is None
    assert pauses == []


# --- Retry pauses ---------------------------------------------------------------------------


def test_retry_pauses_are_two_then_four_seconds(monkeypatch, photos_route, fixture_json):
    # tenacity's default sleeper calls time.sleep through the module, so patching it records
    # the pauses without sleeping and without depending on the client's internals.
    pauses: list[float] = []
    monkeypatch.setattr("time.sleep", lambda seconds: pauses.append(float(seconds)))
    route = photos_route("curiosity")
    route.mock(return_value=_json(503, fixture_json("synthetic_error_503.json")))

    with MarsApiClient(BASE_URL, backoff_seconds=2) as slow, pytest.raises(MarsApiUnavailable):
        slow.recent_full_photos("curiosity")

    assert route.call_count == 3
    assert pauses == [2.0, 4.0]


# --- stage 5, AC-36: the size limit and the public page address ------------------------------


def _padded(payload: dict[str, Any], size: int) -> bytes:
    """The JSON of a payload padded with trailing spaces to exactly `size` bytes."""
    import json

    body = json.dumps(payload).encode()
    assert len(body) <= size
    return body + b" " * (size - len(body))


def test_max_response_bytes_is_two_megabytes():
    from apps.mars.sources.mars_api import MAX_RESPONSE_BYTES

    assert MAX_RESPONSE_BYTES == 2_000_000


def test_recent_full_photos_body_over_the_limit_is_a_contract_error_without_retry(
    client, photos_route, fixture_json
):
    body = _padded(fixture_json("photos_full_perseverance.json"), 2_000_001)
    route = photos_route("perseverance").mock(
        return_value=httpx.Response(200, content=body, headers={"Content-Type": "application/json"})
    )

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("perseverance")

    assert route.call_count == 1


def test_recent_full_photos_streamed_body_over_the_limit_is_a_contract_error(
    client, photos_route, fixture_json
):
    body = _padded(fixture_json("photos_full_perseverance.json"), 2_000_001)
    chunks = [body[i : i + 100_000] for i in range(0, len(body), 100_000)]
    route = photos_route("perseverance").mock(
        return_value=httpx.Response(200, content=iter(chunks))
    )

    with pytest.raises(MarsApiContractError):
        client.recent_full_photos("perseverance")

    assert "content-length" not in route.calls[0].response.headers
    assert route.call_count == 1


def test_recent_full_photos_body_exactly_at_the_limit_is_accepted(
    client, photos_route, fixture_json
):
    body = _padded(fixture_json("photos_full_perseverance.json"), 2_000_000)
    photos_route("perseverance").mock(
        return_value=httpx.Response(200, content=body, headers={"Content-Type": "application/json"})
    )

    assert len(client.recent_full_photos("perseverance").items) == 50


@pytest.mark.parametrize(
    ("base", "expected"),
    [
        ("https://mars-api.test/", "https://mars-api.test/photos/5"),
        ("https://mars-api.test", "https://mars-api.test/photos/5"),
    ],
    ids=["trailing-slash", "plain"],
)
def test_photo_page_url_function_joins_base_and_id(base, expected):
    from apps.mars.sources.mars_api import photo_page_url

    assert photo_page_url(base, 5) == expected


def test_photo_page_url_method_agrees_with_the_function(client):
    from apps.mars.sources.mars_api import photo_page_url

    assert client.photo_page_url(5) == photo_page_url(BASE_URL, 5)


# --- section 13.2: 60 seconds for one attempt --------------------------------------------------


class _FakeClock:
    """A clock that moves only when a test moves it (no waiting, no wall clock)."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _slow_json(clock: _FakeClock, body: bytes, step: float) -> httpx.Response:
    """A valid answer in pieces; the clock moves `step` seconds before each piece."""

    def pieces():
        for i in range(0, len(body), 5000):
            clock.now += step
            yield body[i : i + 5000]

    return httpx.Response(200, content=pieces(), headers={"Content-Type": "application/json"})


def _body(fixture_json) -> bytes:
    import json

    return json.dumps(fixture_json("photos_full_perseverance.json")).encode()


def test_recent_full_photos_slow_body_past_sixty_seconds_is_unavailable_and_retried(
    photos_route, fixture_json
):
    clock = _FakeClock()
    body = _body(fixture_json)
    route = photos_route("perseverance").mock(
        side_effect=lambda request: _slow_json(clock, body, step=30.0)
    )
    with (
        MarsApiClient(BASE_URL, backoff_seconds=0, clock=clock, deadline=60.0) as slow,
        pytest.raises(MarsApiUnavailable),
    ):
        slow.recent_full_photos("perseverance")
    assert route.call_count == 3  # a network-class error: the common retry rules apply


def test_recent_full_photos_deadline_is_counted_for_each_attempt_separately(
    photos_route, fixture_json
):
    clock = _FakeClock()
    body = _body(fixture_json)
    answers = [
        lambda: _slow_json(clock, body, step=30.0),  # too slow
        lambda: _slow_json(clock, body, step=0.0),  # in time although the clock is far ahead
    ]
    route = photos_route("perseverance").mock(side_effect=lambda request: answers.pop(0)())
    with MarsApiClient(BASE_URL, backoff_seconds=0, clock=clock, deadline=60.0) as client:
        page = client.recent_full_photos("perseverance")
    assert len(page.items) == 50
    assert route.call_count == 2


def test_recent_full_photos_body_that_arrives_in_time_is_not_affected_by_the_deadline(
    photos_route, fixture_json
):
    clock = _FakeClock()
    body = _body(fixture_json)
    route = photos_route("perseverance").mock(
        side_effect=lambda request: _slow_json(clock, body, step=1.0)
    )
    with MarsApiClient(BASE_URL, backoff_seconds=0, clock=clock, deadline=60.0) as client:
        assert len(client.recent_full_photos("perseverance").items) == 50
    assert route.call_count == 1


# --- Stage 9: no compression, no internal addresses (ADR 0013; AC-9 .. AC-12) -------------------


def test_recent_full_photos_compressed_response_is_a_contract_error_without_a_retry(
    client, photos_route, fixture_json
):
    import gzip
    import json

    route = photos_route("perseverance").mock(
        return_value=httpx.Response(
            200,
            content=gzip.compress(
                json.dumps(fixture_json("photos_full_perseverance.json")).encode()
            ),
            headers={"Content-Type": "application/json", "Content-Encoding": "gzip"},
        )
    )
    with pytest.raises(MarsApiContractError) as caught:
        client.recent_full_photos("perseverance")
    assert "Content-Encoding" in str(caught.value)
    assert route.call_count == 1


@pytest.mark.parametrize("encoding", ["identity", ""], ids=["identity", "empty"])
def test_recent_full_photos_identity_or_empty_content_encoding_is_accepted(
    client, photos_route, fixture_json, encoding
):
    photos_route("perseverance").mock(
        return_value=_json(
            200, fixture_json("photos_full_perseverance.json"), **{"Content-Encoding": encoding}
        )
    )
    assert len(client.recent_full_photos("perseverance").items) == 50


def test_recent_full_photos_host_resolving_privately_is_a_blocked_request_error(
    outbound_net, settings
):
    settings.MARS_API_ALLOW_PRIVATE_ADDRESS = False
    outbound_net.resolve_to("10.0.0.5")
    with MarsApiClient.from_settings() as client, pytest.raises(MarsApiRequestError) as caught:
        client.recent_full_photos("perseverance")
    assert caught.value.code == "blocked_address"
    assert outbound_net.resolve_calls == [("mars-api.test", 443)]
    assert outbound_net.connect_calls == []


def test_recent_full_photos_private_address_allowed_by_the_flag_connects_to_the_named_host(
    outbound_net, settings, no_sleep
):
    settings.MARS_API_ALLOW_PRIVATE_ADDRESS = True
    outbound_net.resolve_to("10.0.0.5")
    with MarsApiClient.from_settings() as client, pytest.raises(MarsApiError) as caught:
        client.recent_full_photos("perseverance")
    assert caught.value.code != "blocked_address"  # the fake TLS handshake fails, not the guard
    assert outbound_net.resolve_calls == []
    assert outbound_net.connect_calls
    assert {call["host"] for call in outbound_net.connect_calls} == {"mars-api.test"}
