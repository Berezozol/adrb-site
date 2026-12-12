"""Commands `refresh_7timer` and `refresh_openmeteo` (spec stage-4, 6.5; AC-16 .. AC-20).

The sources are mocked with `respx` on the recorded fixtures; time is frozen at the day of the
recording (README.md of the fixture directories: 2026-11-21 about 23:51 UTC). Retries must not
wait (`no_sleep`).
"""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
from datetime import timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
import time_machine
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core.models import SiteSettings, SourceStatus
from apps.sky.models import ForecastPoint, ForecastSnapshot
from tests.conftest import FORECAST_NOW
from tests.sky_factories import (
    OPEN_METEO_BASE,
    OPEN_METEO_PATH,
    SEVENTIMER_BASE,
    SEVENTIMER_PATH,
    load_json,
    make_s1,
    make_snapshot,
    om_point,
    utc,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_sleep"),
]

T0 = utc(2026, 11, 21, 23, 51)  # the moment of the recording
HOUR = timedelta(hours=1)

SOURCES: dict[str, dict[str, Any]] = {
    "7timer": {
        "command": "refresh_7timer",
        "base": SEVENTIMER_BASE,
        "path": SEVENTIMER_PATH,
        "dir": "7timer",
        "fixture": "astro_kalemegdan.json",
        "headers": {"Content-Type": "text/html; charset=UTF-8"},
        "interval": timedelta(hours=3),
        "points": 24,
        "issued_at": utc(2026, 11, 21, 18),
        "issued_label": "2026-11-21T18:00Z",
        "parse": "apps.sky.sources.seventimer.parse_astro",
        "broken": "synthetic_empty_dataseries.json",
        "lat_key": "lat",
        "lon_key": "lon",
    },
    "open-meteo": {
        "command": "refresh_openmeteo",
        "base": OPEN_METEO_BASE,
        "path": OPEN_METEO_PATH,
        "dir": "open_meteo",
        "fixture": "forecast_kalemegdan.json",
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "interval": timedelta(hours=1),
        "points": 72,
        "issued_at": None,
        "issued_label": "-",
        "parse": "apps.sky.sources.open_meteo.parse_forecast",
        "broken": "synthetic_length_mismatch.json",
        "lat_key": "latitude",
        "lon_key": "longitude",
    },
}


@pytest.fixture(params=list(SOURCES))
def src(request) -> str:
    return request.param


class Harness:
    """A mocked source plus a runner of its command at a given moment."""

    def __init__(self, key: str, router) -> None:
        self.key = key
        self.spec = SOURCES[key]
        self.route = router.get(f"{self.spec['base']}{self.spec['path']}")
        self.reply_ok()

    def body(self) -> dict[str, Any]:
        return load_json(self.spec["dir"], self.spec["fixture"])

    def reply_ok(self, payload: dict[str, Any] | None = None) -> None:
        content = json.dumps(self.body() if payload is None else payload)
        self.route.mock(
            return_value=httpx.Response(200, content=content, headers=self.spec["headers"])
        )

    def reply(self, *responses: httpx.Response | Exception) -> None:
        self.route.mock(side_effect=list(responses))

    def run(self, now=T0) -> str:
        out = io.StringIO()
        with time_machine.travel(now, tick=False):
            call_command(self.spec["command"], stdout=out)
        return out.getvalue()

    def fail(self, now) -> CommandError:
        with time_machine.travel(now, tick=False), pytest.raises(CommandError) as caught:
            call_command(self.spec["command"], stdout=io.StringIO())
        return caught.value

    def snapshots(self):
        return ForecastSnapshot.objects.filter(source=self.key)

    def status(self) -> SourceStatus:
        return SourceStatus.objects.get(source=self.key)


@pytest.fixture
def harness(forecast_mock, src) -> Harness:
    return Harness(src, forecast_mock)


# --- AC-16 / AC-17: the successful run ---------------------------------------------------------


