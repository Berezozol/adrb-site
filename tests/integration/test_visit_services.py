"""Stage D3: `next_opening` and `visit_facts` (AC-6, AC-8) on a real database.

Time is passed explicitly (`now`), so nothing is frozen. Reference days:
- Friday 2026-11-27 and Friday 2026-12-04 (winter time);
- Friday 2026-07-17 (summer time);
- Sunday 2027-03-28, the day daylight saving time starts in Belgrade.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time

import pytest
from django.utils import translation

from apps.society.services import next_opening, visit_facts
from tests.events_factories import bg
from tests.society_factories import make_hours, make_price

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

FRIDAY = date(2026, 11, 27)
NEXT_FRIDAY = date(2026, 12, 4)


@pytest.fixture(autouse=True)
def _english():
    with translation.override("en"):
        yield


# --- next_opening: today ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "opens_at"),
    [
        pytest.param(bg(2026, 11, 27, 9), "20:00", id="morning-before-opening"),
        pytest.param(bg(2026, 11, 27, 19, 59), "20:00", id="one-minute-before-opening"),
        pytest.param(bg(2026, 11, 27, 20, 30), "20:00", id="during-the-session"),
        pytest.param(bg(2026, 11, 27, 21, 59), "20:00", id="one-minute-before-closing"),
    ],
)
def test_next_opening_open_friday_before_closing_is_today(now, opens_at):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    result = next_opening(now)
    assert result is not None
    assert result.is_today is True
    assert result.date == FRIDAY
    assert result.time_label == opens_at
    assert result.weekday_label.lower() == "friday"


def test_next_opening_friday_after_closing_points_to_the_next_week():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    result = next_opening(bg(2026, 11, 27, 22, 0))
    assert result is not None
    assert result.is_today is False
    assert result.date == NEXT_FRIDAY
    assert result.time_label == "20:00"


def test_next_opening_friday_after_closing_with_saturday_hours_points_to_saturday():
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    result = next_opening(bg(2026, 11, 27, 23, 15))
    assert result is not None
    assert result.is_today is False
    assert result.date == date(2026, 11, 28)
    assert result.weekday_label.lower() == "saturday"


@pytest.mark.parametrize(
    "now",
    [
        pytest.param(bg(2026, 11, 27, 20, 0), id="at-opening"),
        pytest.param(bg(2026, 11, 27, 22, 30), id="two-and-a-half-hours-after-opening"),
        pytest.param(bg(2026, 11, 27, 22, 59), id="one-minute-before-opening-plus-three-hours"),
    ],
)
def test_next_opening_without_closing_time_stays_today_for_three_hours_after_opening(now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="winter")
    result = next_opening(now)
    assert result is not None
    assert result.is_today is True
    assert result.date == FRIDAY


@pytest.mark.parametrize(
    "now",
    [
        pytest.param(bg(2026, 11, 27, 23, 0), id="exactly-opening-plus-three-hours"),
        pytest.param(bg(2026, 11, 27, 23, 59), id="before-midnight"),
        pytest.param(bg(2026, 11, 28, 0, 1), id="after-midnight"),
    ],
)
def test_next_opening_without_closing_time_is_over_three_hours_after_opening(now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="winter")
    result = next_opening(now)
    assert result is not None
    assert result.is_today is False
    assert result.date == NEXT_FRIDAY


def test_next_opening_without_closing_time_after_the_window_points_to_saturday_hours():
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=None, season="winter")
    result = next_opening(bg(2026, 11, 27, 23, 0))
    assert result is not None
    assert result.is_today is False
    assert result.date == date(2026, 11, 28)


@pytest.mark.parametrize(
    ("lang", "day", "expected"),
    [
        ("sr", date(2026, 11, 28), "суботу"),
        ("sr", date(2026, 11, 29), "недељу"),
        ("sr", date(2026, 12, 2), "среду"),
        ("sr", date(2026, 11, 27), "петак"),
        ("en", date(2026, 11, 28), "Saturday"),
    ],
    ids=["sr-saturday", "sr-sunday", "sr-wednesday", "sr-friday", "en-saturday"],
)
def test_next_opening_weekday_for_label_is_in_the_accusative(lang, day, expected):
    make_hours(weekdays=[day.isoweekday()], opens_at=time(20, 0), closes_at=None, season="all")
    with translation.override(lang):
        result = next_opening(bg(day.year, day.month, day.day, 9))
    assert result is not None
    assert result.date == day
    assert result.weekday_for_label == expected


def test_next_opening_compares_the_closing_time_in_belgrade_not_in_utc():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    # 20:30 UTC is 21:30 in Belgrade (winter): still open.
    still_open = next_opening(datetime(2026, 11, 27, 20, 30, tzinfo=UTC))
    # 21:30 UTC is 22:30 in Belgrade: closed.
    closed = next_opening(datetime(2026, 11, 27, 21, 30, tzinfo=UTC))
    assert still_open is not None
    assert still_open.is_today is True
    assert closed is not None
    assert closed.is_today is False
    assert closed.date == NEXT_FRIDAY


# --- next_opening: other days -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "expected", "weekday"),
    [
        pytest.param(bg(2026, 11, 23, 12), FRIDAY, "friday", id="monday"),
        pytest.param(bg(2026, 11, 26, 12), FRIDAY, "friday", id="thursday"),
        pytest.param(bg(2026, 11, 28, 12), NEXT_FRIDAY, "friday", id="saturday"),
    ],
)
def test_next_opening_on_a_weekday_without_session_returns_the_nearest_friday(
    now, expected, weekday
):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), season="all")
    result = next_opening(now)
    assert result is not None
    assert result.is_today is False
    assert result.date == expected
    assert result.weekday_label.lower() == weekday
    assert result.time_label == "20:00"


def test_next_opening_labels_in_english_and_serbian():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="all")
    now = bg(2026, 11, 26, 12)
    en = next_opening(now)
    with translation.override("sr"):
        sr = next_opening(now)
    assert en is not None
    assert sr is not None
    assert en.weekday_label.lower() == "friday"
    assert "27" in en.date_label
    assert "November" in en.date_label
    assert sr.weekday_label.lower() == "петак"
    assert "27" in sr.date_label
    assert "новембар" in sr.date_label


def test_next_opening_ignores_the_planetarium():
    make_hours(venue="planetarium", weekdays=[4], opens_at=time(11, 0), closes_at=time(12, 0))
    make_hours(venue="observatory", weekdays=[5], opens_at=time(20, 0), closes_at=None)
    result = next_opening(bg(2026, 11, 23, 12))  # Monday: the planetarium opens first (Thursday)
    assert result is not None
    assert result.date == FRIDAY
    assert result.time_label == "20:00"


def test_next_opening_only_planetarium_hours_returns_none():
    make_hours(venue="planetarium", weekdays=[1, 2, 3, 4, 5], opens_at=time(11, 0))
    assert next_opening(bg(2026, 11, 23, 12)) is None


def test_next_opening_without_any_hours_returns_none():
    assert next_opening(bg(2026, 11, 26, 12)) is None


def test_next_opening_two_rows_on_one_day_returns_the_earliest_opening():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), order=0)
    make_hours(weekdays=[5], opens_at=time(18, 0), closes_at=time(19, 0), order=1)
    result = next_opening(bg(2026, 11, 26, 12))
    assert result is not None
    assert result.date == FRIDAY
    assert result.time_label == "18:00"


# --- next_opening: seasons --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "day", "time_label"),
    [
        pytest.param(bg(2026, 11, 26, 12), FRIDAY, "20:00", id="winter-friday"),
        pytest.param(bg(2026, 7, 16, 12), date(2026, 7, 17), "21:00", id="summer-friday"),
    ],
)
def test_next_opening_season_of_the_day_selects_the_hours(now, day, time_label):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="winter")
    make_hours(weekdays=[5], opens_at=time(21, 0), closes_at=None, season="summer")
    result = next_opening(now)
    assert result is not None
    assert result.date == day
    assert result.time_label == time_label


def test_next_opening_uses_the_season_of_the_opening_day_not_of_today():
    # Saturday 2027-03-27 evening is winter; Sunday 2027-03-28 is the first summer day.
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    make_hours(weekdays=[7], opens_at=time(21, 0), closes_at=None, season="summer")
    result = next_opening(bg(2027, 3, 27, 23, 0))
    assert result is not None
    assert result.date == date(2027, 3, 28)
    assert result.time_label == "21:00"


def test_next_opening_summer_only_hours_in_winter_beyond_two_weeks_return_none():
    make_hours(weekdays=[7], opens_at=time(21, 0), closes_at=None, season="summer")
    # Saturday 2027-03-13: the first summer Sunday (2027-03-28) is 15 days away.
    assert next_opening(bg(2027, 3, 13, 12)) is None


def test_next_opening_exactly_fourteen_days_ahead_is_still_found():
    make_hours(weekdays=[7], opens_at=time(21, 0), closes_at=None, season="summer")
    # Sunday 2027-03-14 (winter): the opening is on 2027-03-28, 14 days later.
    result = next_opening(bg(2027, 3, 14, 12))
    assert result is not None
    assert result.is_today is False
    assert result.date == date(2027, 3, 28)
    assert result.time_label == "21:00"


# --- visit_facts ------------------------------------------------------------------------------


def _facts_by_venue(day: date = FRIDAY):
    return {fact.venue: fact for fact in visit_facts(day)}


def test_visit_facts_observatory_and_planetarium_give_two_rows_in_venue_order():
    # The planetarium is created first: the order comes from `Venue.choices`, not from the pk.
    make_hours(venue="planetarium", weekdays=[1, 2, 3, 4, 5], opens_at=time(11, 0), closes_at=None)
    make_hours(venue="observatory", weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0))
    facts = visit_facts(FRIDAY)
    assert isinstance(facts, tuple)
    assert [f.venue for f in facts] == ["observatory", "planetarium"]
    assert [f.venue_label for f in facts] == ["Observatory", "Planetarium"]
    assert facts[0].days_label == "Friday and Saturday"
    assert facts[0].time_label == "20:00–22:00"
    assert facts[1].days_label == "Monday–Friday"
    assert facts[1].time_label == "from 11:00"


def test_visit_facts_without_planetarium_hours_have_only_the_observatory_row():
    make_hours(venue="observatory", weekdays=[5], opens_at=time(20, 0))
    facts = visit_facts(FRIDAY)
    assert [f.venue for f in facts] == ["observatory"]


def test_visit_facts_without_any_hours_are_empty():
    make_price(category="observatory", price_rsd=100)
    assert visit_facts(FRIDAY) == ()


def test_visit_facts_use_the_hours_of_the_season_of_the_day():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="winter")
    make_hours(weekdays=[5], opens_at=time(21, 0), closes_at=None, season="summer")
    assert _facts_by_venue(FRIDAY)["observatory"].time_label == "from 20:00"
    assert _facts_by_venue(date(2026, 7, 17))["observatory"].time_label == "from 21:00"


def test_visit_facts_venue_with_hours_only_in_the_other_season_has_no_row():
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0), season="summer")
    assert visit_facts(FRIDAY) == ()


def test_visit_facts_labels_are_in_the_active_language():
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0))
    make_price(category="observatory", price_rsd=100)
    with translation.override("sr"):
        fact = visit_facts(FRIDAY)[0]
    assert fact.venue_label == "Опсерваторија"
    assert fact.days_label == "Петак и субота"
    assert fact.time_label == "20:00–22:00"
    assert fact.price_label == "100 дин."


# --- visit_facts: price -----------------------------------------------------------------------


def test_visit_facts_price_is_the_first_by_order_of_the_venue_category():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(category="observatory", name_en="Children", price_rsd=50, order=2)
    make_price(category="observatory", name_en="Adults", price_rsd=200, order=1)
    assert _facts_by_venue()["observatory"].price_label == "200 RSD"


def test_visit_facts_price_ties_on_order_are_broken_by_creation():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(category="observatory", price_rsd=120, order=1)
    make_price(category="observatory", price_rsd=80, order=1)
    assert _facts_by_venue()["observatory"].price_label == "120 RSD"


def test_visit_facts_free_price_is_skipped_for_the_next_paid_one():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(category="observatory", name_en="Children", price_rsd=0, order=0)
    make_price(category="observatory", name_en="Adults", price_rsd=150, order=1)
    assert _facts_by_venue()["observatory"].price_label == "150 RSD"


def test_visit_facts_only_free_prices_give_an_empty_label():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(category="observatory", price_rsd=0)
    assert _facts_by_venue()["observatory"].price_label == ""


def test_visit_facts_without_prices_give_an_empty_label():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    assert _facts_by_venue()["observatory"].price_label == ""


def test_visit_facts_prices_of_other_categories_do_not_leak_into_the_venue():
    make_hours(venue="observatory", weekdays=[5], opens_at=time(20, 0))
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0))
    make_price(category="planetarium", price_rsd=300)
    make_price(category="groups", price_rsd=999)
    make_price(category="membership", price_rsd=1400)
    facts = _facts_by_venue()
    assert facts["observatory"].price_label == ""
    assert facts["planetarium"].price_label == "300 RSD"


@pytest.mark.parametrize(
    ("valid_from", "valid_until", "day", "expected"),
    [
        pytest.param(None, None, FRIDAY, "100 RSD", id="unbounded"),
        pytest.param(FRIDAY, None, FRIDAY, "100 RSD", id="from-is-inclusive"),
        pytest.param(date(2026, 11, 28), None, FRIDAY, "", id="not-yet-valid"),
        pytest.param(None, FRIDAY, FRIDAY, "100 RSD", id="until-is-inclusive"),
        pytest.param(None, date(2026, 11, 26), FRIDAY, "", id="expired"),
        pytest.param(date(2026, 11, 1), date(2026, 12, 31), FRIDAY, "100 RSD", id="inside"),
    ],
)
def test_visit_facts_price_validity_window_is_checked_against_the_day(
    valid_from, valid_until, day, expected
):
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(
        category="observatory", price_rsd=100, valid_from=valid_from, valid_until=valid_until
    )
    assert _facts_by_venue(day)["observatory"].price_label == expected


def test_visit_facts_expired_price_gives_way_to_the_next_valid_one():
    make_hours(weekdays=[5], opens_at=time(20, 0))
    make_price(category="observatory", price_rsd=100, order=0, valid_until=date(2026, 11, 26))
    make_price(category="observatory", price_rsd=150, order=1, valid_from=date(2026, 11, 27))
    assert _facts_by_venue(FRIDAY)["observatory"].price_label == "150 RSD"
    assert _facts_by_venue(date(2026, 11, 26))["observatory"].price_label == "100 RSD"
