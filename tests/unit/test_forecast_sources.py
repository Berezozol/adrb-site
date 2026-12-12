"""Parsing and HTTP of the forecast sources (spec stage-4, 6.4; AC-5 .. AC-10).

The recorded responses live in `tests/fixtures/upstream/7timer` and `open_meteo`
(see the README.md of each directory); the oddities are hand-made synthetic fixtures.
No test touches the real network: `respx` with `assert_all_mocked`.
"""

from __future__ import annotations

import contextlib
import copy
import itertools
import json
from datetime import timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
import time_machine

from apps.sky.sources.http import (
    SourceError,
    SourceFormatError,
    SourceRateLimited,
    SourceRequestError,
    SourceUnavailable,
)
from apps.sky.sources.open_meteo import OpenMeteoClient
from apps.sky.sources.open_meteo import parse_forecast as _parse_forecast
from apps.sky.sources.seventimer import (
    CLOUD_COVER_PERCENT,
    WIND_SPEED_LOWER_BOUND,
    SevenTimerClient,
)
from apps.sky.sources.seventimer import parse_astro as _parse_astro
from tests.sky_factories import (
    CLOUD_PERCENT,
    OPEN_METEO_BASE,
    OPEN_METEO_PATH,
    SEVENTIMER_BASE,
    SEVENTIMER_PATH,
    WIND_LOWER_BOUND,
    load_7timer,
    load_open_meteo,
    load_text,
    utc,
)

pytestmark = pytest.mark.unit

INIT = utc(2026, 11, 21, 18)  # "init": "2026112118" in the recording
REC_NOW = utc(2026, 11, 21, 23, 51)  # the moment of the recording (see the README.md files)
SYN_NOW = utc(2026, 11, 26, 0)  # the synthetic fixtures describe the evening of 2026-11-26


def parse_astro(payload, *, now=SYN_NOW):
    return _parse_astro(payload, now=now)


def parse_forecast(payload, *, now=SYN_NOW):
    return _parse_forecast(payload, now=now)


@pytest.fixture(autouse=True)
def _frozen_clock():
    """Clients call the parsers with the current time: the recordings need the recording day."""
    with time_machine.travel(REC_NOW, tick=False):
        yield


def _dec(value: Any) -> Decimal:
    """Wind may be stored as float or Decimal: compare by decimal value."""
    return Decimal(str(value))


# --- AC-5: 7Timer, the recorded response -------------------------------------------------------


def test_cloud_cover_scale_constants_match_table_641():
    assert {code: CLOUD_COVER_PERCENT[code] for code in range(1, 10)} == CLOUD_PERCENT


def test_wind_scale_constants_match_table_641():
    assert {code: _dec(WIND_SPEED_LOWER_BOUND[code]) for code in range(1, 9)} == WIND_LOWER_BOUND


def test_parse_astro_recorded_response_returns_one_point_per_dataseries_element():
    payload = load_7timer()
    forecast = parse_astro(payload, now=REC_NOW)
    assert len(forecast.points) == len(payload["dataseries"]) == 24


def test_parse_astro_recorded_response_returns_init_as_utc_issue_time():
    forecast = parse_astro(load_7timer(), now=REC_NOW)
    assert forecast.issued_at == INIT
    assert forecast.issued_at.utcoffset() == timedelta(0)


def test_parse_astro_recorded_response_returns_raw_body_unchanged():
    payload = load_7timer()
    assert parse_astro(copy.deepcopy(payload), now=REC_NOW).raw == payload


def test_parse_astro_recorded_response_points_lie_on_three_hour_grid_from_init():
    payload = load_7timer()
    times = [p.time for p in parse_astro(payload, now=REC_NOW).points]
    assert times == [INIT + timedelta(hours=item["timepoint"]) for item in payload["dataseries"]]
    assert times[0] == utc(2026, 11, 21, 21)
    assert times[-1] == utc(2026, 11, 24, 18)
    assert all(t.hour % 3 == 0 and t.minute == 0 for t in times)


def test_parse_astro_recorded_response_maps_cloud_codes_to_percent():
    payload = load_7timer()
    points = parse_astro(payload, now=REC_NOW).points
    assert [p.cloud_cover for p in points] == [
        CLOUD_PERCENT[item["cloudcover"]] for item in payload["dataseries"]
    ]
    assert points[0].cloud_cover == 3  # code 1 in the first element
    assert {p.cloud_cover for p in points} >= {3, 13, 25, 50, 88, 97}  # codes 1, 2, 3, 5, 8, 9


def test_parse_astro_recorded_response_keeps_seeing_and_transparency_as_codes():
    payload = load_7timer()
    points = parse_astro(payload, now=REC_NOW).points
    assert [p.seeing for p in points] == [i["seeing"] for i in payload["dataseries"]]
    assert [p.transparency for p in points] == [i["transparency"] for i in payload["dataseries"]]
    assert (points[0].seeing, points[0].transparency) == (5, 2)


def test_parse_astro_recorded_response_wind_is_lower_bound_of_the_code_in_ms():
    payload = load_7timer()
    points = parse_astro(payload, now=REC_NOW).points
    assert [_dec(p.wind_speed) for p in points] == [
        WIND_LOWER_BOUND[i["wind10m"]["speed"]] for i in payload["dataseries"]
    ]
    assert _dec(points[0].wind_speed) == Decimal("0.3")  # code 2


def test_parse_astro_recorded_response_precipitation_type_is_prec_type():
    payload = load_7timer()
    points = parse_astro(payload, now=REC_NOW).points
    assert [p.precipitation_type for p in points] == [i["prec_type"] for i in payload["dataseries"]]
    assert {p.precipitation_type for p in points} == {"none", "rain"}