def test_refresh_success_creates_one_snapshot_with_raw_body_and_issue_time(harness):
    harness.run()
    snapshot = harness.snapshots().get()
    assert snapshot.raw == harness.body()
    assert snapshot.issued_at == harness.spec["issued_at"]
    assert snapshot.fetched_at == T0
    assert re.fullmatch(r"[0-9a-f]{64}", snapshot.content_hash)
    assert ForecastSnapshot.objects.count() == 1


def test_refresh_success_stores_one_point_per_source_element(harness):
    harness.run()
    snapshot = harness.snapshots().get()
    assert snapshot.points.count() == harness.spec["points"]
    times = list(snapshot.points.values_list("time", flat=True))
    assert times == sorted(set(times))


def test_refresh_7timer_success_stores_points_by_ac5(forecast_mock):
    harness = Harness("7timer", forecast_mock)
    harness.run()
    first, *_, last = harness.snapshots().get().points.all()
    assert first.time == utc(2026, 11, 21, 21)
    assert (first.cloud_cover, first.seeing, first.transparency) == (3, 5, 2)
    assert first.wind_speed == Decimal("0.3")
    assert first.precipitation_type == "none"
    assert (first.cloud_low, first.cloud_mid, first.cloud_high, first.precipitation_mm) == (
        None,
        None,
        None,
        None,
    )
    assert last.time == utc(2026, 11, 24, 18)


def test_refresh_openmeteo_success_stores_points_by_ac7(forecast_mock):
    harness = Harness("open-meteo", forecast_mock)
    harness.run()
    first, *_, last = harness.snapshots().get().points.all()
    assert first.time == utc(2026, 11, 21, 0)
    assert last.time == utc(2026, 11, 23, 23)
    assert first.wind_speed == Decimal("2.9")
    assert first.precipitation_mm == Decimal("0.0")
    assert (first.seeing, first.transparency, first.precipitation_type) == (None, None, "")
    assert harness.snapshots().get().issued_at is None


def test_refresh_success_records_status_with_expected_interval(harness):
    harness.run()
    status = harness.status()
    assert status.last_success_at == T0
    assert status.last_attempt_at == T0
    assert status.expected_interval == harness.spec["interval"]
    assert status.consecutive_failures == 0
    assert status.last_error_at is None
    assert status.last_error == ""
    assert SourceStatus.objects.count() == 1


def test_refresh_success_prints_one_summary_line(harness):
    output = harness.run()
    snapshot = harness.snapshots().get()
    assert output.splitlines() == [
        f"{harness.key}: {harness.spec['points']} points, "
        f"issued {harness.spec['issued_label']}, snapshot {snapshot.pk} (new)"
    ]


def test_refresh_success_makes_exactly_one_request_without_exception(harness):
    harness.run()
    assert harness.route.call_count == 1


def test_refresh_uses_the_coordinates_of_site_settings(harness):
    settings_row = SiteSettings.load()
    settings_row.observatory_lat = Decimal("45.1234")
    settings_row.observatory_lon = Decimal("19.6543")
    settings_row.save()
    harness.run()
    params = harness.route.calls.last.request.url.params
    assert (params[harness.spec["lat_key"]], params[harness.spec["lon_key"]]) == (
        "45.1234",
        "19.6543",
    )


def test_refresh_does_not_touch_the_other_source(forecast_mock):
    Harness("7timer", forecast_mock).run()
    assert not SourceStatus.objects.filter(source="open-meteo").exists()
    assert not ForecastSnapshot.objects.filter(source="open-meteo").exists()


def changed_payload(harness: Harness) -> dict[str, Any]:
    """The recorded body with one value of one point changed."""
    payload = harness.body()
    if harness.key == "7timer":
        payload["dataseries"][3]["cloudcover"] = 7
    else:
        payload["hourly"]["cloud_cover"][5] = 99
    return payload


# --- AC-18: a failing source -------------------------------------------------------------------


@pytest.fixture
def with_snapshot(harness) -> Harness:
    """One successful run at T0; the failures below happen an hour later."""
    harness.run(T0)
    return harness


def _state() -> tuple[int, int, list]:
    return (
        ForecastSnapshot.objects.count(),
        ForecastPoint.objects.count(),
        list(ForecastSnapshot.objects.values_list("pk", "fetched_at", "content_hash")),
    )


