"""`moon_month` and `next_phases` over `SkyTonight` rows (demo content spec 6.4.3; AC-17, AC-18).

The rows come from `tests/moon_factories.py` (set M1, explicit values); nothing is computed.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import translation

from apps.sky.moon_month import moon_lit_path, moon_month, next_phases
from tests.moon_factories import START, make_moon_nights

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

BELGRADE = ZoneInfo("Europe/Belgrade")
PRINCIPAL_DATES = [date(2026, 12, 17), date(2026, 12, 23), date(2026, 12, 31), date(2027, 1, 7)]


@pytest.fixture
def month_en():
    make_moon_nights()
    with translation.override("en"):
        yield moon_month(START)


def test_moon_month_has_30_days_in_ascending_date_order(month_en):
    assert month_en.start == START
    assert [day.date for day in month_en.days] == [START + timedelta(days=n) for n in range(30)]


def test_moon_month_marks_exactly_the_four_principal_nights(month_en):
    principal = [day.date for day in month_en.days if day.is_principal]
    assert principal == PRINCIPAL_DATES
    assert [day.phase for day in month_en.phases] == [
        "new_moon", "first_quarter", "full_moon", "last_quarter",
    ]  # fmt: skip
    assert [day.date for day in month_en.phases] == PRINCIPAL_DATES
    assert all(day.principal_at is not None for day in month_en.phases)
    moments = [day.principal_at for day in month_en.phases]
    assert moments == sorted(moments)


def test_moon_month_non_principal_days_have_no_moment(month_en):
    others = [day for day in month_en.days if not day.is_principal]
    assert len(others) == 26
    assert all(day.principal_at is None for day in others)


def test_moon_month_principal_moment_is_in_belgrade_time(month_en):
    new_moon = month_en.phases[0]
    assert new_moon.principal_at == datetime(2026, 12, 17, 20, 40, tzinfo=BELGRADE)
    assert new_moon.principal_at.utcoffset() == timedelta(hours=1)


def test_moon_month_phase_found_after_midnight_is_labelled_with_the_next_date(month_en):
    quarter = month_en.phases[1]
    assert quarter.date == date(2026, 12, 23)  # the night it belongs to
    assert quarter.principal_at == datetime(2026, 12, 24, 2, 14, tzinfo=BELGRADE)
    assert quarter.principal_label == "First quarter: 24 Dec at 02:14"


def test_moon_month_phase_before_midnight_keeps_the_date_of_the_night(month_en):
    assert month_en.phases[0].principal_label == "New Moon: 17 Dec at 20:40"
    assert month_en.phases[2].principal_label == "Full Moon: 31 Dec at 23:30"


def test_moon_month_phase_label_in_serbian_uses_the_local_date_of_the_moment():
    make_moon_nights()
    with translation.override("sr"):
        quarter = moon_month(START).phases[1]
    assert "24. дец" in quarter.principal_label
    assert quarter.principal_label.endswith("у 02:14")
    assert "23" not in quarter.principal_label


def test_moon_month_day_values_follow_the_row(month_en):
    day = month_en.days[8]  # 2026-12-23, first quarter, 50 %
    assert (day.date, day.phase, day.illumination) == (date(2026, 12, 23), "first_quarter", 50)
    assert day.date_label == "23 Dec"
    assert day.phase_label == "First quarter"
    assert day.waxing is True
    assert "50" in day.illumination_label
    assert day.phase_label in day.aria_label and "50%" in day.aria_label


def test_moon_month_date_label_in_serbian_is_the_short_cyrillic_date():
    make_moon_nights()
    with translation.override("sr"):
        assert moon_month(START).days[8].date_label == "23. дец"


def test_moon_month_waxing_flag_turns_after_the_full_moon_and_new_moon(month_en):
    by_date = {day.date: day for day in month_en.days}
    assert by_date[date(2026, 12, 15)].waxing is False  # old crescent before the new moon
    assert by_date[date(2026, 12, 17)].waxing is True  # new moon 20:40, midnight is after it
    assert by_date[date(2026, 12, 25)].waxing is True
    assert by_date[date(2026, 12, 31)].waxing is False  # full moon 23:30, before midnight
    assert by_date[date(2027, 1, 3)].waxing is False


def test_moon_month_lit_path_is_the_path_of_the_day_illumination(month_en):
    for day in month_en.days:
        assert day.lit_path == moon_lit_path(day.illumination, day.waxing)
    assert month_en.days[2].lit_path == ""  # new moon: nothing is lit


def test_moon_month_takes_only_rows_from_start_to_start_plus_29():
    make_moon_nights(START - timedelta(days=3), 40)
    month = moon_month(START)
    assert month.days[0].date == START
    assert month.days[-1].date == START + timedelta(days=29)
    assert len(month.days) == 30


def test_moon_month_with_gaps_has_only_the_existing_days_and_no_error():
    gaps = {date(2026, 12, 20), date(2026, 12, 21), date(2027, 1, 12)}
    make_moon_nights(skip=gaps)
    month = moon_month(START)
    dates = [day.date for day in month.days]
    assert len(dates) == 27
    assert not gaps & set(dates)
    assert dates == sorted(dates)


def test_moon_month_without_any_rows_is_none():
    assert moon_month(START) is None


def test_moon_month_when_all_rows_are_outside_the_range_is_none():
    make_moon_nights(START + timedelta(days=30), 5)
    assert moon_month(START) is None


def test_moon_month_runs_a_single_query(django_assert_num_queries):
    make_moon_nights()
    with django_assert_num_queries(1):
        moon_month(START)


# --- next_phases (home page) --------------------------------------------------------------------


def test_next_phases_are_the_first_four_principal_phases_by_time():
    make_moon_nights(count=30)
    phases = next_phases(datetime(2026, 12, 15, 15, 0, tzinfo=UTC))
    assert [day.phase for day in phases] == [
        "new_moon", "first_quarter", "full_moon", "last_quarter",
    ]  # fmt: skip
    assert [day.principal_at for day in phases] == sorted(day.principal_at for day in phases)


def test_next_phases_skip_nights_before_tonight():
    make_moon_nights(START - timedelta(days=5), 40)
    phases = next_phases(datetime(2026, 12, 18, 15, 0, tzinfo=UTC))  # the night of 12-18
    assert [day.date for day in phases][:1] == [date(2026, 12, 23)]  # the new moon (12-17) is past


def test_next_phases_do_not_list_a_phase_that_has_passed_even_in_the_same_night():
    make_moon_nights()
    # 04:00 Belgrade on 12-18 (03:00Z) is still the night of 12-17, but its new moon (20:40
    # the evening before) is over: the first phase is the quarter of the night of 12-23
    phases = next_phases(datetime(2026, 12, 18, 3, 0, tzinfo=UTC))
    assert phases[0].date == date(2026, 12, 23)
    assert all(day.principal_at >= datetime(2026, 12, 18, 3, 0, tzinfo=UTC) for day in phases)


def test_next_phases_list_a_phase_later_this_morning_of_the_current_night():
    principal = {
        date(2026, 12, 17): ("first_quarter", datetime(2026, 12, 18, 5, 43, tzinfo=UTC)),  # 06:43
        date(2026, 12, 24): ("full_moon", datetime(2026, 12, 24, 20, 0, tzinfo=UTC)),
    }
    make_moon_nights(START - timedelta(days=5), 40, principal=principal)
    # 06:30 Belgrade on 12-18: after the 06:00 rollover the night is 12-18, yet the phase of the
    # night 12-17 at 06:43 is still ahead and is listed first
    phases = next_phases(datetime(2026, 12, 18, 5, 30, tzinfo=UTC))
    assert [day.date for day in phases] == [date(2026, 12, 17), date(2026, 12, 24)]
    assert phases[0].principal_at == datetime(2026, 12, 18, 6, 43, tzinfo=BELGRADE)
    assert next_phases(datetime(2026, 12, 18, 5, 50, tzinfo=UTC))[0].date == date(2026, 12, 24)


def test_next_phases_stop_at_four():
    make_moon_nights(
        START,
        40,
        principal={
            date(2026, 12, 16): ("new_moon", datetime(2026, 12, 16, 10, 0, tzinfo=UTC)),
            date(2026, 12, 22): ("first_quarter", datetime(2026, 12, 22, 10, 0, tzinfo=UTC)),
            date(2026, 12, 29): ("full_moon", datetime(2026, 12, 29, 10, 0, tzinfo=UTC)),
            date(2027, 1, 5): ("last_quarter", datetime(2027, 1, 5, 10, 0, tzinfo=UTC)),
            date(2027, 1, 12): ("new_moon", datetime(2027, 1, 12, 10, 0, tzinfo=UTC)),
        },
    )
    phases = next_phases(datetime(2026, 12, 15, 15, 0, tzinfo=UTC))
    assert [day.date for day in phases] == [
        date(2026, 12, 16), date(2026, 12, 22), date(2026, 12, 29), date(2027, 1, 5),
    ]  # fmt: skip


def test_next_phases_without_rows_is_an_empty_tuple():
    assert next_phases(datetime(2026, 12, 15, 15, 0, tzinfo=UTC)) == ()


# --- extras of MoonDay / MoonMonthView ----------------------------------------------------------


def test_principal_when_label_is_date_and_time_for_a_principal_day_and_empty_otherwise(month_en):
    assert month_en.phases[1].principal_when_label == "24 Dec at 02:14"
    assert month_en.phases[0].principal_when_label == "17 Dec at 20:40"
    assert month_en.days[0].principal_when_label == ""


def test_aria_label_of_a_principal_day_contains_the_moment(month_en):
    quarter = month_en.phases[1]
    assert "02:14" in quarter.aria_label and "24 Dec" in quarter.aria_label
    assert "02:14" not in month_en.days[0].aria_label
