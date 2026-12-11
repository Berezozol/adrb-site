"""When a night has no forecast: "not yet" or "unavailable" (critique fixes, stage E1, spec 6.2.1).

`forecast_pending(day, today)` compares the night with the sources' reach: the forecast of a night
`D` appears `FORECAST_LEAD_DAYS` (= 2) days earlier, so from `D - 2` on a missing forecast is a
problem ("unavailable"), before that it is simply too early ("not_yet"). Dates are Belgrade dates.
"""

from datetime import date

import pytest
from django.utils import translation

from apps.sky.services import FORECAST_LEAD_DAYS, forecast_available_from, forecast_pending
from apps.society.services import weekday_accusative

pytestmark = pytest.mark.unit

TODAY = date(2026, 12, 10)  # a Thursday


def test_lead_time_of_the_sources_is_two_days():
    assert FORECAST_LEAD_DAYS == 2


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 12, 10), "unavailable"),
        (date(2026, 12, 11), "unavailable"),
        (date(2026, 12, 12), "unavailable"),
        (date(2026, 12, 13), "not_yet"),
        (date(2026, 12, 14), "not_yet"),
    ],
    ids=["today", "tomorrow", "in-2-days-edge", "in-3-days-edge", "in-4-days"],
)
def test_forecast_pending_night_relative_to_today_returns_the_state(day, expected):
    assert forecast_pending(day, TODAY) == expected


def test_forecast_pending_across_the_new_year_follows_the_calendar_not_the_month():
    today = date(2026, 12, 30)
    assert forecast_pending(date(2027, 1, 1), today) == "unavailable"
    assert forecast_pending(date(2027, 1, 2), today) == "not_yet"


@pytest.mark.parametrize(
    ("night", "first"),
    [
        (date(2026, 12, 13), date(2026, 12, 11)),
        (date(2026, 12, 11), date(2026, 12, 9)),
        (date(2027, 1, 1), date(2026, 12, 30)),
        (date(2028, 3, 1), date(2028, 2, 28)),
    ],
    ids=["sunday", "friday", "new-year", "leap-year"],
)
def test_forecast_available_from_is_two_days_before_the_night(night, first):
    assert forecast_available_from(night) == first


def test_forecast_pending_is_not_yet_exactly_when_today_is_before_the_first_day():
    night = date(2026, 12, 13)
    first = forecast_available_from(night)
    assert forecast_pending(night, first) == "unavailable"
    assert forecast_pending(night, date(2026, 12, 10)) == "not_yet"  # the day before it


@pytest.mark.parametrize(
    ("day", "sr", "en"),
    [
        (date(2026, 12, 7), "понедељак", "Monday"),
        (date(2026, 12, 8), "уторак", "Tuesday"),
        (date(2026, 12, 9), "среду", "Wednesday"),
        (date(2026, 12, 10), "четвртак", "Thursday"),
        (date(2026, 12, 11), "петак", "Friday"),
        (date(2026, 12, 12), "суботу", "Saturday"),
        (date(2026, 12, 13), "недељу", "Sunday"),
    ],
    ids=["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
)
def test_weekday_accusative_returns_the_day_for_the_sentence_in_both_languages(day, sr, en):
    with translation.override("sr"):
        assert weekday_accusative(day) == sr
    with translation.override("en"):
        assert weekday_accusative(day) == en
