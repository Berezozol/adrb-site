"""The "(next day)" mark of the tonight view: after the night's date a moment gets it (AC-13)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from django.utils import translation

from apps.core.dates import BELGRADE
from apps.sky import tonight
from apps.sky.models import SkyPlanet, SkyTonight

pytestmark = pytest.mark.unit

NIGHT = date(2026, 12, 4)


def _local(day: int, hour: int, minute: int) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=BELGRADE)


@pytest.mark.parametrize(
    ("lang", "moment", "expected"),
    [
        ("sr", _local(5, 4, 36), "04:36 (сутрадан)"),
        ("en", _local(5, 4, 36), "04:36 (next day)"),
        ("sr", _local(5, 0, 5), "00:05 (сутрадан)"),
        ("sr", _local(4, 23, 59), "23:59"),
        ("en", _local(4, 20, 0), "20:00"),
    ],
    ids=[
        "sr-after-midnight",
        "en-after-midnight",
        "sr-just-after-midnight",
        "sr-before",
        "en-before",
    ],
)
def test_clock_moment_relative_to_midnight_gets_the_next_day_suffix_only_after_it(
    lang, moment, expected
):
    with translation.override(lang):
        assert tonight._clock(moment, NIGHT) == expected


def _night(phase_at: datetime) -> SkyTonight:
    return SkyTonight(
        date=NIGHT,
        moon_phase="full_moon",
        moon_phase_at=phase_at,
        moon_illumination=100,
        moon_up_at_start=False,
    )


@pytest.mark.parametrize(
    ("lang", "phase_at", "tail"),
    [
        ("sr", datetime(2026, 12, 5, 3, 36, tzinfo=UTC), "у 04:36 (сутрадан)"),
        ("en", datetime(2026, 12, 5, 3, 36, tzinfo=UTC), "at 04:36 (next day)"),
        ("sr", datetime(2026, 12, 4, 18, 36, tzinfo=UTC), "у 19:36"),
        ("en", datetime(2026, 12, 4, 18, 36, tzinfo=UTC), "at 19:36"),
    ],
    ids=["sr-after", "en-after", "sr-before", "en-before"],
)
def test_moon_view_phase_at_label_marks_only_moments_after_midnight(lang, phase_at, tail):
    with translation.override(lang):
        label = tonight._moon_view(_night(phase_at)).phase_at_label
    assert label.endswith(tail)
    assert label.count("(") == tail.count("(")


@pytest.mark.parametrize(
    ("lang", "best", "expected"),
    [
        ("sr", datetime(2026, 12, 5, 3, 36, tzinfo=UTC), "64° у 04:36 (сутрадан)"),
        ("en", datetime(2026, 12, 5, 3, 36, tzinfo=UTC), "64° at 04:36 (next day)"),
        ("sr", datetime(2026, 12, 4, 18, 36, tzinfo=UTC), "64° у 19:36"),
        ("en", datetime(2026, 12, 4, 18, 36, tzinfo=UTC), "64° at 19:36"),
    ],
    ids=["sr-after", "en-after", "sr-before", "en-before"],
)
def test_planet_view_best_time_label_marks_only_moments_after_midnight(lang, best, expected):
    night = SkyTonight(date=NIGHT, civil_dusk=None, civil_dawn=None)
    planet = SkyPlanet(
        body="jupiter",
        is_visible=True,
        visible_from=datetime(2026, 12, 4, 17, 0, tzinfo=UTC),
        visible_until=datetime(2026, 12, 5, 4, 0, tzinfo=UTC),
        best_time=best,
        best_altitude=Decimal("64.0"),
        best_azimuth=Decimal("181.0"),
    )
    with translation.override(lang):
        assert tonight._planet_view(planet, night).best_time_label == expected
