"""Verdict rules: `expected_hours`, `expected_points`, `evaluate` (spec stage-4, 6.3.2, 6.3.4).

Pure logic: points are unsaved `ForecastPoint` objects, nothing touches the database or network.
The window is 2026-11-27 19:00Z-22:00Z (a winter Friday, 20:00-23:00 in Belgrade).
Every row of table 6.3.4 is one parametrized case; reasons are compared with their parameters
and in the order of the table. Critique fix F3 (spec 6.2.2): a cloud reason also names the other
source when the two sources fall into different cloud bands (`other_cloud`, `other_source`).
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from apps.sky.services import Window, expected_hours, expected_points
from apps.sky.verdict import cloud_band, evaluate
from tests.sky_factories import om_point, st_point, utc

pytestmark = pytest.mark.unit

OM = "Open-Meteo"
ST = "7Timer"
WINDOW = Window(start=utc(2026, 11, 27, 19), end=utc(2026, 11, 27, 22))
DAY = (2026, 11, 27)


# --- 6.3.2: expected points of a window -------------------------------------------------------


def _window(start: tuple[int, int, int, int, int], end: tuple[int, int, int, int, int]) -> Window:
    return Window(start=utc(*start), end=utc(*end))


EXPECTED = [
    ((2026, 11, 27, 19, 0), (2026, 11, 27, 22, 0), [19, 20, 21, 22], [18, 21]),
    ((2026, 11, 27, 19, 30), (2026, 11, 27, 21, 0), [19, 20, 21], [21]),
    ((2026, 11, 27, 18, 0), (2026, 11, 27, 21, 0), [18, 19, 20, 21], [18, 21]),
    ((2026, 11, 27, 19, 30), (2026, 11, 27, 22, 30), [19, 20, 21, 22], [21]),
    ((2026, 11, 27, 22, 0), (2026, 11, 28, 1, 0), [22, 23, 0, 1], [21, 0]),
]
EXPECTED_IDS = ["19-22", "19:30-21", "18-21", "19:30-22:30", "22-01-midnight"]


@pytest.mark.parametrize(("start", "end", "hours", "points"), EXPECTED, ids=EXPECTED_IDS)
def test_expected_hours_window_returns_whole_utc_hours_from_start_hour_to_end_hour(
    start, end, hours, points
):
    result = expected_hours(_window(start, end))
    assert [t.hour for t in result] == hours
    assert all(t.tzinfo is not None and t.minute == 0 for t in result)


@pytest.mark.parametrize(("start", "end", "hours", "points"), EXPECTED, ids=EXPECTED_IDS)
def test_expected_points_window_returns_three_hour_points_strictly_inside_margin(
    start, end, hours, points
):
    result = expected_points(_window(start, end))
    assert [t.hour for t in result] == points


def test_expected_hours_window_across_midnight_returns_instants_in_time_order():
    result = expected_hours(_window((2026, 11, 27, 22, 0), (2026, 11, 28, 1, 0)))
    assert result == sorted(result)
    assert result[-1] == utc(2026, 11, 28, 1)


# --- 6.3.4: the 37 boundary cases --------------------------------------------------------------


def _om_points(
    cloud: list[int | None] | None = None,
    precipitation: list[Any] | None = None,
    wind: list[Any] | None = None,
    hours: tuple[int, ...] = (19, 20, 21, 22),
) -> list:
    cloud = cloud or [10, 10, 10, 10]
    precipitation = precipitation or ["0.0"] * 4
    wind = wind or ["3.0"] * 4
    return [
        om_point(utc(*DAY, hour), cloud[i], precipitation=precipitation[i], wind=wind[i])
        for i, hour in enumerate(hours)
    ]


def _st_points(
    cloud: list[int | None] | None = None,
    seeing: list[int | None] | None = None,
    transparency: list[int | None] | None = None,
    wind: list[int | None] | None = None,
    prec: list[str] | None = None,
    hours: tuple[int, ...] = (18, 21),
) -> list:
    cloud = cloud or [2, 2]
    seeing = seeing or [3, 3]
    transparency = transparency or [3, 3]
    wind = wind or [2, 2]
    prec = prec or ["none", "none"]
    return [
        st_point(
            utc(*DAY, hour),
            cloud[i],
            seeing=seeing[i],
            transparency=transparency[i],
            wind_code=wind[i],
            precipitation_type=prec[i],
        )
        for i, hour in enumerate(hours)
    ]


def _case(om: dict | None = None, st: dict | None = None, **flags: Any) -> dict[str, Any]:
    return {"om": om, "st": st, **flags}


# A reason as (code, cloud, wind, source, other_cloud, other_source).
NO_OTHER = (None, None)
# The default points: Open-Meteo 10 %, 7Timer code 2 = 13 % (both "clear").
OTHER_7T = (13, ST)
OTHER_OM = (10, OM)


def clear(cloud: int) -> tuple:
    return ("clear", cloud, None, None, *NO_OTHER)


def partly(cloud: int, source: str, other: tuple = NO_OTHER) -> tuple:
    return ("partly_cloudy", cloud, None, source, *other)


def cloudy(cloud: int, source: str, other: tuple = NO_OTHER) -> tuple:
    return ("cloudy", cloud, None, source, *other)


def windy(wind: int) -> tuple:
    return ("wind", None, wind, None, *NO_OTHER)


def strong(wind: int) -> tuple:
    return ("wind_strong", None, wind, None, *NO_OTHER)


def single(source: str) -> tuple:
    return ("single_source", None, None, source, *NO_OTHER)


PRECIPITATION = ("precipitation", None, None, None, *NO_OTHER)
TRANSPARENCY_POOR = ("transparency_poor", None, None, None, *NO_OTHER)
NOT_YET = ("not_yet", None, None, None, *NO_OTHER)

# (id, case, verdict code, reasons as (code, cloud, wind, source))
ROWS: list[tuple[str, dict[str, Any], str, list[tuple]]] = [
    ("01-base", _case(), "go", [clear(13)]),
    (
        "02-cloud-30-and-25",
        _case(om={"cloud": [30, 30, 30, 30]}, st={"cloud": [3, 3]}),
        "go",
        [clear(30)],
    ),
    ("03-om-30.25-rounds-down", _case(om={"cloud": [30, 30, 30, 31]}), "go", [clear(30)]),
    (
        "04-om-30.5-rounds-up",
        _case(om={"cloud": [30, 30, 31, 31]}),
        "maybe",
        [partly(31, OM, OTHER_7T)],
    ),
    (
        "05-om-69.25",
        _case(om={"cloud": [69, 69, 69, 70]}),
        "maybe",
        [partly(69, OM, OTHER_7T)],
    ),
    (
        "06-om-69.5-is-70",
        _case(om={"cloud": [69, 69, 70, 70]}),
        "no_go",
        [cloudy(70, OM, OTHER_7T)],
    ),
    (
        "07-7t-codes-6-7-is-69",
        _case(st={"cloud": [6, 7]}),
        "maybe",
        [partly(69, ST, OTHER_OM)],
    ),
    ("08-7t-code-7-is-75", _case(st={"cloud": [7, 7]}), "no_go", [cloudy(75, ST, OTHER_OM)]),
    ("09-7t-code-4-is-38", _case(st={"cloud": [4, 4]}), "maybe", [partly(38, ST, OTHER_OM)]),
    (
        "10-om-40-over-7t-38",
        _case(om={"cloud": [40, 40, 40, 40]}, st={"cloud": [4, 4]}),
        "maybe",
        [partly(40, OM)],
    ),
    (
        "11-om-38-equals-7t-38-takes-open-meteo",
        _case(om={"cloud": [38, 38, 38, 38]}, st={"cloud": [4, 4]}),
        "maybe",
        [partly(38, OM)],
    ),
    (
        "12-om-precipitation-0.1",
        _case(om={"precipitation": ["0.0", "0.0", "0.1", "0.0"]}),
        "no_go",
        [PRECIPITATION],
    ),
    (
        "13-om-precipitation-zero",
        _case(om={"precipitation": ["0.0"] * 4}),
        "go",
        [clear(13)],
    ),
    ("14-7t-rain", _case(st={"prec": ["none", "rain"]}), "no_go", [PRECIPITATION]),
    ("15-7t-ice-pellets", _case(st={"prec": ["icep", "none"]}), "no_go", [PRECIPITATION]),
    (
        "16-om-wind-7.9",
        _case(om={"wind": ["3.0", "3.0", "7.9", "3.0"]}),
        "go",
        [clear(13)],
    ),
    (
        "17-om-wind-8.0",
        _case(om={"wind": ["3.0", "3.0", "8.0", "3.0"]}),
        "maybe",
        [windy(8)],
    ),
    (
        "18-om-wind-10.7",
        _case(om={"wind": ["3.0", "10.7", "3.0", "3.0"]}),
        "maybe",
        [windy(11)],
    ),
    (
        "19-om-wind-10.8",
        _case(om={"wind": ["3.0", "10.8", "3.0", "3.0"]}),
        "no_go",
        [strong(11)],
    ),
    ("20-7t-wind-codes-2-4", _case(st={"wind": [2, 4]}), "maybe", [windy(8)]),
    ("21-7t-wind-codes-5-2", _case(st={"wind": [5, 2]}), "no_go", [strong(11)]),
    ("22-om-wind-unknown", _case(om={"wind": [None] * 4}), "go", [clear(13)]),
    ("23-7t-seeing-5-5", _case(st={"seeing": [5, 5]}), "go", [clear(13)]),
    ("24-7t-seeing-5-6-does-not-matter", _case(st={"seeing": [5, 6]}), "go", [clear(13)]),
    (
        "25-7t-transparency-6-5",
        _case(st={"transparency": [6, 5]}),
        "maybe",
        [TRANSPARENCY_POOR],
    ),
    ("26-no-7timer", _case(no_st=True), "maybe", [single(OM)]),
    ("27-no-open-meteo", _case(no_om=True), "maybe", [single(ST)]),
    ("28-om-hour-21-missing", _case(om_hours=(19, 20, 22)), "maybe", [single(ST)]),
    (
        "29-om-cloud-22-unknown",
        _case(om={"cloud": [10, 10, 10, None]}),
        "maybe",
        [single(ST)],
    ),
    ("30-7t-seeing-21-unknown-still-covers", _case(st={"seeing": [3, None]}), "go", [clear(13)]),
    ("31-7t-point-18-missing", _case(st_hours=(21,)), "maybe", [single(OM)]),
    ("32-no-sources", _case(no_om=True, no_st=True), "no_data", [NOT_YET]),
    (
        "33-no-7timer-om-cloud-80",
        _case(om={"cloud": [80] * 4}, no_st=True),
        "no_go",
        [cloudy(80, OM)],
    ),
    (
        "34-everything-bad-orders-reasons",
        _case(
            om={"precipitation": ["0.5", "0.0", "0.0", "0.0"], "cloud": [75] * 4},
            st={"wind": [5, 5]},
        ),
        "no_go",
        [PRECIPITATION, cloudy(75, OM, OTHER_7T), strong(11)],
    ),
    (
        "35-maybe-reasons-in-order",
        _case(
            om={"cloud": [40] * 4, "wind": ["9.0"] * 4},
            st={"seeing": [6, 6], "transparency": [7, 7]},
        ),
        "maybe",
        [partly(40, OM, OTHER_7T), windy(9), TRANSPARENCY_POOR],
    ),
    (
        "36-no-7timer-maybe-reasons-with-single-source-last",
        _case(om={"cloud": [40] * 4, "wind": ["9.0"] * 4}, no_st=True),
        "maybe",
        [partly(40, OM), windy(9), single(OM)],
    ),
    ("37-points-outside-window-ignored", _case(outside=True), "go", [clear(13)]),
]


def _build(case: dict[str, Any]) -> tuple[list, list]:
    om = [] if case.get("no_om") else _om_points(**(case["om"] or {}))
    if "om_hours" in case:
        om = [p for p in om if p.time.hour in case["om_hours"]]
    st = [] if case.get("no_st") else _st_points(**(case["st"] or {}))
    if "st_hours" in case:
        st = [p for p in st if p.time.hour in case["st_hours"]]
    if case.get("outside"):
        om += [
            om_point(utc(*DAY, 18), 100, precipitation="5.0"),
            om_point(utc(*DAY, 23), 100, precipitation="5.0"),
        ]
        st += [
            st_point(utc(*DAY, 15), 9, precipitation_type="rain"),
            st_point(utc(2026, 11, 28, 0), 9, precipitation_type="rain"),
        ]
    return om, st


@pytest.mark.parametrize(
    ("case", "code", "reasons"),
    [pytest.param(c, code, reasons, id=row_id) for row_id, c, code, reasons in ROWS],
)
def test_evaluate_boundary_row_returns_verdict_and_ordered_reasons(case, code, reasons):
    om, st = _build(case)
    verdict = evaluate(WINDOW, om, st)
    assert verdict.code == code
    assert [
        (r.code, r.cloud, r.wind, r.source, r.other_cloud, r.other_source) for r in verdict.reasons
    ] == reasons


def test_evaluate_table_has_all_37_rows_of_the_specification():
    assert len(ROWS) == 37
    assert [row[0][:2] for row in ROWS] == [f"{n:02d}" for n in range(1, 38)]


# --- extra properties of the rules -------------------------------------------------------------


def test_evaluate_points_given_in_any_order_gives_the_same_verdict():
    om, st = _build(_case(om={"cloud": [69, 69, 70, 70]}))
    shuffled = evaluate(WINDOW, list(reversed(om)), list(reversed(st)))
    assert shuffled.code == "no_go"
    assert [r.code for r in shuffled.reasons] == ["cloudy"]


def test_evaluate_same_input_twice_returns_equal_verdicts():
    om, st = _build(_case(om={"cloud": [40] * 4}))
    assert evaluate(WINDOW, om, st) == evaluate(WINDOW, om, st)


def test_evaluate_wind_parameter_is_rounded_but_compared_unrounded():
    # 10.7 m/s must not become "strong" because the text shows 11
    om, st = _build(_case(om={"wind": ["3.0", "10.7", "3.0", "3.0"]}))
    verdict = evaluate(WINDOW, om, st)
    assert verdict.code == "maybe"
    assert verdict.reasons[0].wind == 11
    assert isinstance(verdict.reasons[0].wind, int)


def test_evaluate_wind_decimal_values_are_accepted():
    om = [om_point(utc(*DAY, h), 10, wind=Decimal("8.0")) for h in (19, 20, 21, 22)]
    verdict = evaluate(WINDOW, om, _st_points())
    assert (verdict.code, [r.code for r in verdict.reasons]) == ("maybe", ["wind"])


# --- critique fix F3 (AC-11): the other source of a disagreeing cloud band ------------------------


def _bands_case(first: int, second: int, *, max_is: str) -> tuple[list, list]:
    """Window cloud `first` from the source `max_is` (M) and `second` from the other one (O)."""
    om_cloud, st_cloud = (first, second) if max_is == OM else (second, first)
    st = [st_point(utc(*DAY, hour), 2, seeing=3, transparency=3, wind_code=2) for hour in (18, 21)]
    for point in st:
        point.cloud_cover = st_cloud
    return _om_points(cloud=[om_cloud] * 4), st


# (M cloud, O cloud, verdict, reason code, other_cloud): spec table of AC-11
BANDS = [
    (51, 5, "maybe", "partly_cloudy", 5),
    (31, 30, "maybe", "partly_cloudy", 30),
    (69, 31, "maybe", "partly_cloudy", None),
    (70, 69, "no_go", "cloudy", 69),
    (70, 31, "no_go", "cloudy", 31),
    (88, 0, "no_go", "cloudy", 0),
]
BAND_IDS = [
    "51-over-5",
    "31-over-30",
    "69-over-31-same-band",
    "70-over-69",
    "70-over-31",
    "88-over-0",
]


@pytest.mark.parametrize("max_is", [OM, ST], ids=["open-meteo-is-max", "7timer-is-max"])
@pytest.mark.parametrize(("high", "low", "code", "reason", "other"), BANDS, ids=BAND_IDS)
def test_evaluate_cloud_reason_names_the_other_source_when_the_bands_differ(
    high, low, code, reason, other, max_is
):
    om, st = _bands_case(high, low, max_is=max_is)
    verdict = evaluate(WINDOW, om, st)
    assert verdict.code == code
    cloud_reason = verdict.reasons[0]
    assert (cloud_reason.code, cloud_reason.cloud, cloud_reason.source) == (reason, high, max_is)
    assert cloud_reason.other_cloud == other
    assert cloud_reason.other_source == (None if other is None else (ST if max_is == OM else OM))


def test_evaluate_equal_clouds_in_both_sources_have_no_other_source_and_take_open_meteo():
    om, st = _bands_case(31, 31, max_is=OM)
    reason = evaluate(WINDOW, om, st).reasons[0]
    assert (reason.code, reason.cloud, reason.source) == ("partly_cloudy", 31, OM)
    assert (reason.other_cloud, reason.other_source) == (None, None)


@pytest.mark.parametrize("max_is", [OM, ST], ids=["open-meteo-is-max", "7timer-is-max"])
def test_evaluate_clear_sky_in_both_sources_has_no_cloud_reason_and_no_other_source(max_is):
    om, st = _bands_case(30, 0, max_is=max_is)
    verdict = evaluate(WINDOW, om, st)
    assert verdict.code == "go"
    assert not {"partly_cloudy", "cloudy"} & {r.code for r in verdict.reasons}
    assert [(r.other_cloud, r.other_source) for r in verdict.reasons] == [(None, None)]


@pytest.mark.parametrize("cloud", [51, 88], ids=["partly", "cloudy"])
def test_evaluate_one_covering_source_never_has_an_other_source(cloud):
    om = _om_points(cloud=[cloud] * 4)
    verdict = evaluate(WINDOW, om, [])  # 7Timer gives nothing
    assert verdict.reasons[0].code in {"partly_cloudy", "cloudy"}
    assert {(r.other_cloud, r.other_source) for r in verdict.reasons} == {(None, None)}


@pytest.mark.parametrize(
    ("values", "bands"),
    [
        ((0, 30, 31, 69, 70, 100), ("clear", "clear", "partly", "partly", "cloudy", "cloudy")),
    ],
)
def test_cloud_band_edges_are_30_31_69_70(values, bands):
    assert tuple(cloud_band(v) for v in values) == bands