def test_parse_astro_recorded_response_leaves_layers_and_precipitation_amount_empty():
    for point in parse_astro(load_7timer(), now=REC_NOW).points:
        assert point.cloud_low is None
        assert point.cloud_mid is None
        assert point.cloud_high is None
        assert point.precipitation_mm is None


# --- AC-6: 7Timer oddities ---------------------------------------------------------------------


def test_parse_astro_missing_values_fixture_keeps_every_point_and_nulls_bad_fields():
    forecast = parse_astro(load_7timer("synthetic_missing_values.json"))
    points = forecast.points
    assert [p.time for p in points] == [utc(2026, 11, 26, h) for h in (3, 6, 9, 12, 15, 18)]
    assert (points[0].cloud_cover, points[0].seeing, points[0].transparency) == (13, 3, 3)
    assert points[1].seeing is None and points[1].cloud_cover == 13  # -9999 seeing
    assert points[2].cloud_cover is None and points[2].seeing == 3  # code 0 is out of scale
    assert points[3].cloud_cover is None  # code 10 is out of scale
    assert points[4].precipitation_type == ""  # "hail" is unknown
    assert points[4].cloud_cover == 13
    last = points[5]  # -9999 in cloud cover, transparency and wind
    assert (last.cloud_cover, last.transparency, last.wind_speed) == (None, None, None)
    assert last.seeing == 3 and last.precipitation_type == "none"


def _with_point(**changes: Any) -> dict[str, Any]:
    payload = load_7timer("synthetic_missing_values.json")
    point = payload["dataseries"][0]
    for key, value in changes.items():
        if key == "wind":
            point["wind10m"]["speed"] = value
        else:
            point[key] = value
    payload["dataseries"] = [point]
    return payload


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"cloudcover": 0}, "cloud_cover"),
        ({"cloudcover": 10}, "cloud_cover"),
        ({"cloudcover": -9999}, "cloud_cover"),
        ({"cloudcover": None}, "cloud_cover"),
        ({"cloudcover": "3"}, "cloud_cover"),
        ({"seeing": 0}, "seeing"),
        ({"seeing": 9}, "seeing"),
        ({"seeing": -9999}, "seeing"),
        ({"transparency": 0}, "transparency"),
        ({"transparency": 9}, "transparency"),
        ({"wind": 0}, "wind_speed"),
        ({"wind": 9}, "wind_speed"),
        ({"wind": -9999}, "wind_speed"),
    ],
    ids=lambda v: str(v),
)
def test_parse_astro_value_outside_scale_returns_none_for_that_field_only(changes, field):
    (point,) = parse_astro(_with_point(**changes)).points
    assert getattr(point, field) is None
    others = {"cloud_cover", "seeing", "transparency", "wind_speed"} - {field}
    assert all(getattr(point, name) is not None for name in others)


@pytest.mark.parametrize("prec_type", ["hail", "", None, "RAIN", 3])
def test_parse_astro_unknown_precipitation_type_returns_empty_string(prec_type):
    (point,) = parse_astro(_with_point(prec_type=prec_type)).points
    assert point.precipitation_type == ""


@pytest.mark.parametrize("prec_type", ["none", "rain", "snow", "frzr", "icep"])
def test_parse_astro_known_precipitation_type_is_kept(prec_type):
    (point,) = parse_astro(_with_point(prec_type=prec_type)).points
    assert point.precipitation_type == prec_type


def test_parse_astro_element_without_integer_timepoint_is_skipped():
    payload = load_7timer("synthetic_missing_values.json")
    payload["dataseries"][1]["timepoint"] = "6"
    del payload["dataseries"][2]["timepoint"]
    payload["dataseries"][3]["timepoint"] = -3
    payload["dataseries"][4]["timepoint"] = None
    times = [p.time for p in parse_astro(payload).points]
    assert times == [utc(2026, 11, 26, 3), utc(2026, 11, 26, 18)]


@pytest.mark.parametrize(
    "name",
    [
        "synthetic_empty_dataseries.json",
        "synthetic_bad_init.json",
        "synthetic_duplicate_timepoint.json",
    ],
)
def test_parse_astro_broken_fixture_raises_format_error(name):
    with pytest.raises(SourceFormatError):
        parse_astro(load_7timer(name))


@pytest.mark.parametrize(
    "payload",
    [None, [], "text", 42, {}, {"init": "2026112600"}, {"dataseries": [{"timepoint": 3}]}],
    ids=["none", "list", "string", "number", "empty-object", "no-dataseries", "no-init"],
)
def test_parse_astro_payload_of_wrong_shape_raises_format_error(payload):
    with pytest.raises(SourceFormatError):
        parse_astro(payload)


@pytest.mark.parametrize(
    "init",
    ["", "2026112", "20261126000", "20261126ab", 2026112600, None, "2026-11-26"],
    ids=["empty", "7-digits", "11-digits", "letters", "int", "null", "dashes"],
)
def test_parse_astro_init_not_ten_digits_raises_format_error(init):
    payload = load_7timer("synthetic_missing_values.json")
    payload["init"] = init
    with pytest.raises(SourceFormatError):
        parse_astro(payload)


@pytest.mark.parametrize("dataseries", [None, {}, "x", 5], ids=["null", "object", "str", "int"])
def test_parse_astro_dataseries_not_a_list_raises_format_error(dataseries):
    payload = load_7timer("synthetic_missing_values.json")
    payload["dataseries"] = dataseries
    with pytest.raises(SourceFormatError):
        parse_astro(payload)


# --- AC-7: Open-Meteo, the recorded response ---------------------------------------------------


