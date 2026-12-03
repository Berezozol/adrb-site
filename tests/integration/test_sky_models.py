"""Models and migrations of the sky (spec stage-6, 6.1, 6.10.1; AC-19, AC-51 constraints).

`SkyTonight`, `SkyPlanet` (migration 0002) and `ForecastRecord` (migration 0003). The database
itself refuses inconsistent rows: every constraint is checked by writing an invalid row.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction

from apps.sky.models import ForecastRecord, SkyPlanet, SkyTonight
from tests.sky_factories import (
    ALL_PLANETS_VISIBLE,
    N1_FIELDS,
    NO_PLANETS_VISIBLE,
    PLANET_BODIES,
    make_night,
    make_record,
    utc,
)

pytestmark = [pytest.mark.integration]

DAY = date(2026, 12, 4)


def _tables() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.table_names(cursor))


# --- AC-19: migrations ------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrations_sky_0001_drops_the_sky_tables_and_migrate_restores_them():
    assert {"sky_skytonight", "sky_skyplanet", "sky_forecastrecord"} <= _tables()
    try:
        call_command("migrate", "sky", "0001", verbosity=0)
        tables = _tables()
        assert "sky_forecastsnapshot" in tables  # stage 4 stays
        assert not {"sky_skytonight", "sky_skyplanet", "sky_forecastrecord"} & tables
    finally:
        call_command("migrate", verbosity=0)
    assert {"sky_skytonight", "sky_skyplanet", "sky_forecastrecord"} <= _tables()


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migration_0003_forecastrecord_is_reversible_without_touching_the_night_tables():
    try:
        call_command("migrate", "sky", "0002", verbosity=0)
        tables = _tables()
        assert "sky_forecastrecord" not in tables
        assert {"sky_skytonight", "sky_skyplanet"} <= tables
    finally:
        call_command("migrate", verbosity=0)
    assert "sky_forecastrecord" in _tables()


@pytest.mark.django_db
def test_makemigrations_check_reports_no_missing_migrations():
    call_command("makemigrations", check=True, dry_run=True, verbosity=0)


# --- AC-19: SkyTonight ------------------------------------------------------------------------


@pytest.mark.django_db
def test_make_night_saves_the_night_with_five_planets_in_order_and_n1_values():
    night = make_night(DAY)
    night.refresh_from_db()
    assert night.date == DAY
    assert (night.latitude, night.longitude) == (Decimal("44.8233"), Decimal("20.4503"))
    assert night.sunset == N1_FIELDS["sunset"]
    assert night.moon_phase == "waxing_gibbous"
    assert night.moon_illumination == 78
    assert night.moon_phase_at is None
    assert [(p.body, p.sort_order) for p in night.planets.order_by("sort_order")] == [
        (body, number) for number, body in enumerate(PLANET_BODIES, start=1)
    ]
    assert list(night.planets.order_by("sort_order").values_list("is_visible", flat=True)) == [
        False,
        True,
        False,
        True,
        True,
    ]


@pytest.mark.django_db
def test_skytonight_events_may_be_empty_for_a_night_without_them():
    night = make_night(
        DAY, moonrise=None, moonset=None, moon_transit=None, moon_phase_at=None, sunrise=None
    )
    night.refresh_from_db()
    assert (night.moonrise, night.moonset, night.moon_transit, night.sunrise) == (None,) * 4


@pytest.mark.django_db
def test_skytonight_date_is_unique():
    make_night(DAY)
    with pytest.raises(IntegrityError), transaction.atomic():
        make_night(DAY)
    assert SkyTonight.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"moon_illumination": 101}, "sky_tonight_illumination_range"),
        ({"moon_phase": "half"}, "sky_tonight_moon_phase_valid"),
        ({"moon_phase": ""}, "sky_tonight_moon_phase_valid"),
    ],
    ids=["illumination-101", "phase-half", "phase-empty"],
)
def test_skytonight_invalid_value_raises_integrity_error_naming_the_constraint(fields, constraint):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_night(DAY, **fields)
    assert constraint in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [{"moon_illumination": 0}, {"moon_illumination": 100}, {"moon_phase": "new_moon"}],
    ids=["0", "100", "new_moon"],
)
def test_skytonight_boundary_values_are_saved(fields):
    assert make_night(DAY, **fields).pk is not None


@pytest.mark.django_db
def test_skytonight_all_eight_phases_are_accepted():
    phases = [
        "new_moon",
        "waxing_crescent",
        "first_quarter",
        "waxing_gibbous",
        "full_moon",
        "waning_gibbous",
        "last_quarter",
        "waning_crescent",
    ]
    for number, phase in enumerate(phases):
        make_night(date(2026, 12, 1) + timedelta(days=number), moon_phase=phase)
    assert SkyTonight.objects.count() == 8
    assert [c[0] for c in SkyTonight._meta.get_field("moon_phase").choices] == phases


@pytest.mark.django_db
def test_skytonight_is_ordered_by_date():
    for day in (date(2026, 12, 6), date(2026, 12, 4), date(2026, 12, 5)):
        make_night(day)
    assert list(SkyTonight.objects.values_list("date", flat=True)) == [
        date(2026, 12, 4),
        date(2026, 12, 5),
        date(2026, 12, 6),
    ]


# --- AC-19: SkyPlanet -------------------------------------------------------------------------


def _planet(night: SkyTonight, **fields) -> SkyPlanet:
    fields.setdefault("sort_order", 1)
    return SkyPlanet.objects.create(night=night, **fields)


@pytest.mark.django_db
def test_skyplanet_second_row_of_the_same_body_in_a_night_raises_integrity_error():
    night = make_night(DAY)
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _planet(night, body="venus", is_visible=False)
    assert "sky_planet_unique_body" in str(caught.value)
    assert night.planets.count() == 5


@pytest.mark.django_db
def test_skyplanet_same_body_in_another_night_is_allowed():
    make_night(DAY)
    make_night(DAY + timedelta(days=1))
    assert SkyPlanet.objects.filter(body="venus").count() == 2


@pytest.mark.django_db
def test_skyplanet_visible_without_visible_from_raises_integrity_error():
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    values = dict(ALL_PLANETS_VISIBLE["venus"] or {})
    values["visible_from"] = None
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _planet(night, body="venus", is_visible=True, **values)
    assert "sky_planet_visible_fields" in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "missing",
    ["visible_from", "visible_until", "best_time", "best_altitude", "best_azimuth"],
)
def test_skyplanet_visible_with_any_of_the_five_fields_empty_is_refused(missing):
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    values = dict(ALL_PLANETS_VISIBLE["venus"] or {})
    values[missing] = None
    with pytest.raises(IntegrityError), transaction.atomic():
        _planet(night, body="venus", is_visible=True, **values)


@pytest.mark.django_db
def test_skyplanet_invisible_with_best_altitude_raises_integrity_error():
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _planet(night, body="venus", is_visible=False, best_altitude=Decimal("12.0"))
    assert "sky_planet_visible_fields" in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"best_altitude": Decimal("9.9")}, "sky_planet_altitude_range"),
        ({"best_altitude": Decimal("90.1")}, "sky_planet_altitude_range"),
        ({"best_azimuth": Decimal("360.0")}, "sky_planet_azimuth_range"),
        ({"best_azimuth": Decimal("-0.1")}, "sky_planet_azimuth_range"),
    ],
    ids=["altitude-9.9", "altitude-90.1", "azimuth-360", "azimuth-negative"],
)
def test_skyplanet_value_out_of_range_raises_integrity_error(fields, constraint):
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    values = {**(ALL_PLANETS_VISIBLE["venus"] or {}), **fields}
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _planet(night, body="venus", is_visible=True, **values)
    assert constraint in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"best_altitude": Decimal("10.0")},
        {"best_altitude": Decimal("90.0")},
        {"best_azimuth": Decimal("0.0")},
        {"best_azimuth": Decimal("359.9")},
    ],
    ids=["altitude-10", "altitude-90", "azimuth-0", "azimuth-359.9"],
)
def test_skyplanet_boundary_values_are_saved(fields):
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    values = {**(ALL_PLANETS_VISIBLE["venus"] or {}), **fields}
    assert _planet(night, body="venus", is_visible=True, **values).pk is not None


@pytest.mark.django_db
def test_skyplanet_unknown_body_raises_integrity_error():
    night = make_night(DAY, planets=NO_PLANETS_VISIBLE)
    night.planets.all().delete()
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _planet(night, body="uranus", is_visible=False)
    assert "sky_planet_body_valid" in str(caught.value)


@pytest.mark.django_db
def test_skyplanet_rows_are_deleted_with_their_night_and_ordered_by_night_then_sort_order():
    first = make_night(DAY)
    second = make_night(DAY + timedelta(days=1))
    pairs = list(SkyPlanet.objects.values_list("night__date", "sort_order"))
    assert pairs == sorted(pairs)
    first.delete()
    assert SkyPlanet.objects.filter(night=second).count() == 5
    assert SkyPlanet.objects.count() == 5


# --- AC-51: ForecastRecord ----------------------------------------------------------------------


@pytest.mark.django_db
def test_forecast_record_valid_row_is_saved_and_read_back():
    make_record(moon_note="moon_bright")
    record = ForecastRecord.objects.get()
    assert record.night == date(2026, 11, 27)
    assert record.verdict == "go"
    assert record.reasons == [{"code": "clear", "cloud": 15, "wind": None, "source": None}]
    assert record.wind_max == Decimal("3.5")
    assert (record.window_start, record.window_end) == (
        utc(2026, 11, 27, 19),
        utc(2026, 11, 27, 22),
    )
    assert record.moon_note == "moon_bright"


@pytest.mark.django_db
def test_forecast_record_nullable_fields_accept_none_and_moon_note_may_be_empty():
    make_record(
        cloud_open_meteo=None,
        cloud_seventimer=None,
        seeing=None,
        transparency=None,
        wind_max=None,
        open_meteo_fetched_at=None,
        seventimer_fetched_at=None,
        moon_note="",
    )
    record = ForecastRecord.objects.get()
    assert (record.cloud_open_meteo, record.seeing, record.wind_max) == (None, None, None)


@pytest.mark.django_db
@pytest.mark.parametrize("verdict", ["go", "maybe", "no_go"])
def test_forecast_record_the_three_verdicts_are_accepted(verdict):
    assert make_record(verdict=verdict).verdict == verdict


@pytest.mark.django_db
def test_forecast_record_second_row_for_the_same_night_raises_integrity_error():
    make_record()
    with pytest.raises(IntegrityError), transaction.atomic():
        make_record()
    assert ForecastRecord.objects.count() == 1


def _window_start(night: date = date(2026, 11, 27)):
    return utc(night.year, night.month, night.day, 19)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"verdict": "no_data"}, "sky_forecastrecord_verdict_valid"),
        ({"verdict": "no_session"}, "sky_forecastrecord_verdict_valid"),
        ({"window_end": _window_start()}, "sky_forecastrecord_window_order"),
        ({"window_end": _window_start() - timedelta(hours=1)}, "sky_forecastrecord_window_order"),
        ({"computed_at": _window_start()}, "sky_forecastrecord_computed_before_window"),
        (
            {"computed_at": _window_start() + timedelta(minutes=1)},
            "sky_forecastrecord_computed_before_window",
        ),
        ({"cloud_open_meteo": 101}, "sky_forecastrecord_cloud_range"),
        ({"cloud_seventimer": 101}, "sky_forecastrecord_cloud_range"),
        ({"seeing": 9}, "sky_forecastrecord_seeing_range"),
        ({"seeing": 0}, "sky_forecastrecord_seeing_range"),
        ({"transparency": 9}, "sky_forecastrecord_transparency_range"),
        ({"transparency": 0}, "sky_forecastrecord_transparency_range"),
    ],
    ids=[
        "verdict-no_data",
        "verdict-no_session",
        "window-empty",
        "window-reversed",
        "computed-at-window-start",
        "computed-after-window-start",
        "cloud-om-101",
        "cloud-st-101",
        "seeing-9",
        "seeing-0",
        "transparency-9",
        "transparency-0",
    ],
)
def test_forecast_record_invalid_value_raises_integrity_error_naming_the_constraint(
    fields, constraint
):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_record(**fields)
    assert constraint in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"cloud_open_meteo": 0, "cloud_seventimer": 100},
        {"seeing": 1, "transparency": 8},
        {"seeing": 8, "transparency": 1},
        {"computed_at": _window_start() - timedelta(seconds=1)},
    ],
    ids=["cloud-0-100", "scales-1-8", "scales-8-1", "computed-one-second-before"],
)
def test_forecast_record_boundary_values_are_saved(fields):
    assert make_record(**fields).pk is not None


@pytest.mark.django_db
def test_forecast_record_is_ordered_newest_night_first():
    for day in (date(2026, 11, 20), date(2026, 11, 27), date(2026, 11, 21)):
        make_record(day)
    assert list(ForecastRecord.objects.values_list("night", flat=True)) == [
        date(2026, 11, 27),
        date(2026, 11, 21),
        date(2026, 11, 20),
    ]
