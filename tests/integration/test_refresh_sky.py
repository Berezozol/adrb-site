"""Command `refresh_sky` and `apps.sky.tonight.refresh_sky` (spec stage-6, 6.5; AC-20 .. AC-24,
AC-46, AC-47).

The calculation is real (Skyfield with the ephemeris excerpt of the repository): the tests count
and compare rows, they do not re-derive astronomy. The network is forbidden (`no_network`); time is
frozen with `time_machine`. `SKY_DAYS_AHEAD`, `SKY_BACKFILL_PER_RUN` and `SKY_BATCH_NIGHTS` are
settings, so each test sets the ones it needs.
"""

from __future__ import annotations

import io
from collections.abc import Callable
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
import time_machine
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.models import SiteSettings, SourceStatus
from apps.sky.models import SkyPlanet, SkyTonight
from tests.sky_factories import PLANET_BODIES, make_night, utc

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_network"),
]

NOW = utc(2026, 11, 30, 10)  # Monday 11:00 in Belgrade: the night of the day is 2026-11-30
OLD = utc(2026, 11, 29, 1, 17)  # `computed_at` of rows that must stay untouched
DAY = timedelta(days=1)


@pytest.fixture(autouse=True)
def _sky_settings(settings):
    settings.SKY_DAYS_AHEAD = 2
    settings.SKY_BACKFILL_PER_RUN = 0
    settings.SKY_BATCH_NIGHTS = 31


@pytest.fixture(autouse=True)
def _fresh_ephemeris_cache():
    from apps.sky import astronomy

    astronomy.load_ephemeris.cache_clear()
    yield
    astronomy.load_ephemeris.cache_clear()


def run(*args: str, now: datetime = NOW) -> str:
    out = io.StringIO()
    with time_machine.travel(now, tick=False):
        call_command("refresh_sky", *args, stdout=out)
    return out.getvalue()


def fail(*args: str, now: datetime = NOW) -> CommandError:
    with time_machine.travel(now, tick=False), pytest.raises(CommandError) as caught:
        call_command("refresh_sky", *args, stdout=io.StringIO())
    return caught.value


def dates() -> list[date]:
    return list(SkyTonight.objects.order_by("date").values_list("date", flat=True))


def snapshot(night: SkyTonight) -> dict[str, Any]:
    """Every column of the row and of its planets (to prove that a row did not change)."""
    row = {f.name: getattr(night, f.name) for f in SkyTonight._meta.concrete_fields}
    planets = list(night.planets.order_by("sort_order").values())
    return {"row": row, "planets": [{k: v for k, v in p.items() if k != "id"} for p in planets]}


def status() -> SourceStatus:
    return SourceStatus.objects.get(source="sky")


def spy_compute_night(monkeypatch, *, fail_on: Callable[[int, date], bool] | None = None):
    """Wrap `astronomy.compute_night`: count the calls, optionally raise `RuntimeError`."""
    from apps.sky import astronomy

    original = astronomy.compute_night
    calls: list[date] = []

    def wrapper(observer, day, *args, **kwargs):
        calls.append(day)
        if fail_on is not None and fail_on(len(calls), day):
            raise RuntimeError(f"boom on {day}")
        return original(observer, day, *args, **kwargs)

    monkeypatch.setattr(astronomy, "compute_night", wrapper)
    return calls


# --- AC-20: the daily run (future nights) --------------------------------------------------------


def test_refresh_sky_daily_run_creates_the_nights_of_today_and_the_days_ahead():
    run()
    assert dates() == [date(2026, 11, 30) + n * DAY for n in range(4)]


def test_refresh_sky_every_night_has_five_planets_in_the_published_order():
    run()
    assert SkyTonight.objects.count() == 4
    for night in SkyTonight.objects.all():
        planets = list(night.planets.order_by("sort_order"))
        assert [p.body for p in planets] == list(PLANET_BODIES)
        assert [p.sort_order for p in planets] == [1, 2, 3, 4, 5]
    assert SkyPlanet.objects.count() == 20


def test_refresh_sky_rows_carry_the_coordinates_of_site_settings_and_the_time_of_the_run():
    site = SiteSettings.load()
    run()
    for night in SkyTonight.objects.all():
        assert (night.latitude, night.longitude) == (site.observatory_lat, site.observatory_lon)
        assert (night.latitude, night.longitude) == (Decimal("44.8233"), Decimal("20.4503"))
        assert night.computed_at == NOW


