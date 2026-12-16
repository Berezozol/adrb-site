"""Alert rules of `apps.core.monitoring` (stage 9 rest, AC-8, AC-10, AC-11, AC-12; spec 6.2).

`source_alerts` reads `SourceStatus`, so these tests need the database, but there is no network,
no command and no HTTP: the rules are checked on the rows themselves.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from apps.core.models import SourceStatus
from apps.core.monitoring import MONITORED_SOURCES, SourceAlert, source_alerts
from apps.mars.services import IMAGES_SOURCE
from apps.mars.services import SOURCE as MARS_SOURCE
from apps.sky.models import ForecastSnapshot
from apps.sky.tonight import SKY_SOURCE

pytestmark = [pytest.mark.unit, pytest.mark.django_db]

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
CRONTAB = Path(__file__).resolve().parents[2] / "infra" / "crontab"


def _fill(skip: tuple[str, ...] = (), **overrides: dict) -> None:
    """Fresh, healthy rows for every monitored source; `overrides[source]` replaces fields."""
    for source in MONITORED_SOURCES:
        if source in skip:
            continue
        fields = {
            "expected_interval": 3 * HOUR,
            "last_attempt_at": NOW,
            "last_success_at": NOW - HOUR,
            "consecutive_failures": 0,
        }
        fields.update(overrides.get(source, {}))
        SourceStatus.objects.create(source=source, **fields)


def _only(alerts: list[SourceAlert]) -> SourceAlert:
    assert len(alerts) == 1, alerts
    return alerts[0]


def test_source_alerts_all_sources_healthy_returns_empty_list():
    _fill()

    assert source_alerts(NOW) == []


@pytest.mark.parametrize(
    ("failures", "reasons"),
    [(0, None), (2, None), (3, ("failures",)), (4, ("failures",))],
    ids=["zero", "two-below-threshold", "three-at-threshold", "four"],
)
def test_source_alerts_consecutive_failures_threshold_is_three(failures, reasons):
    _fill(mars={"consecutive_failures": failures})

    alerts = source_alerts(NOW)

    if reasons is None:
        assert alerts == []
    else:
        alert = _only(alerts)
        assert alert.source == "mars"
        assert alert.reasons == reasons
        assert alert.consecutive_failures == failures


def test_source_alerts_threshold_constant_is_three():
    assert SourceStatus.ALERT_FAILURES == 3


@pytest.mark.parametrize(
    ("age", "reasons"),
    [
        (3 * 3 * HOUR - timedelta(seconds=1), None),
        (3 * 3 * HOUR, None),
        (3 * 3 * HOUR + timedelta(seconds=1), ("stale",)),
    ],
    ids=["just-fresh", "exactly-three-intervals", "one-second-over"],
)
def test_source_alerts_staleness_is_strictly_more_than_three_intervals(age, reasons):
    _fill(**{"open-meteo": {"expected_interval": 3 * HOUR, "last_success_at": NOW - age}})

    alerts = source_alerts(NOW)

    if reasons is None:
        assert alerts == []
    else:
        alert = _only(alerts)
        assert alert.source == "open-meteo"
        assert alert.reasons == reasons
        assert alert.last_success_at == NOW - age


def test_source_alerts_never_succeeded_is_stale_with_no_last_success():
    _fill(sky={"last_success_at": None})

    alert = _only(source_alerts(NOW))

    assert (alert.source, alert.reasons, alert.last_success_at) == ("sky", ("stale",), None)


def test_source_alerts_no_row_is_missing_and_only_missing():
    _fill(skip=("mars-images",))

    alert = _only(source_alerts(NOW))

    assert alert == SourceAlert(
        source="mars-images",
        reasons=("missing",),
        consecutive_failures=0,
        last_success_at=None,
        last_error="",
    )


def test_source_alerts_stale_and_failing_lists_reasons_in_fixed_order():
    _fill(
        mars={
            "last_success_at": NOW - timedelta(days=2),
            "consecutive_failures": 5,
            "last_error": "boom",
        }
    )

    alert = _only(source_alerts(NOW))

    assert alert.reasons == ("stale", "failures")
    assert alert.consecutive_failures == 5
    assert alert.last_error == "boom"


def test_source_alerts_follow_the_order_of_monitored_sources():
    _fill(
        sky={"consecutive_failures": 3},
        **{"7timer": {"consecutive_failures": 3}, "mars": {"consecutive_failures": 3}},
    )

    assert [a.source for a in source_alerts(NOW)] == ["7timer", "mars", "sky"]


def test_source_alerts_unknown_stale_source_gives_no_alert():
    _fill()
    SourceStatus.objects.create(
        source="old-source",
        expected_interval=HOUR,
        last_success_at=NOW - timedelta(days=30),
        consecutive_failures=9,
    )

    assert source_alerts(NOW) == []


def test_source_alerts_result_is_immutable():
    _fill(sky={"consecutive_failures": 3})

    alert = _only(source_alerts(NOW))

    with pytest.raises(AttributeError):
        alert.source = "other"  # type: ignore[misc]


# --- AC-11: the guard against renaming a source ------------------------------------------------


def test_monitored_sources_equal_the_names_the_refresh_code_writes():
    written = {*ForecastSnapshot.Source.values, MARS_SOURCE, IMAGES_SOURCE, SKY_SOURCE}

    assert set(MONITORED_SOURCES) == written
    assert len(MONITORED_SOURCES) == len(set(MONITORED_SOURCES)) == 5


def test_monitored_sources_literal_order_is_the_documented_one():
    assert MONITORED_SOURCES == ("7timer", "open-meteo", "mars", "mars-images", "sky")


# --- AC-12: the scheduler runs the check every hour --------------------------------------------


def test_crontab_runs_check_sources_at_minute_29_of_every_hour():
    lines = CRONTAB.read_text(encoding="utf-8").splitlines()

    assert "29 * * * *    python /app/manage.py check_sources" in lines
