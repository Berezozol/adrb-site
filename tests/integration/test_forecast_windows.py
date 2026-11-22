"""Observing window and observing days (spec stage-4, 6.3.1; AC-11, AC-12).

Opening hours: R1 observatory Fri+Sat 20:00 winter, R2 the same from 21:00 summer (both without
a closing time), R3 planetarium Saturday 19:00; R4 and R5 are extra rows of table 6.3.1a.
"""

from __future__ import annotations

from datetime import date, time

import pytest

from apps.sky.services import Window, observing_days, observing_window
from tests.sky_factories import bg, r1, r2, r3, utc
from tests.society_factories import make_hours

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def _r4():
    return make_hours(weekdays=[5], opens_at=time(20, 30), closes_at=time(22, 0), season="all")


def _r5():
    return make_hours(weekdays=[5], opens_at=time(19, 0), closes_at=time(22, 30), season="winter")


def _window(start: tuple, end: tuple) -> Window:
    return Window(start=utc(*start), end=utc(*end))


# --- AC-11: observing_window -------------------------------------------------------------------

ALL = (r1, r2, r3)
WINDOWS = [
    (ALL, date(2026, 11, 27), ((2026, 11, 27, 19), (2026, 11, 27, 22))),
    (ALL, date(2026, 11, 28), ((2026, 11, 28, 19), (2026, 11, 28, 22))),
    (ALL, date(2026, 7, 17), ((2026, 7, 17, 19), (2026, 7, 17, 22))),
    (ALL, date(2027, 3, 26), ((2027, 3, 26, 19), (2027, 3, 26, 22))),
    (ALL, date(2027, 4, 2), ((2027, 4, 2, 19), (2027, 4, 2, 22))),
    (ALL, date(2026, 11, 26), None),
    ((r3,), date(2026, 11, 28), None),
    ((_r4,), date(2026, 11, 27), ((2026, 11, 27, 19, 30), (2026, 11, 27, 21))),
    ((r1, _r5), date(2026, 11, 27), ((2026, 11, 27, 18), (2026, 11, 27, 22))),
]
WINDOW_IDS = [
    "friday-winter",
    "saturday-winter",
    "friday-summer-21-cest",
    "friday-before-dst-change",
    "friday-after-dst-change",
    "thursday-none",
    "planetarium-only-none",
    "r4-20:30-22:00",
    "r1-and-r5-earliest-start-latest-end",
]


@pytest.mark.parametrize(("records", "day", "expected"), WINDOWS, ids=WINDOW_IDS)
def test_observing_window_day_and_hours_returns_table_window_in_utc(records, day, expected):
    for make in records:
        make()
    result = observing_window(day)
    if expected is None:
        assert result is None
    else:
        assert result == _window(*expected)
        assert result.start.utcoffset().total_seconds() == 0
        assert result.end.utcoffset().total_seconds() == 0


def test_observing_window_without_any_hours_returns_none():
    assert observing_window(date(2026, 11, 27)) is None


def test_observing_window_closing_time_given_uses_it_instead_of_default_length():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(21, 30), season="all")
    assert observing_window(date(2026, 11, 27)) == _window(
        (2026, 11, 27, 19), (2026, 11, 27, 20, 30)
    )


def test_observing_window_summer_record_does_not_apply_in_winter():
    r2()
    assert observing_window(date(2026, 11, 27)) is None
    assert observing_window(date(2026, 7, 17)) == _window((2026, 7, 17, 19), (2026, 7, 17, 22))


def test_observing_window_winter_record_does_not_apply_in_summer():
    r1()
    assert observing_window(date(2026, 7, 17)) is None


def test_observing_window_dst_change_day_uses_the_season_of_that_day():
    """2027-03-28 is the day Belgrade switches to summer time (the switch is at 02:00)."""
    make_hours(weekdays=[7], opens_at=time(20, 0), closes_at=None, season="summer")
    make_hours(weekdays=[7], opens_at=time(18, 0), closes_at=None, season="winter")
    # Sunday 2027-03-28 12:00 is already summer time: the summer record (20:00 CEST = 18:00Z)
    result = observing_window(date(2027, 3, 28))
    assert result == _window((2027, 3, 28, 18), (2027, 3, 28, 21))


def test_observing_window_open_all_year_record_applies_in_both_seasons():
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="all")
    assert observing_window(date(2026, 11, 27)) == _window((2026, 11, 27, 19), (2026, 11, 27, 22))
    assert observing_window(date(2026, 7, 17)) == _window((2026, 7, 17, 18), (2026, 7, 17, 21))


def test_observing_window_late_opening_may_end_in_the_next_utc_day():
    make_hours(weekdays=[5], opens_at=time(23, 0), closes_at=None, season="all")
    assert observing_window(date(2026, 11, 27)) == _window((2026, 11, 27, 22), (2026, 11, 28, 1))


# --- AC-12: observing_days ---------------------------------------------------------------------

DAYS = [
    (True, bg(2026, 11, 26, 12), [date(2026, 11, 27), date(2026, 11, 28)]),
    (True, bg(2026, 11, 27, 22, 59), [date(2026, 11, 27), date(2026, 11, 28)]),
    (True, bg(2026, 11, 27, 23, 0), [date(2026, 11, 28), date(2026, 12, 4)]),
    (True, bg(2026, 11, 28, 23, 0), [date(2026, 12, 4), date(2026, 12, 5)]),
    (True, bg(2026, 11, 29, 12), [date(2026, 12, 4), date(2026, 12, 5)]),
    (False, bg(2026, 11, 27, 23, 30), [date(2026, 11, 27), date(2026, 11, 28)]),
    (False, bg(2026, 11, 28, 0, 0), [date(2026, 11, 28), date(2026, 12, 4)]),
]
DAY_IDS = [
    "thursday-noon",
    "friday-22:59-window-still-open",
    "friday-23:00-window-over",
    "saturday-23:00-window-over",
    "sunday",
    "no-hours-friday-23:30",
    "no-hours-saturday-00:00",
]


@pytest.mark.parametrize(("with_hours", "now", "expected"), DAYS, ids=DAY_IDS)
def test_observing_days_now_returns_the_two_nearest_days_of_the_table(with_hours, now, expected):
    if with_hours:
        r1()
        r2()
    assert observing_days(now) == expected


def test_observing_days_result_is_a_list_of_two_plain_dates():
    r1()
    days = observing_days(bg(2026, 11, 26, 12))
    assert len(days) == 2
    assert all(type(d) is date for d in days)


def test_observing_days_now_given_in_utc_uses_the_belgrade_date():
    """2026-11-27 22:30Z is already Saturday 23:30 in Belgrade: Friday's window is over."""
    r1()
    assert observing_days(utc(2026, 11, 27, 22, 30)) == [date(2026, 11, 28), date(2026, 12, 4)]


def test_observing_days_summer_window_ends_at_midnight_belgrade():
    r2()
    just_before = bg(2026, 7, 17, 23, 59)
    after = bg(2026, 7, 18, 0, 0)
    assert observing_days(just_before)[0] == date(2026, 7, 17)
    assert observing_days(after)[0] == date(2026, 7, 18)