def test_refresh_sky_rows_have_events_of_the_right_night_and_visible_planets_have_all_fields():
    run()
    night = SkyTonight.objects.get(date=date(2026, 12, 1))
    assert night.sunset < night.civil_dusk < night.nautical_dusk < night.astronomical_dusk
    assert night.astronomical_dusk < night.astronomical_dawn < night.nautical_dawn
    assert night.nautical_dawn < night.civil_dawn < night.sunrise
    assert night.sunset.date() == date(2026, 12, 1)
    assert night.sunrise.date() == date(2026, 12, 2)
    assert 0 <= night.moon_illumination <= 100
    for planet in night.planets.all():
        assert planet.is_visible == (planet.visible_from is not None)
        if planet.is_visible:
            assert night.civil_dusk <= planet.visible_from <= planet.visible_until
            assert planet.visible_until <= night.civil_dawn
            assert Decimal("10.0") <= planet.best_altitude <= Decimal("90.0")


def test_refresh_sky_records_success_with_a_one_day_expected_interval():
    run()
    current = status()
    assert current.last_success_at == NOW
    assert current.last_attempt_at == NOW
    assert current.expected_interval == DAY
    assert current.consecutive_failures == 0
    assert current.last_error == ""
    assert SourceStatus.objects.count() == 1


def test_refresh_sky_prints_one_summary_line_and_returns_normally():
    output = run()
    assert output.splitlines() == [
        "sky: 4 nights 2026-11-30..2026-12-03, 4 new, 0 updated, 0 backfilled"
    ]


def test_refresh_sky_function_returns_the_result_of_the_run():
    from apps.sky.tonight import SKY_SOURCE, SkyRefreshResult, refresh_sky

    assert SKY_SOURCE == "sky"
    result = refresh_sky(NOW)
    assert isinstance(result, SkyRefreshResult)
    assert (result.first, result.last) == (date(2026, 11, 30), date(2026, 12, 3))
    assert (result.created, result.updated, result.backfilled) == (4, 0, 0)
    again = refresh_sky(NOW + timedelta(hours=1))
    assert (again.created, again.updated, again.backfilled) == (0, 4, 0)


def test_refresh_sky_before_six_in_the_morning_still_starts_with_yesterdays_night():
    run(now=utc(2026, 11, 30, 4, 59))  # 05:59 in Belgrade: still the night of 29 November
    assert dates()[0] == date(2026, 11, 29)
    assert dates()[-1] == date(2026, 12, 2)


# --- AC-21: a repeated run, the past is never deleted --------------------------------------------


def _past_rows() -> list[SkyTonight]:
    return [
        make_night(date(2025, 1, 1), computed_at=OLD),
        make_night(date(2026, 11, 1), computed_at=OLD),
        make_night(date(2026, 11, 29), computed_at=OLD),
    ]


def test_refresh_sky_second_run_on_the_same_day_keeps_the_row_count_and_refreshes_computed_at():
    past = _past_rows()
    before_past = [snapshot(n) for n in past]
    run()
    first = {n.date: snapshot(n) for n in SkyTonight.objects.filter(date__gte=NOW.date())}
    later = NOW + timedelta(hours=4)
    output = run(now=later)

    assert SkyTonight.objects.count() == 3 + 4
    assert output.splitlines()[0].endswith("0 new, 4 updated, 0 backfilled")
    for night in SkyTonight.objects.filter(date__gte=NOW.date()):
        assert night.computed_at == later
        was = first[night.date]
        assert {k: v for k, v in snapshot(night)["row"].items() if k != "computed_at"} == {
            k: v for k, v in was["row"].items() if k != "computed_at"
        }
        assert snapshot(night)["planets"] == was["planets"]
    for row, was in zip(past, before_past, strict=True):
        row.refresh_from_db()
        assert snapshot(row) == was
        assert row.computed_at == OLD


def test_refresh_sky_never_deletes_past_nights_even_far_outside_the_window():
    far = make_night(date(2025, 1, 1), computed_at=OLD)
    run()
    run(now=NOW + timedelta(days=30))
    assert SkyTonight.objects.filter(pk=far.pk).exists()
    assert date(2026, 11, 30) in dates()  # the first run's nights stay as well


def test_refresh_sky_planet_rows_are_replaced_not_duplicated_on_a_second_run():
    run()
    run(now=NOW + timedelta(hours=1))
    assert SkyPlanet.objects.count() == 20
    for night in SkyTonight.objects.all():
        assert night.planets.count() == 5


# --- AC-22: no ephemeris file --------------------------------------------------------------------


def test_refresh_sky_without_the_ephemeris_file_fails_and_records_the_error(settings, tmp_path):
    existing = make_night(date(2026, 12, 1), computed_at=OLD)
    before = snapshot(existing)
    SourceStatus.record_failure("sky", DAY, OLD, "RuntimeError: earlier")
    settings.SKYFIELD_EPHEMERIS_PATH = str(tmp_path / "missing.bsp")

    error = fail()

    assert isinstance(error, CommandError)
    current = status()
    assert current.consecutive_failures == 2
    assert current.last_error.startswith("EphemerisUnavailable: ")
    assert "missing.bsp" in current.last_error
    assert current.last_error_at == NOW
    assert current.last_success_at is None
    assert SkyTonight.objects.count() == 1
    existing.refresh_from_db()
    assert snapshot(existing) == before


