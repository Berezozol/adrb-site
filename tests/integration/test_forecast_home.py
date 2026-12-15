"""F1 (AC-5): `forecast_home(now)`, the rule of the forecast block of the home page.

Spec 2026-12-14, 6.3. `S` are the (up to two) evenings of the observatory whose window has not
ended; `N` are the three nights of the forecast page; `closed_nights` is the number of nights of
`N` that are not in `S`. The observatory is open on Fridays and Saturdays from 20:00 without a
closing time (window 20:00-23:00 Belgrade). 2026-12-14 is a Monday.

The rule needs the database (snapshots, opening hours), so it lives in the integration layer.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest
from django.utils import translation

from apps.sky.services import ForecastOverview, forecast_home, forecast_overview
from tests.sky_factories import make_cover, make_observatory_hours, make_site_settings, utc

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def d(day: int, month: int = 12) -> date:
    return date(2026, month, day)


def home(now: datetime, lang: str = "en") -> ForecastOverview:
    with translation.override(lang):
        return forecast_home(now)


def covering(now: datetime, *days: date, **kwargs) -> None:
    make_cover(list(days), now=now, **kwargs)


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


@pytest.mark.parametrize(
    ("now", "shown", "closed"),
    [
        # Saturday 23:30: the evening is over -> the next two Fridays/Saturdays; 3 nights closed
        (utc(2026, 12, 19, 22, 30), [d(25), d(26)], 3),
        # Saturday 22:59: the evening is still on; nights 19, 20, 21 -> 20 and 21 are closed
        (utc(2026, 12, 19, 21, 59), [d(19), d(25)], 2),
        # Monday noon: both evenings are ahead; all three nights (14, 15, 16) are closed
        (utc(2026, 12, 14, 11, 0), [d(18), d(19)], 3),
        # Thursday noon: nights 17, 18, 19 -> only 17 is closed
        (utc(2026, 12, 17, 11, 0), [d(18), d(19)], 1),
        # Friday noon: nights 18, 19, 20 -> only Sunday is closed
        (utc(2026, 12, 18, 11, 0), [d(18), d(19)], 1),
        # Friday 23:30: Friday is over; nights 19, 20, 21; the evenings are Sat 19 and Fri 25
        (utc(2026, 12, 18, 22, 30), [d(19), d(25)], 2),
    ],
    ids=[
        "saturday-after-the-window",
        "saturday-last-minute",
        "monday",
        "thursday",
        "friday-noon",
        "friday-after-the-window",
    ],
)
def test_home_forecast_shows_the_next_two_evenings_and_counts_the_other_nights(now, shown, closed):
    covering(now, *[d(n) for n in range(14, 29)])
    result = home(now)
    assert [day.date for day in result.days] == shown
    assert all(day.is_session for day in result.days)
    assert result.closed_nights == closed


def test_home_forecast_has_no_note_about_the_next_session():
    now = utc(2026, 12, 19, 22, 30)
    covering(now, d(25), d(26))
    assert home(now).next_session_note == ""


def test_home_forecast_with_an_empty_cache_has_no_days_and_no_closed_nights():
    result = home(utc(2026, 12, 14, 11, 0))
    assert result.days == ()
    assert result.is_empty is True
    assert result.closed_nights == 0


def test_home_forecast_without_observatory_hours_equals_the_overview_of_the_page():
    from apps.society.models import OpeningHours

    OpeningHours.objects.all().delete()
    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16))
    result = home(now)
    assert result == forecast_overview_in("en", now)
    assert [day.date for day in result.days] == [d(14), d(15), d(16)]
    assert result.closed_nights == 0


def forecast_overview_in(lang: str, now: datetime) -> ForecastOverview:
    with translation.override(lang):
        return forecast_overview(now)


def test_home_forecast_with_only_planetarium_hours_equals_the_overview_of_the_page():
    from apps.society.models import OpeningHours
    from tests.society_factories import make_hours

    OpeningHours.objects.all().delete()
    make_hours(venue="planetarium", weekdays=[6])
    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16))
    assert home(now) == forecast_overview_in("en", now)


def test_home_forecast_evenings_without_data_yet_are_cards_of_the_reason_not_yet():
    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16))
    result = home(now)
    assert [day.pending for day in result.days] == ["not_yet", "not_yet"]
    assert [day.state for day in result.days] == ["no_data", "no_data"]
    assert result.has_forecast is False
    assert result.all_unavailable is False
    assert result.has_unavailable is False


def test_home_forecast_flags_follow_the_shown_evenings_only():
    """Thursday 17th: Thursday is covered, the evenings are not -> 'unavailable' for both.

    The covered Thursday is not shown, so `has_forecast` is False and `all_unavailable` True
    (the flags are computed over the shown days, spec 6.3).
    """
    now = utc(2026, 12, 17, 11, 0)
    covering(now, d(17))
    result = home(now)
    assert [day.pending for day in result.days] == ["unavailable", "unavailable"]
    assert result.has_forecast is False
    assert result.all_unavailable is True
    assert result.unavailable_session_label != ""


def test_home_forecast_with_verdicts_has_them_and_no_unavailable_flags():
    now = utc(2026, 12, 17, 11, 0)
    covering(now, d(17), d(18), d(19))
    result = home(now)
    assert [day.state for day in result.days] == ["go", "go"]
    assert result.has_forecast is True
    assert result.all_unavailable is False
    assert result.unavailable_session_label == ""


# --- stale_names -------------------------------------------------------------------------------


NOW = utc(2026, 12, 17, 11, 0)


@pytest.mark.parametrize(
    ("kwargs", "stale"),
    [
        ({}, ()),
        ({"seventimer_age": timedelta(hours=10)}, ("7timer",)),
        ({"open_meteo_age": timedelta(hours=4)}, ("open-meteo",)),
        (
            {"seventimer_age": timedelta(hours=10), "open_meteo_age": timedelta(hours=4)},
            ("7timer", "open-meteo"),
        ),
    ],
    ids=["fresh", "7timer", "open-meteo", "both-in-the-order-of-the-sources"],
)
@pytest.mark.parametrize("function", ["home", "overview"])
def test_stale_names_are_the_names_of_the_stale_sources_in_the_order_of_sources(
    function, kwargs, stale
):
    """§6.2: `stale_names` are `SourceFreshness.name` of the sources with state "stale"."""
    covering(NOW, d(17), d(18), d(19), **kwargs)
    result = home(NOW) if function == "home" else forecast_overview_in("en", NOW)
    expected = tuple(item.name for item in result.sources if item.state == "stale")
    assert [item.source for item in result.sources if item.state == "stale"] == list(stale)
    assert all(expected)
    assert result.stale_names == expected
    assert result.has_stale is bool(expected)


def test_stale_names_are_the_same_in_every_language():
    covering(NOW, d(17), d(18), d(19), seventimer_age=timedelta(hours=10))
    names = home(NOW, "sr").stale_names
    assert names == home(NOW, "en").stale_names
    assert len(names) == 1


def test_forecast_overview_keeps_three_nights_and_no_closed_count():
    covering(NOW, d(17), d(18), d(19))
    result = forecast_overview_in("en", NOW)
    assert [day.date for day in result.days] == [d(17), d(18), d(19)]
    assert result.closed_nights == 0


# --- pending_note and updated_at (docs/ARCHITECTURE.md section 6, "fields of ForecastOverview") --


def plain(text: str) -> str:
    """The texts keep a no-break space between the day and the month; compare with a plain one."""
    return text.replace("\xa0", " ")


def only_weekdays(*weekdays: int) -> None:
    from apps.society.models import OpeningHours
    from tests.society_factories import make_hours

    OpeningHours.objects.all().delete()
    make_hours(weekdays=list(weekdays), closes_at=None)


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за суботу стиже у четвртак, 17. децембра."),
        ("en", "The forecast for Saturday arrives on Thursday, 17 December."),
    ],
)
def test_pending_note_when_the_first_evening_is_saturday_names_saturday_and_thursday(lang, note):
    only_weekdays(6)
    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16))
    result = home(now, lang)
    assert result.days[0].date == d(19)
    assert plain(result.pending_note) == note


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за петак стиже у среду, 30. децембра."),
        ("en", "The forecast for Friday arrives on Wednesday, 30 December."),
    ],
)
def test_pending_note_across_the_new_year_points_to_the_old_year(lang, note):
    """Friday 1 January 2027: its forecast arrives two days earlier, on 30 December 2026."""
    only_weekdays(5)
    now = utc(2026, 12, 28, 11, 0)
    covering(now, d(28), d(29), d(30))
    result = home(now, lang)
    assert result.days[0].date == date(2027, 1, 1)
    assert plain(result.pending_note) == note


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за петак стиже у среду, 6. јануара."),
        ("en", "The forecast for Friday arrives on Wednesday, 6 January."),
    ],
)
def test_pending_note_uses_the_genitive_of_january(lang, note):
    only_weekdays(5)
    now = utc(2027, 1, 4, 11, 0)  # Monday
    covering(now, date(2027, 1, 4), date(2027, 1, 5), date(2027, 1, 6))
    result = home(now, lang)
    assert result.days[0].date == date(2027, 1, 8)
    assert plain(result.pending_note) == note


def test_pending_note_is_empty_with_an_empty_cache():
    result = home(utc(2026, 12, 14, 11, 0))
    assert result.is_empty is True
    assert result.pending_note == ""


def test_pending_note_is_empty_when_an_evening_has_a_verdict():
    now = utc(2026, 12, 17, 11, 0)
    covering(now, d(17), d(18), d(19))
    assert home(now).pending_note == ""


def test_pending_note_is_empty_when_the_first_evening_is_unavailable():
    now = utc(2026, 12, 17, 11, 0)
    covering(now, d(17))
    result = home(now)
    assert result.days[0].pending == "unavailable"
    assert result.pending_note == ""


def test_updated_at_is_the_oldest_fetch_time_of_both_sources():
    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16), seventimer_age=timedelta(hours=14))
    result = home(now)
    assert result.updated_at == now - timedelta(hours=14)
    assert plain(result.updated_label) == "13 December, 22:00"


@pytest.mark.parametrize("missing", ["7timer", "open-meteo"])
def test_updated_at_with_one_source_without_a_snapshot_takes_the_other_one(missing):
    from apps.sky.models import ForecastSnapshot

    now = utc(2026, 12, 14, 11, 0)
    covering(now, d(14), d(15), d(16), seventimer_age=timedelta(hours=2))
    ForecastSnapshot.objects.filter(source=missing).delete()
    fetched = {"7timer": timedelta(minutes=30), "open-meteo": timedelta(hours=2)}[missing]
    result = home(now)
    assert result.updated_at == now - fetched
    assert (
        plain(result.updated_label)
        == {
            "7timer": "14 December, 11:30",
            "open-meteo": "14 December, 10:00",
        }[missing]
    )
    assert [s.state for s in result.sources if s.source == missing] == ["missing"]


def test_updated_at_is_none_and_the_label_empty_without_any_snapshot():
    result = home(utc(2026, 12, 14, 11, 0))
    assert result.updated_at is None
    assert result.updated_label == ""
