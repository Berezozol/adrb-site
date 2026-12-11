"""`window_summary` of the forecast archive (spec stage-6, 6.10.2; AC-48).

The inputs are the boundary rows of table 6.3.4 of stage 4 (`tests/unit/test_forecast_verdict.py`
builds them); `evaluate` must keep giving the old results on the same inputs.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from apps.sky.verdict import WindowSummary, evaluate, window_summary
from tests.sky_factories import om_point, st_point, utc
from tests.unit.test_forecast_verdict import DAY, ROWS, WINDOW, _build

pytestmark = pytest.mark.unit


def _row(number: int) -> dict:
    return next(
        case for row_id, case, _code, _reasons in ROWS if row_id.startswith(f"{number:02d}-")
    )


def summary_of(number: int) -> WindowSummary:
    om, st = _build(_row(number))
    return window_summary(WINDOW, om, st)


def test_window_summary_row_1_returns_means_maximum_wind_and_no_precipitation():
    summary = summary_of(1)
    assert summary.cloud_open_meteo == 10
    assert summary.cloud_seventimer == 13
    assert summary.seeing == 3
    assert summary.transparency == 3
    assert summary.wind_max == Decimal("3.0")
    assert summary.precipitation is False


def test_window_summary_row_12_open_meteo_precipitation_is_true():
    assert summary_of(12).precipitation is True


def test_window_summary_row_26_without_7timer_has_none_for_its_fields():
    summary = summary_of(26)
    assert summary.cloud_open_meteo == 10
    assert summary.cloud_seventimer is None
    assert summary.seeing is None
    assert summary.transparency is None


def test_window_summary_row_29_open_meteo_not_covering_the_window_has_no_cloud():
    summary = summary_of(29)
    assert summary.cloud_open_meteo is None
    assert summary.cloud_seventimer == 13


def test_window_summary_row_30_unknown_seeing_in_one_point_uses_the_known_one():
    assert summary_of(30).seeing == 3


def test_window_summary_row_24_seeing_mean_five_and_a_half_rounds_half_up_to_six():
    assert summary_of(24).seeing == 6


def test_window_summary_row_37_points_outside_the_window_are_ignored():
    outside, base = summary_of(37), summary_of(1)
    assert outside == base


@pytest.mark.parametrize(
    ("number", "field", "expected"),
    [
        (3, "cloud_open_meteo", 30),  # 30.25 rounds down
        (4, "cloud_open_meteo", 31),  # 30.5 rounds up
        (7, "cloud_seventimer", 69),  # codes 6 and 7: (63 + 75) / 2
        (8, "cloud_seventimer", 75),
        (13, "precipitation", False),
        (14, "precipitation", True),  # 7Timer rain
        (15, "precipitation", True),  # 7Timer ice pellets
        (17, "wind_max", Decimal("8.0")),
        (18, "wind_max", Decimal("10.7")),
        (19, "wind_max", Decimal("10.8")),
        (21, "wind_max", Decimal("10.8")),  # 7Timer wind code 5 -> lower bound 10.8
        (22, "wind_max", Decimal("0.3")),  # Open-Meteo wind unknown, 7Timer code 2 -> 0.3
        (25, "transparency", 6),  # (6 + 5) / 2 = 5.5 -> 6
        (23, "seeing", 5),
    ],
    ids=lambda v: str(v),
)
def test_window_summary_boundary_row_returns_the_published_value(number, field, expected):
    assert getattr(summary_of(number), field) == expected


def test_window_summary_no_sources_returns_all_none_and_no_precipitation():
    summary = window_summary(WINDOW, [], [])
    assert summary == WindowSummary(
        cloud_open_meteo=None,
        cloud_seventimer=None,
        seeing=None,
        transparency=None,
        wind_max=None,
        precipitation=False,
    )


def test_window_summary_wind_is_the_maximum_over_both_covering_sources():
    om = [om_point(utc(*DAY, h), 10, wind="4.0") for h in (19, 20, 21, 22)]
    st = [st_point(utc(*DAY, 18), wind_code=4), st_point(utc(*DAY, 21), wind_code=2)]  # 8.0 and 0.3
    assert window_summary(WINDOW, om, st).wind_max == Decimal("8.0")


@pytest.mark.parametrize("row_id", [row[0] for row in ROWS], ids=[row[0] for row in ROWS])
def test_evaluate_after_window_summary_on_the_same_inputs_keeps_the_old_result(row_id):
    _id, case, code, reasons = next(row for row in ROWS if row[0] == row_id)
    om, st = _build(case)
    window_summary(WINDOW, om, st)
    verdict = evaluate(WINDOW, om, st)
    assert verdict.code == code
    assert [
        (r.code, r.cloud, r.wind, r.source, r.other_cloud, r.other_source) for r in verdict.reasons
    ] == reasons