def test_refresh_sky_without_the_ephemeris_file_and_without_a_status_creates_one_failure(
    settings, tmp_path
):
    settings.SKYFIELD_EPHEMERIS_PATH = str(tmp_path / "missing.bsp")
    fail()
    assert status().consecutive_failures == 1
    assert SkyTonight.objects.count() == 0


# --- AC-23: one transaction ----------------------------------------------------------------------


def test_refresh_sky_error_on_the_third_night_writes_and_changes_nothing(monkeypatch):
    existing = make_night(date(2026, 11, 30), computed_at=OLD)
    before = snapshot(existing)
    calls = spy_compute_night(monkeypatch, fail_on=lambda number, day: number == 3)

    error = fail()

    assert isinstance(error, CommandError)
    assert len(calls) == 3
    assert dates() == [date(2026, 11, 30)]
    existing.refresh_from_db()
    assert snapshot(existing) == before
    assert SkyPlanet.objects.count() == 5
    current = status()
    assert current.consecutive_failures == 1
    assert current.last_error.startswith("RuntimeError: ")
    assert current.last_success_at is None


def test_refresh_sky_failure_after_a_success_keeps_the_last_success_time(monkeypatch):
    run()
    spy_compute_night(monkeypatch, fail_on=lambda number, day: True)
    fail(now=NOW + timedelta(days=1))
    current = status()
    assert current.last_success_at == NOW
    assert current.consecutive_failures == 1
    assert SkyTonight.objects.count() == 4


# --- AC-24: the coordinates come from SiteSettings -----------------------------------------------


def test_refresh_sky_after_the_coordinates_changed_recomputes_with_the_new_ones():
    run()
    before = {n.date: n.sunset for n in SkyTonight.objects.all()}
    site = SiteSettings.load()
    site.observatory_lat = Decimal("45.250000")
    site.observatory_lon = Decimal("19.850000")
    site.save()

    run(now=NOW + timedelta(hours=2))

    assert SkyTonight.objects.count() == 4
    for night in SkyTonight.objects.all():
        assert (night.latitude, night.longitude) == (Decimal("45.250000"), Decimal("19.850000"))
        assert night.sunset != before[night.date]
        assert abs(night.sunset - before[night.date]) < timedelta(minutes=10)  # 0.6 degrees west


# --- AC-46: backfill of the past in the daily run ------------------------------------------------


def test_refresh_sky_backfill_creates_missing_past_nights_newest_first_and_leaves_existing_ones(
    settings,
):
    settings.SKY_BACKFILL_PER_RUN = 3
    old = [
        make_night(date(2026, 11, 1), computed_at=OLD),
        make_night(date(2026, 11, 28), computed_at=OLD),
    ]
    before = [snapshot(n) for n in old]

    output = run()

    assert dates() == [
        date(2026, 11, 1),
        date(2026, 11, 26),
        date(2026, 11, 27),
        date(2026, 11, 28),
        date(2026, 11, 29),
        date(2026, 11, 30),
        date(2026, 12, 1),
        date(2026, 12, 2),
        date(2026, 12, 3),
    ]
    assert output.splitlines() == [
        "sky: 4 nights 2026-11-30..2026-12-03, 4 new, 0 updated, 3 backfilled"
    ]
    for row, was in zip(old, before, strict=True):
        row.refresh_from_db()
        assert snapshot(row) == was
    for day in (date(2026, 11, 29), date(2026, 11, 27), date(2026, 11, 26)):
        assert SkyTonight.objects.get(date=day).computed_at == NOW


def test_refresh_sky_next_run_continues_the_backfill_with_older_nights(settings):
    settings.SKY_BACKFILL_PER_RUN = 3
    make_night(date(2026, 11, 1), computed_at=OLD)
    make_night(date(2026, 11, 28), computed_at=OLD)
    run()
    output = run(now=NOW + timedelta(hours=1))
    assert [d for d in dates() if d < date(2026, 11, 30)] == [
        date(2026, 11, 1),
        date(2026, 11, 23),
        date(2026, 11, 24),
        date(2026, 11, 25),
        date(2026, 11, 26),
        date(2026, 11, 27),
        date(2026, 11, 28),
        date(2026, 11, 29),
    ]
    assert output.splitlines()[0].endswith("3 backfilled")