def test_parse_forecast_recorded_response_returns_one_point_per_hour():
    payload = load_open_meteo()
    forecast = parse_forecast(payload, now=REC_NOW)
    assert len(forecast.points) == len(payload["hourly"]["time"]) == 72


def test_parse_forecast_recorded_response_times_are_utc_on_the_hour():
    points = parse_forecast(load_open_meteo(), now=REC_NOW).points
    assert points[0].time == utc(2026, 11, 21, 0)
    assert points[-1].time == utc(2026, 11, 23, 23)
    assert all(p.time.utcoffset() == timedelta(0) and p.time.minute == 0 for p in points)
    assert [b.time - a.time for a, b in itertools.pairwise(points)] == [timedelta(hours=1)] * 71


def test_parse_forecast_recorded_response_cloud_fields_are_integers_0_to_100():
    payload = load_open_meteo()
    hourly = payload["hourly"]
    points = parse_forecast(payload, now=REC_NOW).points
    for field, key in [
        ("cloud_cover", "cloud_cover"),
        ("cloud_low", "cloud_cover_low"),
        ("cloud_mid", "cloud_cover_mid"),
        ("cloud_high", "cloud_cover_high"),
    ]:
        values = [getattr(p, field) for p in points]
        assert values == hourly[key]
        assert all(type(v) is int and 0 <= v <= 100 for v in values)


def test_parse_forecast_recorded_response_precipitation_and_wind_are_decimals_with_one_place():
    payload = load_open_meteo()
    hourly = payload["hourly"]
    points = parse_forecast(payload, now=REC_NOW).points
    for point in points:
        assert isinstance(point.precipitation_mm, Decimal)
        assert isinstance(point.wind_speed, Decimal)
        assert point.precipitation_mm.as_tuple().exponent == -1
        assert point.wind_speed.as_tuple().exponent == -1
    assert [p.precipitation_mm for p in points] == [
        Decimal(str(v)) for v in hourly["precipitation"]
    ]
    assert [p.wind_speed for p in points] == [Decimal(str(v)) for v in hourly["wind_speed_10m"]]
    assert points[2].precipitation_mm == Decimal("0.1")
    assert points[0].wind_speed == Decimal("2.9")


def test_parse_forecast_recorded_response_has_no_seeing_transparency_type_or_issue_time():
    forecast = parse_forecast(load_open_meteo(), now=REC_NOW)
    assert forecast.issued_at is None
    for point in forecast.points:
        assert point.seeing is None
        assert point.transparency is None
        assert point.precipitation_type == ""


def test_parse_forecast_recorded_response_returns_raw_body_unchanged():
    payload = load_open_meteo()
    assert parse_forecast(copy.deepcopy(payload), now=REC_NOW).raw == payload


# --- AC-8: Open-Meteo oddities -----------------------------------------------------------------


def test_parse_forecast_nulls_fixture_keeps_every_hour_and_nulls_missing_values():
    points = parse_forecast(load_open_meteo("synthetic_nulls.json")).points
    assert [p.time for p in points] == [utc(2026, 11, 26, h) for h in (19, 20, 21, 22)]
    assert points[0].cloud_cover == 46  # 45.5 rounds half up
    assert type(points[0].cloud_cover) is int
    assert (points[1].cloud_cover, points[1].cloud_low, points[1].precipitation_mm) == (
        None,
        None,
        None,
    )
    assert points[1].wind_speed == Decimal("3.5")
    assert (points[2].cloud_mid, points[2].wind_speed) == (None, None)
    assert (points[2].cloud_cover, points[2].precipitation_mm) == (80, Decimal("0.1"))
    assert points[3].cloud_high is None
    assert (points[3].precipitation_mm, points[3].wind_speed) == (Decimal("2.3"), Decimal("4.3"))


@pytest.mark.parametrize(
    "name",
    [
        "synthetic_length_mismatch.json",
        "synthetic_wrong_units.json",
        "synthetic_local_time.json",
    ],
)
def test_parse_forecast_broken_fixture_raises_format_error(name):
    with pytest.raises(SourceFormatError):
        parse_forecast(load_open_meteo(name))


def _mutated(mutate) -> dict[str, Any]:
    payload = load_open_meteo("synthetic_nulls.json")
    mutate(payload)
    return payload


@pytest.mark.parametrize(
    "mutate",
    [
        lambda p: p["hourly"].pop("time"),
        lambda p: p.pop("hourly"),
        lambda p: p.update(hourly=[]),
        lambda p: p["hourly"].pop("cloud_cover_low"),
        lambda p: p["hourly"].pop("wind_speed_10m"),
        lambda p: p["hourly"].update(time="2026-11-26T19:00"),
        lambda p: p["hourly"].update(time=["2026-11-26 19:00"] * 4),
        lambda p: p["hourly"].update(time=["2026-11-26T19:00:00Z"] * 4),
        lambda p: p["hourly"].update(time=["2026-11-26T19:00:00"] * 4),
        lambda p: p["hourly"].update(time=["26.11.2026 19:00"] * 4),
        lambda p: p["hourly"].update(time=[1796065200] * 4),
        lambda p: p.update(utc_offset_seconds=-3600),
        lambda p: p["hourly_units"].update(wind_speed_10m="mph"),
        lambda p: p["hourly_units"].pop("wind_speed_10m"),
    ],
    ids=[
        "no-time",
        "no-hourly",
        "hourly-not-object",
        "no-cloud-low",
        "no-wind",
        "time-not-list",
        "time-with-space",
        "time-with-zone",
        "time-with-seconds",
        "time-dotted",
        "time-epoch",
        "negative-offset",
        "units-mph",
        "no-wind-units",
    ],
)
def test_parse_forecast_payload_not_matching_the_format_raises_format_error(mutate):
    with pytest.raises(SourceFormatError):
        parse_forecast(_mutated(mutate))


