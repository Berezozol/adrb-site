"""The forecast archive `ForecastRecord` written by the forecast commands (spec stage-6, 6.10;
AC-49 .. AC-52).

The sources are mocked with `respx` (no network); the data is the set S1 of stage 4 (Friday
2026-11-27 `go`, Saturday 2026-11-28 `no_go`, window 19:00Z-22:00Z) plus the Moon nights N2.
The response bodies are built from the same points as S1: a refresh gives the S1 verdicts.
"""

from __future__ import annotations

import io
import json
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
import time_machine
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.models import SourceStatus
from apps.sky.models import ForecastRecord, ForecastSnapshot
from apps.sky.services import record_forecasts
from tests.conftest import FORECAST_NOW
from tests.sky_factories import (
    OPEN_METEO_BASE,
    OPEN_METEO_PATH,
    SEVENTIMER_BASE,
    SEVENTIMER_PATH,
    make_n2,
    make_record,
    make_s1,
    make_snapshot,
    om_payload,
    om_point,
    s1_open_meteo_payload,
    s1_seventimer_payload,
    utc,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_sleep"),
]

THURSDAY = date(2026, 11, 26)  # FORECAST_NOW; its evening has not started yet
FRIDAY = date(2026, 11, 27)
SATURDAY = date(2026, 11, 28)
WINDOW = (utc(2026, 11, 27, 19), utc(2026, 11, 27, 22))
JSON_HEADERS = {
    "open-meteo": {"Content-Type": "application/json; charset=utf-8"},
    "7timer": {"Content-Type": "text/html; charset=UTF-8"},
}
COMMANDS = {"open-meteo": "refresh_openmeteo", "7timer": "refresh_7timer"}


class Sources:
    """Both mocked sources and a runner of one command at a given moment."""

    def __init__(self, router) -> None:
        self.routes = {
            "open-meteo": router.get(f"{OPEN_METEO_BASE}{OPEN_METEO_PATH}"),
            "7timer": router.get(f"{SEVENTIMER_BASE}{SEVENTIMER_PATH}"),
        }

    def reply(self, source: str, payload: dict[str, Any]) -> None:
        self.routes[source].mock(
            return_value=httpx.Response(
                200, content=json.dumps(payload), headers=JSON_HEADERS[source]
            )
        )

    def run(self, source: str, now: datetime) -> str:
        out = io.StringIO()
        with time_machine.travel(now, tick=False):
            call_command(COMMANDS[source], stdout=out)
        return out.getvalue()


@pytest.fixture
def sources(forecast_mock) -> Sources:
    return Sources(forecast_mock)


def record(night: date) -> ForecastRecord:
    return ForecastRecord.objects.get(night=night)


def values(row: ForecastRecord) -> dict[str, Any]:
    return {f.name: getattr(row, f.name) for f in ForecastRecord._meta.concrete_fields}