def test_refresh_sky_backfill_does_not_recompute_nights_that_exist(settings, monkeypatch):
    settings.SKY_BACKFILL_PER_RUN = 3
    for n in range(1, 30):
        make_night(date(2026, 11, n), computed_at=OLD)
    calls = spy_compute_night(monkeypatch)
    output = run()
    future = [date(2026, 11, 30) + n * DAY for n in range(4)]
    assert sorted(d for d in calls if d >= date(2026, 11, 1)) == future
    # the three newest missing nights are the end of October
    assert sorted(d for d in calls if d < date(2026, 11, 1)) == [
        date(2026, 10, 29),
        date(2026, 10, 30),
        date(2026, 10, 31),
    ]
    assert output.splitlines()[0].endswith("3 backfilled")


# --- AC-47: --from and --recompute ---------------------------------------------------------------


def test_refresh_sky_from_date_creates_every_missing_past_night_and_keeps_existing(settings):
    existing = make_night(date(2026, 11, 22), computed_at=OLD)
    before = snapshot(existing)

    run("--from", "2026-11-20")

    past = [d for d in dates() if d < date(2026, 11, 30)]
    assert past == [date(2026, 11, 20) + n * DAY for n in range(10)]
    assert SkyTonight.objects.filter(date__gte=date(2026, 11, 30)).count() == 4
    existing.refresh_from_db()
    assert snapshot(existing) == before
    assert SkyTonight.objects.get(date=date(2026, 11, 21)).computed_at == NOW


def test_refresh_sky_from_date_with_recompute_refreshes_every_night_of_the_range():
    existing = make_night(date(2026, 11, 22), computed_at=OLD)
    later = NOW + timedelta(hours=1)
    run("--from", "2026-11-20")
    run("--from", "2026-11-20", "--recompute", now=later)

    past = SkyTonight.objects.filter(date__lt=date(2026, 11, 30))
    assert past.count() == 10
    assert set(past.values_list("computed_at", flat=True)) == {later}
    existing.refresh_from_db()
    assert existing.computed_at == later
    assert existing.planets.count() == 5
    assert SkyPlanet.objects.count() == (10 + 4) * 5


def test_refresh_sky_from_date_without_recompute_second_time_creates_nothing_new():
    run("--from", "2026-11-20")
    later = NOW + timedelta(hours=1)
    run("--from", "2026-11-20", now=later)
    past = SkyTonight.objects.filter(date__lt=date(2026, 11, 30))
    assert set(past.values_list("computed_at", flat=True)) == {NOW}


@pytest.mark.parametrize(
    "value",
    ["2024-12-31", "2026-11-30", "2026-12-01", "2026-13-01", "yesterday", ""],
    ids=["before-excerpt", "today-is-not-past", "future", "not-a-date", "word", "empty"],
)
def test_refresh_sky_from_invalid_date_raises_command_error_and_changes_nothing(value):
    fail("--from", value)
    assert SkyTonight.objects.count() == 0
    assert SkyPlanet.objects.count() == 0
    assert SourceStatus.objects.count() == 0


def test_refresh_sky_recompute_without_from_raises_command_error_and_changes_nothing():
    existing = make_night(date(2026, 11, 22), computed_at=OLD)
    fail("--recompute")
    existing.refresh_from_db()
    assert existing.computed_at == OLD
    assert SkyTonight.objects.count() == 1
    assert SourceStatus.objects.count() == 0


def test_refresh_sky_from_yesterdays_night_is_the_last_accepted_date():
    run("--from", "2026-11-29")
    assert date(2026, 11, 29) in dates()
    assert SkyTonight.objects.filter(date__lt=date(2026, 11, 30)).count() == 1


def test_refresh_sky_error_in_a_batch_rolls_back_that_batch_and_keeps_the_previous_ones(
    settings, monkeypatch
):
    settings.SKY_BATCH_NIGHTS = 5
    spy_compute_night(monkeypatch, fail_on=lambda number, day: day == date(2026, 11, 27))

    error = fail("--from", "2026-11-20")

    assert isinstance(error, CommandError)
    past = [d for d in dates() if d < date(2026, 11, 30)]
    assert past == [date(2026, 11, 20) + n * DAY for n in range(5)]  # 20 .. 24, batch two is gone
    for kept in SkyTonight.objects.filter(date__lt=date(2026, 11, 30)):
        assert kept.planets.count() == 5
    current = status()
    assert current.consecutive_failures == 1
    assert current.last_error.startswith("RuntimeError: ")
    assert current.last_success_at is None


def test_refresh_sky_from_date_computes_the_past_from_old_to_new(settings, monkeypatch):
    settings.SKY_BATCH_NIGHTS = 4
    calls = spy_compute_night(monkeypatch)
    run("--from", "2026-11-20")
    past_calls = [d for d in calls if d < date(2026, 11, 30)]
    assert past_calls == [date(2026, 11, 20) + n * DAY for n in range(10)]
