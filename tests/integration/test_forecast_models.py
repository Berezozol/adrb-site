"""Models and migrations of stage 4 (spec stage-4, 6.1; AC-1, AC-2, AC-3)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction

from apps.core.models import SourceStatus
from apps.sky.models import ForecastPoint, ForecastSnapshot
from tests.sky_factories import make_snapshot, utc

pytestmark = [pytest.mark.integration]

NOW = utc(2026, 11, 26, 11)
T0 = utc(2026, 11, 26, 10)


# --- AC-1: migrations --------------------------------------------------------------------------


def _tables() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.table_names(cursor))


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrations_sky_zero_and_core_0003_drop_tables_and_migrate_restores_them():
    assert {"sky_forecastsnapshot", "sky_forecastpoint", "core_sourcestatus"} <= _tables()
    try:
        call_command("migrate", "sky", "zero", verbosity=0)
        call_command("migrate", "core", "0003", verbosity=0)
        tables = _tables()
        assert not {t for t in tables if t.startswith("sky_")}
        assert "core_sourcestatus" not in tables
    finally:
        call_command("migrate", verbosity=0)
    assert {"sky_forecastsnapshot", "sky_forecastpoint", "core_sourcestatus"} <= _tables()


@pytest.mark.django_db
def test_makemigrations_check_reports_no_missing_migrations():
    # --check exits with a non-zero code (SystemExit) when models and migrations differ
    call_command("makemigrations", check=True, dry_run=True, verbosity=0)


# --- AC-2: ForecastPoint -----------------------------------------------------------------------


@pytest.fixture
def snapshot(db) -> ForecastSnapshot:
    return make_snapshot("open-meteo", T0)


def _point(snapshot: ForecastSnapshot, **fields) -> ForecastPoint:
    fields.setdefault("time", utc(2026, 11, 27, 20))
    return ForecastPoint.objects.create(snapshot=snapshot, **fields)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "constraint"),
    [
        ({"cloud_cover": 101}, "sky_forecastpoint_cloud_range"),
        ({"cloud_low": 101}, "sky_forecastpoint_cloud_range"),
        ({"cloud_mid": 101}, "sky_forecastpoint_cloud_range"),
        ({"cloud_high": 101}, "sky_forecastpoint_cloud_range"),
        ({"cloud_low": -1}, None),
        ({"seeing": 0}, "sky_forecastpoint_seeing_range"),
        ({"seeing": 9}, "sky_forecastpoint_seeing_range"),
        ({"transparency": 0}, "sky_forecastpoint_transparency_range"),
        ({"transparency": 9}, "sky_forecastpoint_transparency_range"),
    ],
    ids=[
        "cloud-101",
        "low-101",
        "mid-101",
        "high-101",
        "low-negative",
        "seeing-0",
        "seeing-9",
        "transparency-0",
        "transparency-9",
    ],
)
def test_forecast_point_value_out_of_range_raises_integrity_error(snapshot, fields, constraint):
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        _point(snapshot, **fields)
    if constraint:
        assert constraint in str(caught.value)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [
        {"cloud_cover": 0, "cloud_low": 0, "cloud_mid": 0, "cloud_high": 0},
        {"cloud_cover": 100, "cloud_low": 100, "cloud_mid": 100, "cloud_high": 100},
        {"seeing": 1, "transparency": 1},
        {"seeing": 8, "transparency": 8},
    ],
    ids=["clouds-0", "clouds-100", "scales-1", "scales-8"],
)
def test_forecast_point_boundary_values_are_saved(snapshot, fields):
    assert _point(snapshot, **fields).pk is not None


@pytest.mark.django_db
def test_forecast_point_all_optional_fields_empty_is_saved(snapshot):
    point = _point(snapshot)
    point.refresh_from_db()
    assert point.cloud_cover is None
    assert (point.cloud_low, point.cloud_mid, point.cloud_high) == (None, None, None)
    assert point.precipitation_mm is None
    assert point.wind_speed is None
    assert (point.seeing, point.transparency) == (None, None)
    assert point.precipitation_type == ""


@pytest.mark.django_db
def test_forecast_point_decimal_fields_keep_one_decimal_place(snapshot):
    point = _point(snapshot, precipitation_mm=Decimal("2.3"), wind_speed=Decimal("10.8"))
    point.refresh_from_db()
    assert (point.precipitation_mm, point.wind_speed) == (Decimal("2.3"), Decimal("10.8"))


@pytest.mark.django_db
def test_forecast_point_same_time_in_one_snapshot_raises_integrity_error(snapshot):
    _point(snapshot)
    with pytest.raises(IntegrityError, match="sky_forecastpoint_unique_time"), transaction.atomic():
        _point(snapshot)


@pytest.mark.django_db
def test_forecast_point_same_time_in_two_snapshots_is_allowed(snapshot):
    other = make_snapshot("7timer", T0)
    _point(snapshot)
    assert _point(other).pk is not None


@pytest.mark.django_db
def test_forecast_snapshot_delete_removes_its_points_only(snapshot):
    other = make_snapshot("7timer", T0)
    for hour in (20, 21):
        _point(snapshot, time=utc(2026, 11, 27, hour))
    _point(other)
    snapshot.delete()
    assert ForecastPoint.objects.count() == 1
    assert ForecastPoint.objects.get().snapshot_id == other.pk


@pytest.mark.django_db
def test_forecast_point_default_order_is_by_time(snapshot):
    for hour in (22, 20, 21):
        _point(snapshot, time=utc(2026, 11, 27, hour))
    assert [p.time.hour for p in snapshot.points.all()] == [20, 21, 22]


@pytest.mark.django_db
@pytest.mark.parametrize("value", ["none", "rain", "snow", "frzr", "icep", ""])
def test_forecast_point_precipitation_type_values_round_trip(snapshot, value):
    point = _point(snapshot, precipitation_type=value)
    point.refresh_from_db()
    assert point.precipitation_type == value


# --- ForecastSnapshot --------------------------------------------------------------------------


@pytest.mark.django_db
def test_forecast_snapshot_str_shows_source_name_and_utc_time():
    snap = make_snapshot("7timer", utc(2026, 11, 26, 9))
    assert str(snap) == "7Timer 2026-11-26 09:00Z"
    assert str(make_snapshot("open-meteo", utc(2026, 11, 26, 9, 30))) == (
        "Open-Meteo 2026-11-26 09:30Z"
    )


@pytest.mark.django_db
def test_forecast_snapshot_default_order_is_newest_first_then_by_pk_descending():
    old = make_snapshot("7timer", utc(2026, 11, 25, 9))
    new = make_snapshot("7timer", utc(2026, 11, 26, 9))
    tie = make_snapshot("open-meteo", utc(2026, 11, 26, 9))
    assert list(ForecastSnapshot.objects.all()) == [tie, new, old]


@pytest.mark.django_db
def test_forecast_snapshot_has_an_index_on_source_and_newest_fetch_first():
    # The name in the spec (sky_snapshot_source_fetched_idx) is 31 characters: Django limits
    # index names to 30 (models.E034), so the index is checked by its columns and order.
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, "sky_forecastsnapshot")
    indexes = [
        c for c in constraints.values() if c["index"] and not c["primary_key"] and not c["unique"]
    ]
    assert any(
        c["columns"] == ["source", "fetched_at"] and c["orders"] == ["ASC", "DESC"] for c in indexes
    ), indexes


@pytest.mark.django_db
def test_forecast_snapshot_keeps_raw_json_and_nullable_issue_time():
    snap = make_snapshot("7timer", T0, raw={"product": "astro", "dataseries": [{"a": 1}]})
    snap.refresh_from_db()
    assert snap.raw == {"product": "astro", "dataseries": [{"a": 1}]}
    assert snap.issued_at is None


def test_forecast_snapshot_source_choices_are_the_two_keys_with_untranslated_names():
    assert [(v, str(label)) for v, label in ForecastSnapshot.Source.choices] == [
        ("7timer", "7Timer"),
        ("open-meteo", "Open-Meteo"),
    ]


# --- AC-3: SourceStatus ------------------------------------------------------------------------

THREE_HOURS = timedelta(hours=3)
ONE_HOUR = timedelta(hours=1)


@pytest.mark.django_db
def test_record_success_on_empty_table_creates_the_record():
    SourceStatus.record_success("7timer", THREE_HOURS, NOW)
    status = SourceStatus.objects.get(source="7timer")
    assert status.last_attempt_at == NOW
    assert status.last_success_at == NOW
    assert status.consecutive_failures == 0
    assert status.expected_interval == THREE_HOURS
    assert status.last_error_at is None
    assert status.last_error == ""


@pytest.mark.django_db
def test_record_success_over_failures_resets_counter_and_keeps_last_error():
    SourceStatus.record_failure("7timer", THREE_HOURS, T0, "SourceUnavailable: HTTP 503")
    SourceStatus.record_failure("7timer", THREE_HOURS, T0, "SourceUnavailable: HTTP 503")
    SourceStatus.record_success("7timer", THREE_HOURS, NOW)
    status = SourceStatus.objects.get()
    assert status.consecutive_failures == 0
    assert status.last_success_at == NOW
    assert status.last_attempt_at == NOW
    assert status.last_error_at == T0
    assert status.last_error == "SourceUnavailable: HTTP 503"


@pytest.mark.django_db
def test_record_failure_on_empty_table_creates_the_record():
    SourceStatus.record_failure("open-meteo", ONE_HOUR, NOW, "SourceRateLimited: HTTP 429")
    status = SourceStatus.objects.get(source="open-meteo")
    assert status.last_attempt_at == NOW
    assert status.last_error_at == NOW
    assert status.last_error == "SourceRateLimited: HTTP 429"
    assert status.consecutive_failures == 1
    assert status.last_success_at is None
    assert status.expected_interval == ONE_HOUR


@pytest.mark.django_db
def test_record_failure_over_success_counts_failures_and_keeps_last_success():
    SourceStatus.record_success("open-meteo", ONE_HOUR, T0)
    SourceStatus.record_failure("open-meteo", ONE_HOUR, NOW, "boom")
    SourceStatus.record_failure("open-meteo", ONE_HOUR, NOW + ONE_HOUR, "boom again")
    status = SourceStatus.objects.get()
    assert status.consecutive_failures == 2
    assert status.last_success_at == T0
    assert status.last_error == "boom again"
    assert status.last_error_at == NOW + ONE_HOUR
    assert status.last_attempt_at == NOW + ONE_HOUR


@pytest.mark.django_db
def test_record_failure_long_message_is_cut_to_500_characters():
    message = "E" + "x" * 699
    SourceStatus.record_failure("7timer", THREE_HOURS, NOW, message)
    stored = SourceStatus.objects.get().last_error
    assert len(stored) == 500
    assert stored == message[:500]


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["success", "failure"])
def test_record_overwrites_expected_interval(method):
    SourceStatus.record_success("7timer", THREE_HOURS, T0)
    if method == "success":
        SourceStatus.record_success("7timer", timedelta(hours=6), NOW)
    else:
        SourceStatus.record_failure("7timer", timedelta(hours=6), NOW, "x")
    assert SourceStatus.objects.get().expected_interval == timedelta(hours=6)


@pytest.mark.django_db
def test_record_calls_keep_one_row_per_source_and_do_not_mix_sources():
    SourceStatus.record_success("7timer", THREE_HOURS, NOW)
    SourceStatus.record_failure("open-meteo", ONE_HOUR, NOW, "x")
    SourceStatus.record_success("7timer", THREE_HOURS, NOW)
    assert list(SourceStatus.objects.values_list("source", "consecutive_failures")) == [
        ("7timer", 0),
        ("open-meteo", 1),
    ]


@pytest.mark.django_db
def test_source_status_source_is_unique():
    SourceStatus.objects.create(source="7timer", expected_interval=THREE_HOURS)
    with pytest.raises(IntegrityError), transaction.atomic():
        SourceStatus.objects.create(source="7timer", expected_interval=THREE_HOURS)


@pytest.mark.django_db
def test_source_status_is_stale_works_on_a_saved_record():
    SourceStatus.record_success("7timer", THREE_HOURS, NOW - timedelta(hours=9, minutes=1))
    assert SourceStatus.objects.get().is_stale(NOW) is True
