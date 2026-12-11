"""`VisitAnswer.forecast_stale` and `EventForecast.is_stale` (critique fixes, AC-70).

The flag is True when the shown verdict was computed while a forecast source is stale (7Timer after
9 hours, Open-Meteo after 3 hours: the rule of `ForecastOverview.has_stale`); without a verdict it
is False. Conditions: the observatory on Fridays and Saturdays from 20:00, the moment T1
(Thursday 2026-12-10 16:00 Belgrade); the nights of 10, 11 and 12 December are covered.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine

from apps.core.visit import build_visit_answer, event_forecast
from apps.sky.services import forecast_overview
from tests.events_factories import make_event
from tests.sky_factories import T1, make_cover, make_observatory_hours

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

THU, FRI, SAT = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)

AGES = pytest.mark.parametrize(
    ("seventimer_age", "open_meteo_age", "stale"),
    [
        (timedelta(hours=2), timedelta(minutes=30), False),
        (timedelta(hours=9), timedelta(minutes=30), False),
        (timedelta(hours=9, minutes=1), timedelta(minutes=30), True),
        (timedelta(hours=2), timedelta(hours=3), False),
        (timedelta(hours=2), timedelta(hours=3, minutes=1), True),
    ],
    ids=["fresh", "7timer-9h", "7timer-9h01", "open-meteo-3h", "open-meteo-3h01"],
)


@pytest.fixture(autouse=True)
def observatory():
    make_observatory_hours()


def observation():
    return make_event(
        title_sr="Посматрање неба",
        title_en="Sky observing",
        slug="nocno-posmatranje",
        kind="observation",
        starts_at=datetime(2026, 12, 11, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 11, 22, 0, tzinfo=UTC),
    )


@AGES
def test_visit_answer_flags_the_verdict_by_the_age_of_the_sources(
    seventimer_age, open_meteo_age, stale
):
    make_cover(
        [THU, FRI, SAT], now=T1, seventimer_age=seventimer_age, open_meteo_age=open_meteo_age
    )
    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1)
    assert answer is not None and answer.forecast is not None
    assert answer.forecast.state != "no_data"
    assert answer.forecast_stale is stale


@AGES
def test_visit_answer_flag_agrees_with_the_overview_rule(seventimer_age, open_meteo_age, stale):
    make_cover(
        [THU, FRI, SAT], now=T1, seventimer_age=seventimer_age, open_meteo_age=open_meteo_age
    )
    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1)
        overview = forecast_overview(T1)
    assert answer is not None
    assert answer.forecast_stale is overview.has_stale


@AGES
def test_event_forecast_flags_the_verdict_by_the_age_of_the_sources(
    seventimer_age, open_meteo_age, stale
):
    make_cover(
        [THU, FRI, SAT], now=T1, seventimer_age=seventimer_age, open_meteo_age=open_meteo_age
    )
    with time_machine.travel(T1, tick=False):
        result = event_forecast(observation(), T1)
    assert result is not None and result.day is not None
    assert result.is_stale is stale


def test_visit_answer_without_a_forecast_in_the_cache_is_not_stale():
    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1)
    assert answer is not None and answer.forecast is None
    assert answer.forecast_stale is False


def test_visit_answer_with_stale_sources_but_no_verdict_for_the_evening_is_not_stale():
    make_cover([THU], now=T1, seventimer_age=timedelta(hours=10))
    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1)
    assert answer is not None
    assert answer.forecast is None or answer.forecast.state == "no_data"
    assert answer.forecast_note != ""
    assert answer.forecast_stale is False


def test_visit_answer_without_the_forecast_read_is_not_stale():
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    with time_machine.travel(T1, tick=False):
        answer = build_visit_answer(T1, with_forecast=False)
    assert answer is not None
    assert answer.forecast_stale is False


def test_event_forecast_with_stale_sources_but_no_verdict_is_not_stale():
    make_cover([THU], now=T1, seventimer_age=timedelta(hours=10))
    with time_machine.travel(T1, tick=False):
        result = event_forecast(observation(), T1)
    assert result is not None and result.day is None
    assert result.note != ""
    assert result.is_stale is False


def test_event_forecast_defaults_to_not_stale():
    from apps.core.visit import EventForecast

    assert EventForecast(day=None, note="x").is_stale is False