FAILURES = [
    ("503-three-times", "SourceUnavailable", "503", 3),
    ("429", "SourceRateLimited", "429", 1),
    ("format-error", "SourceFormatError", None, 1),
    ("unexpected-exception", "RuntimeError", "boom", 1),
]


@pytest.mark.parametrize(
    ("kind", "error_class", "mention", "requests"),
    FAILURES,
    ids=[f[0] for f in FAILURES],
)
def test_refresh_failure_with_existing_snapshot_keeps_cache_and_records_error(
    with_snapshot, monkeypatch, kind, error_class, mention, requests
):
    harness = with_snapshot
    before = _state()
    status_before = harness.status()
    calls_before = harness.route.call_count
    if kind == "503-three-times":
        harness.route.mock(return_value=httpx.Response(503))
    elif kind == "429":
        harness.route.mock(return_value=httpx.Response(429, headers={"Retry-After": "60"}))
    elif kind == "format-error":
        harness.reply_ok(load_json(harness.spec["dir"], harness.spec["broken"]))
    else:

        def boom(*args: Any, **kwargs: Any) -> None:
            raise RuntimeError("boom")

        monkeypatch.setattr(harness.spec["parse"], boom)

    error = harness.fail(T0 + HOUR)

    assert isinstance(error, CommandError)
    assert harness.route.call_count - calls_before == requests
    assert _state() == before
    status = harness.status()
    assert status.last_error_at == T0 + HOUR
    assert status.last_attempt_at == T0 + HOUR
    assert status.last_error.startswith(f"{error_class}:")
    if mention:
        assert mention in status.last_error
    assert status.consecutive_failures == status_before.consecutive_failures + 1
    assert status.last_success_at == status_before.last_success_at == T0


def test_refresh_failure_without_snapshot_creates_nothing_and_counts_the_failure(harness):
    harness.route.mock(return_value=httpx.Response(503))
    harness.fail(T0)
    assert ForecastSnapshot.objects.count() == 0
    assert ForecastPoint.objects.count() == 0
    status = harness.status()
    assert status.consecutive_failures == 1
    assert status.last_success_at is None
    assert status.last_error_at == T0
    assert "503" in status.last_error


def test_refresh_failures_in_a_row_increase_the_counter_and_success_resets_it(harness):
    harness.route.mock(return_value=httpx.Response(503))
    harness.fail(T0)
    harness.fail(T0 + HOUR)
    assert harness.status().consecutive_failures == 2
    harness.reply_ok()
    harness.run(T0 + 2 * HOUR)
    status = harness.status()
    assert status.consecutive_failures == 0
    assert status.last_success_at == T0 + 2 * HOUR
    assert status.last_error_at == T0 + HOUR  # the history of the last error stays