@pytest.mark.parametrize("payload", [None, [], "text", 7], ids=["none", "list", "str", "int"])
def test_parse_forecast_payload_of_wrong_shape_raises_format_error(payload):
    with pytest.raises(SourceFormatError):
        parse_forecast(payload)


def test_parse_forecast_missing_utc_offset_is_accepted_as_zero():
    payload = load_open_meteo("synthetic_nulls.json")
    del payload["utc_offset_seconds"]
    assert len(parse_forecast(payload).points) == 4


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, 0), (100, 100), (45.5, 46), (45.4, 45), (0.5, 1), (-1, None), (101, None), ("5", None)],
    ids=["zero", "hundred", "45.5", "45.4", "half", "negative", "over-100", "string"],
)
def test_parse_forecast_cloud_value_is_rounded_half_up_or_dropped_when_out_of_range(
    value, expected
):
    payload = load_open_meteo("synthetic_nulls.json")
    payload["hourly"]["cloud_cover"][1] = value
    assert parse_forecast(payload).points[1].cloud_cover == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, Decimal("0.0")),
        (0.04, Decimal("0.0")),
        (2.34, Decimal("2.3")),
        (-0.1, None),
        ("1", None),
    ],
    ids=["zero", "0.04", "2.34", "negative", "string"],
)
def test_parse_forecast_precipitation_is_decimal_one_place_or_dropped(value, expected):
    payload = load_open_meteo("synthetic_nulls.json")
    payload["hourly"]["precipitation"][1] = value
    assert parse_forecast(payload).points[1].precipitation_mm == expected


# --- HTTP: routes and helpers ------------------------------------------------------------------

CLIENTS = {
    "7timer": {
        "cls": SevenTimerClient,
        "base": SEVENTIMER_BASE,
        "path": SEVENTIMER_PATH,
        "ok_body": lambda: load_text("7timer", "astro_kalemegdan.json"),
        "ok_headers": {"Content-Type": "text/html; charset=UTF-8"},
        "points": 24,
    },
    "open-meteo": {
        "cls": OpenMeteoClient,
        "base": OPEN_METEO_BASE,
        "path": OPEN_METEO_PATH,
        "ok_body": lambda: load_text("open_meteo", "forecast_kalemegdan.json"),
        "ok_headers": {"Content-Type": "application/json; charset=utf-8"},
        "points": 72,
    },
}
LAT = Decimal("44.8233")
LON = Decimal("20.4503")


def _client(name: str, **kwargs: Any):
    spec = CLIENTS[name]
    kwargs.setdefault("backoff_seconds", 0)
    return spec["cls"](spec["base"], user_agent="adrb-site/test", **kwargs)


def _route(router, name: str):
    spec = CLIENTS[name]
    return router.get(f"{spec['base']}{spec['path']}")


def _ok(name: str) -> httpx.Response:
    spec = CLIENTS[name]
    return httpx.Response(200, content=spec["ok_body"](), headers=spec["ok_headers"])


def _fetch(name: str):
    with _client(name) as client:
        return client.fetch(LAT, LON)


@pytest.fixture(params=list(CLIENTS))
def source(request) -> str:
    return request.param


# --- AC-9: HTTP policy of both clients (table 6.4.4) -------------------------------------------


def test_fetch_ok_response_returns_normalized_forecast(forecast_mock, source):
    route = _route(forecast_mock, source).mock(return_value=_ok(source))
    forecast = _fetch(source)
    assert len(forecast.points) == CLIENTS[source]["points"]
    assert route.call_count == 1


@pytest.mark.parametrize("status", [500, 502, 503, 504])
def test_fetch_retryable_5xx_three_times_raises_unavailable_after_three_requests(
    forecast_mock, source, status
):
    route = _route(forecast_mock, source).mock(return_value=httpx.Response(status))
    with pytest.raises(SourceUnavailable) as caught:
        _fetch(source)
    assert route.call_count == 3
    assert caught.value.status == status
    assert str(status) in str(caught.value)


def test_fetch_two_503_then_200_returns_forecast_after_three_requests(forecast_mock, source):
    route = _route(forecast_mock, source).mock(
        side_effect=[httpx.Response(503), httpx.Response(503), _ok(source)]
    )
    forecast = _fetch(source)
    assert len(forecast.points) == CLIENTS[source]["points"]
    assert route.call_count == 3


def test_fetch_503_then_200_returns_forecast_after_two_requests(forecast_mock, source):
    route = _route(forecast_mock, source).mock(side_effect=[httpx.Response(503), _ok(source)])
    _fetch(source)
    assert route.call_count == 2


@pytest.mark.parametrize("status", [501, 505, 520])
def test_fetch_other_5xx_raises_unavailable_without_retry(forecast_mock, source, status):
    route = _route(forecast_mock, source).mock(return_value=httpx.Response(status))
    with pytest.raises(SourceUnavailable):
        _fetch(source)
    assert route.call_count == 1


def test_fetch_429_raises_rate_limited_without_retry(forecast_mock, source):
    route = _route(forecast_mock, source).mock(return_value=httpx.Response(429))
    with pytest.raises(SourceRateLimited):
        _fetch(source)
    assert route.call_count == 1


def test_fetch_429_with_retry_after_exposes_seconds(forecast_mock, source):
    _route(forecast_mock, source).mock(
        return_value=httpx.Response(429, headers={"Retry-After": "120"})
    )
    with pytest.raises(SourceRateLimited) as caught:
        _fetch(source)
    assert caught.value.retry_after == 120
    assert caught.value.status == 429


