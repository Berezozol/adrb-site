"""`SourceStatus.is_stale` (spec stage-4, 6.3.6, AC-4): a model instance, no database."""

from datetime import timedelta

import pytest

from apps.core.models import SourceStatus
from tests.sky_factories import utc

pytestmark = pytest.mark.unit

NOW = utc(2026, 11, 26, 11)
SEVEN_TIMER = timedelta(hours=3)
OPEN_METEO = timedelta(hours=1)


def _status(interval: timedelta, age: timedelta | None) -> SourceStatus:
    return SourceStatus(
        source="x",
        expected_interval=interval,
        last_success_at=None if age is None else NOW - age,
    )


@pytest.mark.parametrize(
    ("interval", "age", "stale"),
    [
        (SEVEN_TIMER, timedelta(hours=8, minutes=59), False),
        (SEVEN_TIMER, timedelta(hours=9), False),
        (SEVEN_TIMER, timedelta(hours=9, minutes=1), True),
        (OPEN_METEO, timedelta(hours=3), False),
        (OPEN_METEO, timedelta(hours=3, minutes=1), True),
        (OPEN_METEO, timedelta(0), False),
        (SEVEN_TIMER, None, True),
        (OPEN_METEO, None, True),
    ],
    ids=[
        "7timer-8h59-fresh",
        "7timer-9h00-fresh",
        "7timer-9h01-stale",
        "open-meteo-3h00-fresh",
        "open-meteo-3h01-stale",
        "just-now-fresh",
        "7timer-never-succeeded",
        "open-meteo-never-succeeded",
    ],
)
def test_is_stale_age_against_three_intervals_returns_table_value(interval, age, stale):
    assert _status(interval, age).is_stale(NOW) is stale


def test_stale_factor_is_three():
    assert SourceStatus.STALE_FACTOR == 3


def test_is_stale_uses_the_interval_of_the_record_not_a_constant():
    assert _status(timedelta(hours=24), timedelta(hours=72)).is_stale(NOW) is False
    assert _status(timedelta(hours=24), timedelta(hours=72, minutes=1)).is_stale(NOW) is True


def test_source_status_str_is_the_source_key():
    assert str(SourceStatus(source="open-meteo")) == "open-meteo"