def test_refresh_failure_while_recording_success_rolls_back_the_new_snapshot(
    with_snapshot, monkeypatch
):
    """Snapshot, cleanup and the success record are one transaction."""
    harness = with_snapshot
    before = _state()
    harness.reply_ok(changed_payload(harness))

    def broken(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("disk full")

    monkeypatch.setattr(SourceStatus, "record_success", classmethod(broken))
    harness.fail(T0 + HOUR)
    assert _state() == before
    assert "disk full" in harness.status().last_error


def test_refresh_failure_of_one_source_does_not_change_the_other(forecast_mock):
    seven = Harness("7timer", forecast_mock)
    meteo = Harness("open-meteo", forecast_mock)
    meteo.run(T0)
    seven.route.mock(return_value=httpx.Response(503))
    seven.fail(T0 + HOUR)
    status = SourceStatus.objects.get(source="open-meteo")
    assert (status.consecutive_failures, status.last_error_at) == (0, None)
    assert ForecastSnapshot.objects.filter(source="open-meteo").count() == 1


# --- AC-19: idempotency ------------------------------------------------------------------------


def test_refresh_same_response_twice_keeps_one_snapshot_and_moves_fetched_at(harness):
    harness.run(T0)
    first = harness.snapshots().get()
    point_ids = list(first.points.values_list("pk", flat=True))
    output = harness.run(T0 + HOUR)
    second = harness.snapshots().get()
    assert second.pk == first.pk
    assert second.fetched_at == T0 + HOUR
    assert list(second.points.values_list("pk", flat=True)) == point_ids
    assert output.splitlines() == [
        f"{harness.key}: {harness.spec['points']} points, "
        f"issued {harness.spec['issued_label']}, snapshot {first.pk} (confirmed)"
    ]
    status = harness.status()
    assert status.last_success_at == T0 + HOUR
    assert ForecastSnapshot.objects.count() == 1


def test_refresh_response_with_one_changed_value_creates_a_second_snapshot(harness):
    harness.run(T0)
    harness.reply_ok(changed_payload(harness))
    output = harness.run(T0 + HOUR)
    assert harness.snapshots().count() == 2
    newest = harness.snapshots().first()
    assert newest.fetched_at == T0 + HOUR
    assert newest.points.count() == harness.spec["points"]
    assert output.rstrip().endswith("(new)")
    assert ForecastPoint.objects.count() == 2 * harness.spec["points"]


def test_refresh_openmeteo_changed_generation_time_only_is_still_a_duplicate(forecast_mock):
    harness = Harness("open-meteo", forecast_mock)
    harness.run(T0)
    payload = harness.body()
    payload["generationtime_ms"] = payload["generationtime_ms"] + 1.5
    harness.reply_ok(payload)
    output = harness.run(T0 + HOUR)
    assert harness.snapshots().count() == 1
    assert output.rstrip().endswith("(confirmed)")


def test_refresh_confirmation_compares_with_the_latest_snapshot_of_the_source_only(harness):
    harness.run(T0)
    changed = harness.body()
    if harness.key == "7timer":
        changed["dataseries"][0]["seeing"] = 1
    else:
        changed["hourly"]["wind_speed_10m"][0] = 9.9
    harness.reply_ok(changed)
    harness.run(T0 + HOUR)
    harness.reply_ok()  # back to the first content: it is not the latest one, so a new snapshot
    harness.run(T0 + 2 * HOUR)
    assert harness.snapshots().count() == 3


# --- AC-20: retention --------------------------------------------------------------------------


def _old_snapshot(source: str, age: timedelta, now=T0 + HOUR):
    snapshot = make_snapshot(source, now - age, [om_point(utc(2026, 11, 10, 12), 10)])
    return snapshot


def test_refresh_success_deletes_snapshots_older_than_seven_days_with_their_points(harness):
    now = T0 + HOUR
    old = _old_snapshot(harness.key, timedelta(days=7, minutes=1), now)
    edge = _old_snapshot(harness.key, timedelta(days=7), now)
    harness.run(now)
    remaining = set(harness.snapshots().values_list("pk", flat=True))
    assert old.pk not in remaining
    assert edge.pk in remaining
    assert len(remaining) == 2  # the edge snapshot and the new one
    assert not ForecastPoint.objects.filter(snapshot_id=old.pk).exists()
    assert ForecastPoint.objects.filter(snapshot_id=edge.pk).count() == 1


def test_refresh_success_leaves_old_snapshots_of_the_other_source(harness):
    other = "open-meteo" if harness.key == "7timer" else "7timer"
    now = T0 + HOUR
    foreign = _old_snapshot(other, timedelta(days=30), now)
    harness.run(now)
    assert ForecastSnapshot.objects.filter(pk=foreign.pk).exists()
    assert ForecastPoint.objects.filter(snapshot_id=foreign.pk).count() == 1


def test_refresh_failure_deletes_nothing(harness):
    now = T0 + HOUR
    old = _old_snapshot(harness.key, timedelta(days=8), now)
    harness.route.mock(return_value=httpx.Response(503))
    harness.fail(now)
    assert ForecastSnapshot.objects.filter(pk=old.pk).exists()
    assert ForecastPoint.objects.filter(snapshot_id=old.pk).count() == 1


def test_refresh_confirmed_run_also_applies_the_retention(harness):
    harness.run(T0)
    now = T0 + HOUR
    stale_copy = _old_snapshot(harness.key, timedelta(days=9), now)
    output = harness.run(now)
    assert output.rstrip().endswith("(confirmed)")
    assert not ForecastSnapshot.objects.filter(pk=stale_copy.pk).exists()


# --- implausible responses must not replace the cache (spec 6.4.3, review of stage 4) ----------


def _empty_payload(harness: Harness) -> dict[str, Any]:
    """A body of the right shape that carries no usable point."""
    if harness.key == "open-meteo":
        return load_json("open_meteo", "synthetic_empty_hourly.json")
    payload = harness.body()
    payload["dataseries"] = [{"timepoint": "n/a"}]  # no element with an integer timepoint
    return payload


@pytest.mark.parametrize("kind", ["empty", "old-recording-replayed"])
def test_refresh_response_without_usable_points_over_s1_keeps_cache_and_records_error(
    harness, freeze_forecast_now, kind
):
    make_s1()
    before = _state()
    if kind == "empty":
        harness.reply_ok(_empty_payload(harness))
    # "old-recording-replayed": the recorded body (2026-11-21) arrives on 2026-11-26
    error = harness.fail(FORECAST_NOW)
    assert isinstance(error, CommandError)
    assert _state() == before
    status = harness.status()
    assert status.consecutive_failures == 1
    assert status.last_success_at is None
    assert status.last_error.startswith("SourceFormatError:")
    assert status.last_error_at == FORECAST_NOW


# --- base addresses are validated at start-up (review L2) --------------------------------------


def _django_setup(**env: str) -> subprocess.CompletedProcess[str]:
    full = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test", **env}
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        env=full,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.mark.parametrize("variable", ["SEVENTIMER_BASE_URL", "OPEN_METEO_BASE_URL"])
@pytest.mark.parametrize(
    "value",
    [
        "ftp://www.7timer.info",
        "https://user:pass@www.7timer.info",
        "https://www.7timer.info/?q=1",
        "https://www.7timer.info/#top",
        "www.7timer.info",
    ],
    ids=["ftp", "userinfo", "query", "fragment", "no-scheme"],
)
def test_settings_with_invalid_source_base_url_fail_fast_with_improperly_configured(
    variable, value
):
    result = _django_setup(**{variable: value})
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr


@pytest.mark.parametrize("variable", ["SEVENTIMER_BASE_URL", "OPEN_METEO_BASE_URL"])
@pytest.mark.parametrize(
    "value",
    ["https://www.7timer.info", "http://www.7timer.info", "https://api.open-meteo.com"],
)
def test_settings_with_valid_source_base_url_load(variable, value):
    result = _django_setup(**{variable: value})
    assert result.returncode == 0, result.stderr


# --- Stage 9: a source that resolves to a non-public address (ADR 0013; AC-14) -----------------


@pytest.mark.parametrize("key", list(SOURCES))
def test_refresh_blocked_address_fails_counts_the_failure_and_keeps_the_cache(outbound_net, key):
    import respx

    spec = SOURCES[key]
    body = json.dumps(load_json(spec["dir"], spec["fixture"]))
    with respx.mock(assert_all_mocked=True) as router:
        router.get(f"{spec['base']}{spec['path']}").mock(
            return_value=httpx.Response(200, content=body, headers=spec["headers"])
        )
        with time_machine.travel(T0, tick=False):
            call_command(spec["command"], stdout=io.StringIO())
    before = _state()
    status_before = SourceStatus.objects.get(source=key)
    assert before[0] == 1

    outbound_net.resolve_to("127.0.0.1")
    with time_machine.travel(T0 + HOUR, tick=False), pytest.raises(CommandError) as caught:
        call_command(spec["command"], stdout=io.StringIO())

    assert "non-public address" in str(caught.value)
    assert len(outbound_net.resolve_calls) == 1  # no retries for a blocked address
    assert outbound_net.connect_calls == []
    assert _state() == before
    status = SourceStatus.objects.get(source=key)
    assert status.consecutive_failures == status_before.consecutive_failures + 1
    assert "non-public address" in status.last_error
    assert status.last_error_at == T0 + HOUR
    assert status.last_success_at == T0