def test_fetch_open_meteo_429_fixture_raises_rate_limited_with_one_request(forecast_mock):
    route = _route(forecast_mock, "open-meteo").mock(
        return_value=httpx.Response(
            429,
            content=load_text("open_meteo", "synthetic_error_429.json"),
            headers={"Retry-After": "60"},
        )
    )
    with pytest.raises(SourceRateLimited):
        _fetch("open-meteo")
    assert route.call_count == 1


@pytest.mark.parametrize("status", [400, 401, 403, 404, 301, 302, 308])
def test_fetch_4xx_and_3xx_raise_request_error_without_retry(forecast_mock, source, status):
    route = _route(forecast_mock, source).mock(
        return_value=httpx.Response(status, headers={"Location": "https://example.org/"})
    )
    with pytest.raises(SourceRequestError) as caught:
        _fetch(source)
    assert route.call_count == 1
    assert caught.value.status == status


def test_fetch_redirect_is_not_followed(forecast_mock, source):
    target = forecast_mock.get("https://elsewhere.test/")
    _route(forecast_mock, source).mock(
        return_value=httpx.Response(302, headers={"Location": "https://elsewhere.test/"})
    )
    with pytest.raises(SourceRequestError):
        _fetch(source)
    assert target.call_count == 0


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectTimeout("connect timed out"),
        httpx.ReadTimeout("read timed out"),
        httpx.ConnectError("connection refused"),
        httpx.RemoteProtocolError("server disconnected"),
    ],
    ids=["connect-timeout", "read-timeout", "connect-error", "dropped-connection"],
)
def test_fetch_network_failure_three_times_raises_unavailable_after_three_requests(
    forecast_mock, source, error
):
    route = _route(forecast_mock, source).mock(side_effect=error)
    with pytest.raises(SourceUnavailable):
        _fetch(source)
    assert route.call_count == 3


def test_fetch_timeout_then_200_returns_forecast(forecast_mock, source):
    route = _route(forecast_mock, source).mock(side_effect=[httpx.ConnectTimeout("t"), _ok(source)])
    _fetch(source)
    assert route.call_count == 2


def test_fetch_body_over_limit_raises_format_error_without_retry(forecast_mock, source):
    body = b"{" + b" " * 2_000_001 + b"}"
    route = _route(forecast_mock, source).mock(
        return_value=httpx.Response(200, content=body, headers={"Content-Type": "application/json"})
    )
    with pytest.raises(SourceFormatError):
        _fetch(source)
    assert route.call_count == 1


def test_fetch_body_over_custom_limit_raises_format_error(forecast_mock, source):
    route = _route(forecast_mock, source).mock(return_value=_ok(source))
    with pytest.raises(SourceFormatError), _client(source, max_bytes=1000) as client:
        client.fetch(LAT, LON)
    assert route.call_count == 1


@pytest.mark.parametrize("status", [201, 204, 206])
def test_fetch_success_status_other_than_200_raises_format_error(forecast_mock, source, status):
    route = _route(forecast_mock, source).mock(return_value=httpx.Response(status, content=b"{}"))
    with pytest.raises(SourceFormatError):
        _fetch(source)
    assert route.call_count == 1


@pytest.mark.parametrize(
    "body",
    [b"", b"<html>Bad gateway</html>", b"null", b"[]", b'{"x": 1}'],
    ids=["empty", "html", "null", "list", "object-without-data"],
)
def test_fetch_200_body_not_in_the_format_raises_format_error_without_retry(
    forecast_mock, source, body
):
    route = _route(forecast_mock, source).mock(
        return_value=httpx.Response(200, content=body, headers={"Content-Type": "text/html"})
    )
    with pytest.raises(SourceFormatError):
        _fetch(source)
    assert route.call_count == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(503),
        httpx.Response(429),
        httpx.Response(404),
        httpx.Response(200, content=b"nope"),
        httpx.ConnectTimeout("t"),
        httpx.ReadError("r"),
    ],
    ids=["503", "429", "404", "not-json", "timeout", "read-error"],
)
def test_fetch_failure_never_leaks_an_httpx_exception(forecast_mock, source, response):
    route = _route(forecast_mock, source)
    if isinstance(response, Exception):
        route.mock(side_effect=response)
    else:
        route.mock(return_value=response)
    with pytest.raises(SourceError) as caught:
        _fetch(source)
    assert not isinstance(caught.value, httpx.HTTPError)


def test_fetch_error_classes_share_the_source_error_base():
    for cls in (SourceUnavailable, SourceRateLimited, SourceRequestError, SourceFormatError):
        assert issubclass(cls, SourceError)


# --- Open-Meteo: error body with a reason ------------------------------------------------------