def plain(reasons: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reasons without the optional `other_*` keys, which must be empty (None or absent)."""
    for item in reasons:
        assert item.get("other_cloud") is None, item
        assert item.get("other_source") is None, item
    return [{k: v for k, v in item.items() if not k.startswith("other_")} for item in reasons]


def latest_fetch(source: str) -> datetime:
    return ForecastSnapshot.objects.filter(source=source).order_by("-fetched_at").first().fetched_at


# --- AC-49: what is written ---------------------------------------------------------------------


@pytest.mark.parametrize("source", ["open-meteo", "7timer"])
def test_refresh_over_s1_writes_the_archive_of_the_three_nights(sources, source):
    make_s1()
    make_n2()
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.reply("7timer", s1_seventimer_payload())

    sources.run(source, FORECAST_NOW)

    assert list(ForecastRecord.objects.order_by("night").values_list("night", flat=True)) == [
        THURSDAY,
        FRIDAY,
        SATURDAY,
    ]
    friday = record(FRIDAY)
    assert friday.verdict == "go"
    assert plain(friday.reasons) == [{"code": "clear", "cloud": 15, "wind": None, "source": None}]
    assert (friday.cloud_open_meteo, friday.cloud_seventimer) == (15, 13)
    assert (friday.seeing, friday.transparency) == (4, 3)
    assert friday.wind_max == Decimal("3.5")
    assert friday.precipitation is False
    assert friday.moon_note == "moon_bright"
    assert (friday.window_start, friday.window_end) == WINDOW
    assert friday.computed_at == FORECAST_NOW
    assert friday.open_meteo_fetched_at == latest_fetch("open-meteo")
    assert friday.seventimer_fetched_at == latest_fetch("7timer")


def test_refresh_archives_the_other_source_when_the_cloud_bands_disagree(sources):
    """Critique fix F3 (AC-13): Open-Meteo 60 % (partly), 7Timer 13 % (clear) on Friday."""
    make_s1()
    sources.reply("open-meteo", s1_open_meteo_payload({FRIDAY: 60}))

    sources.run("open-meteo", FORECAST_NOW)

    friday = record(FRIDAY)
    assert friday.verdict == "maybe"
    assert friday.reasons == [
        {
            "code": "partly_cloudy",
            "cloud": 60,
            "wind": None,
            "source": "Open-Meteo",
            "other_cloud": 13,
            "other_source": "7Timer",
        }
    ]
    assert (friday.cloud_open_meteo, friday.cloud_seventimer) == (60, 13)


def test_refresh_archives_no_other_source_when_both_sources_are_in_one_band(sources):
    make_s1()
    sources.reply("open-meteo", s1_open_meteo_payload({FRIDAY: 40}))
    sources.reply("7timer", s1_seventimer_payload({FRIDAY: 4}))  # code 4 = 38 %: partly, like 40 %

    sources.run("open-meteo", FORECAST_NOW)
    sources.run("7timer", FORECAST_NOW + timedelta(minutes=10))

    (reason,) = [r for r in record(FRIDAY).reasons if r["code"] == "partly_cloudy"]
    assert (reason["cloud"], reason["source"]) == (40, "Open-Meteo")
    assert reason.get("other_cloud") is None
    assert reason.get("other_source") is None


def test_refresh_over_s1_saturday_no_go_is_archived_with_its_reason_and_no_moon_note(sources):
    make_s1()
    make_n2()
    sources.reply("open-meteo", s1_open_meteo_payload())

    sources.run("open-meteo", FORECAST_NOW)

    saturday = record(SATURDAY)
    assert saturday.verdict == "no_go"
    # 85 % and 75 % are both "cloudy": the bands agree, so the other source is not named
    assert plain(saturday.reasons) == [
        {"code": "cloudy", "cloud": 85, "wind": None, "source": "Open-Meteo"}
    ]
    assert (saturday.cloud_open_meteo, saturday.cloud_seventimer) == (85, 75)
    assert (saturday.seeing, saturday.transparency) == (5, 5)
    assert saturday.wind_max == Decimal("5.0")
    assert saturday.precipitation is False
    assert saturday.moon_note == ""
    assert saturday.window_start == utc(2026, 11, 28, 19)
    assert saturday.window_end == utc(2026, 11, 28, 22)


def test_refresh_over_s1_without_sky_nights_archives_with_an_empty_moon_note(sources):
    make_s1()
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.run("open-meteo", FORECAST_NOW)
    assert [r.moon_note for r in ForecastRecord.objects.order_by("night")] == ["", "", ""]


@pytest.mark.parametrize(
    ("moon", "expected"),
    [
        ({"moon_illumination": 40}, "moon_up"),
        ({"moon_illumination": 50}, "moon_bright"),
        (
            {"moonrise": utc(2026, 11, 27, 23, 30), "moonset": None, "moon_up_at_start": False},
            "moon_absent",
        ),
    ],
    ids=["dim-moon-up", "50-percent-bright", "moon-rises-after-the-window"],
)
def test_refresh_archives_the_moon_note_code_of_the_night(sources, moon, expected):
    from tests.sky_factories import make_night

    make_s1()
    fields = {
        "moonrise": utc(2026, 11, 27, 15),
        "moonset": utc(2026, 11, 28, 4),
        "moon_up_at_start": False,
        "moon_illumination": 80,
        **moon,
    }
    make_night(FRIDAY, **fields)
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.run("open-meteo", FORECAST_NOW)
    assert record(FRIDAY).moon_note == expected


def test_record_forecasts_returns_the_number_of_written_records_and_is_idempotent():
    make_s1()
    now = FORECAST_NOW
    assert record_forecasts(now) == 3
    assert record_forecasts(now + timedelta(hours=1)) == 3
    assert ForecastRecord.objects.count() == 3
    assert record(FRIDAY).computed_at == now + timedelta(hours=1)


def test_record_forecasts_without_any_snapshot_writes_nothing():
    make_s1(empty=True)
    assert record_forecasts(FORECAST_NOW) == 0
    assert ForecastRecord.objects.count() == 0


# --- AC-50: updated until the window starts, then frozen -----------------------------------------

CHANGES = {
    "open-meteo": {
        "field": "cloud_open_meteo",
        "payload": lambda value: s1_open_meteo_payload({FRIDAY: value, SATURDAY: value}),
        "values": (40, 60),
    },
    "7timer": {
        "field": "cloud_seventimer",
        "payload": lambda value: s1_seventimer_payload({FRIDAY: value, SATURDAY: value}),
        "values": (4, 6),  # codes: 38 and 63 percent
    },
}
PERCENT = {4: 38, 6: 63}


@pytest.mark.parametrize("source", ["open-meteo", "7timer"])
def test_refresh_updates_the_record_until_the_window_starts_and_then_freezes_it(sources, source):
    spec = CHANGES[source]
    make_s1()
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.reply("7timer", s1_seventimer_payload())
    sources.run(source, FORECAST_NOW)  # the first archive
    first_value = getattr(record(FRIDAY), spec["field"])

    # 18:59Z: one minute before the window of Friday: the record follows the new forecast
    before_start = utc(2026, 11, 27, 18, 59)
    code_a, code_b = spec["values"]
    sources.reply(source, spec["payload"](code_a))
    sources.run(source, before_start)

    friday = record(FRIDAY)
    expected_a = PERCENT.get(code_a, code_a) if source == "7timer" else code_a
    assert ForecastRecord.objects.filter(night=FRIDAY).count() == 1
    assert getattr(friday, spec["field"]) == expected_a != first_value
    assert friday.computed_at == before_start
    friday_after_update = values(friday)

    # 19:00Z: the window of Friday has started: Friday is frozen, Saturday still follows
    at_start = utc(2026, 11, 27, 19, 0)
    sources.reply(source, spec["payload"](code_b))
    sources.run(source, at_start)

    assert values(record(FRIDAY)) == friday_after_update
    saturday = record(SATURDAY)
    expected_b = PERCENT.get(code_b, code_b) if source == "7timer" else code_b
    assert getattr(saturday, spec["field"]) == expected_b
    assert saturday.computed_at == at_start

    # later in the evening: still frozen
    sources.run(source, utc(2026, 11, 27, 22, 30))
    assert values(record(FRIDAY)) == friday_after_update
    assert ForecastRecord.objects.count() == 3


def test_refresh_after_the_window_of_a_night_keeps_the_record_of_that_night(sources):
    make_s1()
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.run("open-meteo", FORECAST_NOW)
    before = values(record(FRIDAY))
    sources.reply("open-meteo", s1_open_meteo_payload({FRIDAY: 90}))
    sources.run("open-meteo", utc(2026, 11, 28, 0))
    assert values(record(FRIDAY)) == before


# --- AC-51: what is not written ------------------------------------------------------------------


def _uncovering_open_meteo_payload() -> dict[str, Any]:
    """A plausible Open-Meteo answer (points from now on) that does not reach the windows.

    It ends at 18:00Z, before Thursday's evening window (19:00Z) and the later ones.
    """
    return om_payload(om_point(utc(2026, 11, 26, hour), 10) for hour in range(11, 19))


def test_refresh_with_no_data_for_the_window_writes_no_record(sources):
    make_s1(empty=True)
    sources.reply("open-meteo", _uncovering_open_meteo_payload())
    sources.run("open-meteo", FORECAST_NOW)
    assert ForecastSnapshot.objects.filter(source="open-meteo").count() == 1
    assert ForecastRecord.objects.count() == 0


def test_refresh_with_no_data_later_keeps_the_existing_record_unchanged(sources):
    make_s1(empty=True)
    existing = make_record(FRIDAY, verdict="maybe", cloud_open_meteo=44)
    before = values(existing)
    sources.reply("open-meteo", _uncovering_open_meteo_payload())

    sources.run("open-meteo", FORECAST_NOW)

    assert ForecastRecord.objects.count() == 1
    assert values(record(FRIDAY)) == before


def test_refresh_for_a_day_without_a_session_archives_its_evening_too(sources):
    """R3 (owner, 2026-12-07): every night is kept, judged in the observatory's evening hours."""
    make_s1(nosat=True)  # the observatory is open on Fridays only
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.run("open-meteo", FORECAST_NOW)
    assert list(ForecastRecord.objects.order_by("night").values_list("night", flat=True)) == [
        THURSDAY,
        FRIDAY,
        SATURDAY,
    ]
    saturday = record(SATURDAY)
    assert (saturday.window_start, saturday.window_end) == (
        utc(2026, 11, 28, 19),
        utc(2026, 11, 28, 22),
    )


def test_cleanup_of_old_snapshots_does_not_delete_forecast_records(sources):
    make_s1()
    old_snapshot = make_snapshot(
        "open-meteo", FORECAST_NOW - timedelta(days=8), [om_point(utc(2026, 11, 10, 12), 10)]
    )
    old_record = make_record(date(2026, 11, 13))
    sources.reply("open-meteo", s1_open_meteo_payload())

    sources.run("open-meteo", FORECAST_NOW)

    assert not ForecastSnapshot.objects.filter(pk=old_snapshot.pk).exists()
    assert ForecastRecord.objects.filter(pk=old_record.pk).exists()
    assert ForecastRecord.objects.count() == 4


def test_failed_refresh_leaves_the_archive_as_it_was(sources):
    make_s1()
    existing = make_record(FRIDAY)
    before = values(existing)
    sources.routes["open-meteo"].mock(return_value=httpx.Response(503))
    with time_machine.travel(FORECAST_NOW, tick=False), pytest.raises(CommandError):
        call_command("refresh_openmeteo", stdout=io.StringIO())
    assert values(record(FRIDAY)) == before
    assert ForecastRecord.objects.count() == 1


# --- AC-52: a failing archive does not break the forecast ----------------------------------------


@pytest.mark.parametrize("source", ["open-meteo", "7timer"])
def test_refresh_when_the_archive_fails_keeps_the_snapshot_and_the_success_status(
    sources, monkeypatch, caplog, source
):
    make_s1(empty=True)
    sources.reply("open-meteo", s1_open_meteo_payload())
    sources.reply("7timer", s1_seventimer_payload())

    def broken(now):
        raise RuntimeError("archive disk is full")

    monkeypatch.setattr("apps.sky.services.record_forecasts", broken)
    caplog.set_level(logging.WARNING)

    with time_machine.travel(FORECAST_NOW, tick=False), pytest.raises(CommandError):
        call_command(COMMANDS[source], stdout=io.StringIO())

    assert ForecastSnapshot.objects.filter(source=source).count() == 1
    assert ForecastSnapshot.objects.get(source=source).points.count() > 0
    status = SourceStatus.objects.get(source=source)
    assert status.consecutive_failures == 0
    assert status.last_success_at == FORECAST_NOW
    assert status.last_error == ""
    assert ForecastRecord.objects.count() == 0
    assert "archive disk is full" in caplog.text
    assert any(r.levelno == logging.WARNING for r in caplog.records)