def test_fetch_open_meteo_400_with_reason_raises_request_error_that_mentions_the_reason(
    forecast_mock,
):
    route = _route(forecast_mock, "open-meteo").mock(
        return_value=httpx.Response(
            400,
            content=json.dumps({"error": True, "reason": "X"}),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
    )
    with pytest.raises(SourceRequestError) as caught:
        _fetch("open-meteo")
    assert "X" in str(caught.value)
    assert caught.value.status == 400
    assert route.call_count == 1


def test_fetch_open_meteo_recorded_400_fixture_raises_request_error_with_its_reason(forecast_mock):
    body = load_text("open_meteo", "error_400_bad_variable.json")
    reason = json.loads(body)["reason"]
    _route(forecast_mock, "open-meteo").mock(
        return_value=httpx.Response(
            400, content=body, headers={"Content-Type": "application/json; charset=utf-8"}
        )
    )
    with pytest.raises(SourceRequestError) as caught:
        _fetch("open-meteo")
    assert reason[:40] in str(caught.value)


def test_fetch_open_meteo_400_without_json_body_raises_request_error(forecast_mock):
    _route(forecast_mock, "open-meteo").mock(return_value=httpx.Response(400, content=b"oops"))
    with pytest.raises(SourceRequestError):
        _fetch("open-meteo")


def test_fetch_7timer_content_type_text_html_with_json_body_is_parsed(forecast_mock):
    route = _route(forecast_mock, "7timer").mock(
        return_value=httpx.Response(
            200,
            content=load_text("7timer", "astro_kalemegdan.json"),
            headers={"Content-Type": "text/html; charset=UTF-8"},
        )
    )
    forecast = _fetch("7timer")
    assert forecast.issued_at == INIT
    assert route.call_count == 1


def test_fetch_7timer_not_json_text_fixture_raises_format_error(forecast_mock):
    _route(forecast_mock, "7timer").mock(
        return_value=httpx.Response(
            200,
            content=load_text("7timer", "synthetic_not_json.txt"),
            headers={"Content-Type": "text/html"},
        )
    )
    with pytest.raises(SourceFormatError):
        _fetch("7timer")


@pytest.mark.parametrize(
    "name",
    [
        "synthetic_empty_dataseries.json",
        "synthetic_bad_init.json",
        "synthetic_duplicate_timepoint.json",
    ],
)
def test_fetch_7timer_broken_fixture_raises_format_error(forecast_mock, name):
    _route(forecast_mock, "7timer").mock(
        return_value=httpx.Response(200, content=load_text("7timer", name))
    )
    with pytest.raises(SourceFormatError):
        _fetch("7timer")


@pytest.mark.parametrize(
    "name",
    ["synthetic_length_mismatch.json", "synthetic_wrong_units.json", "synthetic_local_time.json"],
)
def test_fetch_open_meteo_broken_fixture_raises_format_error(forecast_mock, name):
    _route(forecast_mock, "open-meteo").mock(
        return_value=httpx.Response(200, content=load_text("open_meteo", name))
    )
    with pytest.raises(SourceFormatError):
        _fetch("open-meteo")


# --- AC-10: the request itself -----------------------------------------------------------------

OPEN_METEO_QUERY = {
    "latitude": "44.8233",
    "longitude": "20.4503",
    "hourly": (
        "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,precipitation,wind_speed_10m"
    ),
    "wind_speed_unit": "ms",
    "forecast_days": "3",
}
SEVENTIMER_QUERY = {
    "lon": "20.4503",
    "lat": "44.8233",
    "ac": "0",
    "unit": "metric",
    "output": "json",
    "tzshift": "0",
}


def _sent_request(forecast_mock, name: str, lat=LAT, lon=LON) -> httpx.Request:
    route = _route(forecast_mock, name).mock(return_value=_ok(name))
    with CLIENTS[name]["cls"].from_settings() as client:
        client.fetch(lat, lon)
    assert route.call_count == 1
    return route.calls.last.request


def test_fetch_7timer_sends_get_to_astro_php_with_exactly_the_documented_parameters(forecast_mock):
    request = _sent_request(forecast_mock, "7timer")
    assert request.method == "GET"
    assert request.url.path == "/bin/astro.php"
    assert dict(request.url.params) == SEVENTIMER_QUERY
    assert len(request.url.params) == len(SEVENTIMER_QUERY)


def test_fetch_open_meteo_sends_get_to_v1_forecast_with_exactly_the_documented_parameters(
    forecast_mock,
):
    request = _sent_request(forecast_mock, "open-meteo")
    assert request.method == "GET"
    assert request.url.path == "/v1/forecast"
    assert dict(request.url.params) == OPEN_METEO_QUERY
    assert len(request.url.params) == len(OPEN_METEO_QUERY)
    assert "timezone" not in request.url.params


@pytest.mark.parametrize("name", list(CLIENTS))
@pytest.mark.parametrize(
    ("lat", "lon", "shown_lat", "shown_lon"),
    [
        (Decimal("44.823300"), Decimal("20.450300"), "44.8233", "20.4503"),
        (Decimal("44.8"), Decimal("20.45"), "44.8000", "20.4500"),
    ],
    ids=["six-places", "short"],
)
def test_fetch_coordinates_are_sent_with_four_decimal_places(
    forecast_mock, name, lat, lon, shown_lat, shown_lon
):
    request = _sent_request(forecast_mock, name, lat, lon)
    params = request.url.params
    lat_key, lon_key = ("lat", "lon") if name == "7timer" else ("latitude", "longitude")
    assert (params[lat_key], params[lon_key]) == (shown_lat, shown_lon)


@pytest.mark.parametrize("name", list(CLIENTS))
def test_fetch_sends_user_agent_with_application_version_and_json_accept(
    forecast_mock, name, settings
):
    request = _sent_request(forecast_mock, name)
    assert request.headers["User-Agent"] == f"adrb-site/{settings.APP_VERSION}"
    assert request.headers["Accept"] == "application/json"
    assert request.headers["Accept-Encoding"] == "identity"


def test_from_settings_7timer_takes_base_address_from_setting(forecast_mock, settings):
    settings.SEVENTIMER_BASE_URL = "https://www.7timer.info"
    route = forecast_mock.get("https://www.7timer.info/bin/astro.php").mock(
        return_value=_ok("7timer")
    )
    with SevenTimerClient.from_settings() as client:
        client.fetch(LAT, LON)
    assert route.call_count == 1
    assert route.calls.last.request.url.scheme == "https"


def test_from_settings_open_meteo_takes_base_address_from_setting(forecast_mock, settings):
    settings.OPEN_METEO_BASE_URL = "https://open-meteo.example"
    route = forecast_mock.get("https://open-meteo.example/v1/forecast").mock(
        return_value=_ok("open-meteo")
    )
    with OpenMeteoClient.from_settings() as client:
        client.fetch(LAT, LON)
    assert route.call_count == 1


def test_clients_return_forecast_with_issue_time_only_for_7timer(forecast_mock):
    _route(forecast_mock, "7timer").mock(return_value=_ok("7timer"))
    _route(forecast_mock, "open-meteo").mock(return_value=_ok("open-meteo"))
    assert _fetch("7timer").issued_at == INIT
    assert _fetch("open-meteo").issued_at is None


# --- plausibility of the response (spec 6.4.3, review of stage 4) ------------------------------


def _om_payload(times: list[str], **overrides) -> dict:
    payload = load_open_meteo("synthetic_nulls.json")
    n = len(times)
    payload["hourly"] = {
        "time": times,
        "cloud_cover": [10] * n,
        "cloud_cover_low": [0] * n,
        "cloud_cover_mid": [0] * n,
        "cloud_cover_high": [0] * n,
        "precipitation": [0.0] * n,
        "wind_speed_10m": [3.0] * n,
    }
    payload["hourly"].update(overrides)
    return payload


def _st_payload(init: str, timepoints: list[Any]) -> dict:
    payload = load_7timer("synthetic_missing_values.json")
    template = payload["dataseries"][0]
    payload["init"] = init
    payload["dataseries"] = [{**copy.deepcopy(template), "timepoint": t} for t in timepoints]
    return payload


def test_parse_forecast_empty_hourly_fixture_raises_format_error():
    with pytest.raises(SourceFormatError):
        parse_forecast(load_open_meteo("synthetic_empty_hourly.json"))


def test_parse_forecast_empty_time_list_raises_format_error():
    with pytest.raises(SourceFormatError):
        parse_forecast(_om_payload([]))


@pytest.mark.parametrize(
    "times",
    [
        ["1970-01-01T00:00"] * 3,
        ["2026-11-26T01:00", "1970-01-01T00:00"],
        ["2026-11-23T23:00", "2026-11-26T01:00"],
        ["2026-11-26T01:00", "2026-12-12T01:00"],
    ],
    ids=["epoch", "one-element-epoch", "just-over-two-days-ago", "just-over-16-days-ahead"],
)
def test_parse_forecast_time_outside_two_days_back_and_16_days_ahead_raises_format_error(times):
    with pytest.raises(SourceFormatError):
        parse_forecast(_om_payload(times))


@pytest.mark.parametrize(
    "times",
    [["2026-11-24T00:00", "2026-11-26T01:00"], ["2026-11-26T01:00", "2026-12-11T23:00"]],
    ids=["two-days-back-edge", "16-days-ahead-edge"],
)
def test_parse_forecast_time_inside_the_allowed_interval_is_accepted(times):
    assert len(parse_forecast(_om_payload(times)).points) == 2


@pytest.mark.parametrize(
    "times",
    [["2026-11-24T10:00", "2026-11-25T10:00"], ["2026-12-01T10:00", "2026-12-02T10:00"]],
    ids=["all-in-the-past", "all-beyond-three-days"],
)
def test_parse_forecast_no_point_in_the_next_three_days_raises_format_error(times):
    with pytest.raises(SourceFormatError):
        parse_forecast(_om_payload(times))


def test_parse_forecast_huge_precipitation_is_none_or_format_error():
    payload = _om_payload(["2026-11-26T01:00", "2026-11-26T02:00"], precipitation=[1e300, 1.0])
    try:
        points = parse_forecast(payload).points
    except SourceFormatError:
        return
    assert points[0].precipitation_mm is None
    assert points[1].precipitation_mm == Decimal("1.0")


@pytest.mark.parametrize("value", [1e300, float("inf"), 1e9, -1e300], ids=str)
@pytest.mark.parametrize("key", ["precipitation", "wind_speed_10m", "cloud_cover"])
def test_parse_forecast_absurd_number_never_raises_anything_but_format_error(key, value):
    payload = _om_payload(["2026-11-26T01:00", "2026-11-26T02:00"], **{key: [value, 1]})
    with contextlib.suppress(SourceFormatError):
        parse_forecast(payload)


@pytest.mark.parametrize("init", ["9999123121", "0001010100", "2026112699"])
def test_parse_astro_implausible_init_raises_format_error(init):
    with pytest.raises(SourceFormatError):
        parse_astro(_st_payload(init, [3, 6]))


@pytest.mark.parametrize(
    ("init", "ok"),
    [
        ("2026112400", True),  # exactly two days before now
        ("2026112323", False),
        ("2026112700", True),  # exactly one day after now
        ("2026112701", False),
    ],
)
def test_parse_astro_init_must_lie_within_two_days_back_and_one_day_ahead(init, ok):
    payload = _st_payload(init, list(range(3, 75, 3)))
    if ok:
        assert parse_astro(payload).points
    else:
        with pytest.raises(SourceFormatError):
            parse_astro(payload)


@pytest.mark.parametrize("timepoint", [10**6, 401, 10**12])
def test_parse_astro_huge_timepoint_raises_format_error(timepoint):
    with pytest.raises(SourceFormatError):
        parse_astro(_st_payload("2026112600", [3, timepoint]))


def test_parse_astro_no_point_in_the_next_three_days_raises_format_error():
    # init two days ago, every point lies before now
    with pytest.raises(SourceFormatError):
        parse_astro(_st_payload("2026112400", [3, 6]))


def test_parse_astro_replayed_recording_at_a_later_date_raises_format_error():
    with pytest.raises(SourceFormatError):
        parse_astro(load_7timer(), now=utc(2026, 11, 26, 11))


def test_parse_forecast_replayed_recording_at_a_later_date_raises_format_error():
    with pytest.raises(SourceFormatError):
        parse_forecast(load_open_meteo(), now=utc(2026, 11, 26, 11))


# --- client parameters (review: timeouts, pauses, TLS, deadline) -------------------------------


def _timeouts(forecast_mock, name: str) -> dict:
    route = _route(forecast_mock, name).mock(return_value=_ok(name))
    with CLIENTS[name]["cls"].from_settings() as client:
        client.fetch(LAT, LON)
    return route.calls.last.request.extensions["timeout"]


def test_from_settings_7timer_uses_connect_5_and_read_30_seconds(forecast_mock):
    timeout = _timeouts(forecast_mock, "7timer")
    assert (timeout["connect"], timeout["read"]) == (5.0, 30.0)


def test_from_settings_open_meteo_uses_connect_5_and_read_15_seconds(forecast_mock):
    timeout = _timeouts(forecast_mock, "open-meteo")
    assert (timeout["connect"], timeout["read"]) == (5.0, 15.0)


@pytest.mark.parametrize("name", list(CLIENTS))
def test_from_settings_three_503_pause_five_then_ten_seconds(forecast_mock, monkeypatch, name):
    pauses: list[float] = []
    monkeypatch.setattr("time.sleep", lambda seconds: pauses.append(float(seconds)))
    route = _route(forecast_mock, name).mock(return_value=httpx.Response(503))
    with pytest.raises(SourceUnavailable), CLIENTS[name]["cls"].from_settings() as client:
        client.fetch(LAT, LON)
    assert route.call_count == 3
    assert pauses == [5.0, 10.0]


@pytest.mark.parametrize("name", list(CLIENTS))
def test_clients_keep_tls_verification_enabled_and_do_not_follow_redirects(monkeypatch, name):
    seen: list[dict] = []
    real = httpx.Client

    class Spy(real):  # type: ignore[misc, valid-type]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            seen.append(kwargs)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "Client", Spy)
    CLIENTS[name]["cls"].from_settings().close()
    assert seen
    assert all(kw.get("verify", True) is True for kw in seen)
    assert all(kw.get("follow_redirects") is False for kw in seen)


@pytest.mark.parametrize("name", list(CLIENTS))
def test_fetch_body_read_slower_than_sixty_seconds_raises_unavailable(
    forecast_mock, monkeypatch, name
):
    ticks = itertools.count(0, 61)  # every reading of the clock is 61 s later
    monkeypatch.setattr("time.monotonic", lambda: float(next(ticks)))
    _route(forecast_mock, name).mock(return_value=_ok(name))
    with pytest.raises(SourceUnavailable):
        _fetch(name)


# --- Stage 9: no compression, no internal addresses (ADR 0013; AC-9, AC-10, AC-11) -------------


@pytest.mark.parametrize("name", list(CLIENTS))
def test_fetch_compressed_response_is_refused_at_once_naming_the_content_encoding(
    forecast_mock, name
):
    import gzip

    spec = CLIENTS[name]
    route = _route(forecast_mock, name).mock(
        return_value=httpx.Response(
            200,
            content=gzip.compress(spec["ok_body"]().encode()),
            headers={**spec["ok_headers"], "Content-Encoding": "gzip"},
        )
    )
    with pytest.raises(SourceFormatError) as caught:
        _fetch(name)
    assert "Content-Encoding" in str(caught.value)
    assert "gzip" in str(caught.value)
    assert caught.value.status == 200
    assert route.call_count == 1


@pytest.mark.parametrize("encoding", ["identity", ""], ids=["identity", "empty"])
@pytest.mark.parametrize("name", list(CLIENTS))
def test_fetch_response_with_identity_or_empty_content_encoding_is_accepted(
    forecast_mock, name, encoding
):
    spec = CLIENTS[name]
    _route(forecast_mock, name).mock(
        return_value=httpx.Response(
            200,
            content=spec["ok_body"](),
            headers={**spec["ok_headers"], "Content-Encoding": encoding},
        )
    )
    assert len(_fetch(name).points) == spec["points"]


@pytest.mark.parametrize("name", list(CLIENTS))
def test_fetch_host_resolving_to_a_private_address_raises_blocked_without_a_retry(
    outbound_net, name
):
    outbound_net.resolve_to("10.0.0.5")
    with (
        pytest.raises(SourceRequestError) as caught,
        CLIENTS[name]["cls"].from_settings() as client,
    ):
        client.fetch(LAT, LON)
    assert caught.value.reason == "blocked_address"
    assert "non-public address" in str(caught.value)
    assert len(outbound_net.resolve_calls) == 1
    assert outbound_net.connect_calls == []


def test_fetch_7timer_proxy_variables_of_the_environment_are_not_used(monkeypatch, outbound_net):
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("ALL_PROXY", "http://proxy.invalid:3128")
    outbound_net.resolve_to("10.0.0.5")
    with pytest.raises(SourceRequestError) as caught, SevenTimerClient.from_settings() as client:
        client.fetch(LAT, LON)
    # The guard resolved the source host itself: the request did not go to the proxy.
    assert caught.value.reason == "blocked_address"
    assert outbound_net.resolve_calls == [("www.7timer.info", 443)]
