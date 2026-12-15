"""`moon_lit_path` and `moon_waxing` (demo content spec, 6.4.1 and 6.4.2; AC-15, AC-16)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from apps.sky.models import MoonPhase
from apps.sky.moon_month import moon_lit_path, moon_waxing

pytestmark = pytest.mark.unit

FULL_DISC = "M50 6A44 44 0 0 1 50 94A44 44 0 0 1 50 6Z"


@pytest.mark.parametrize(
    ("illumination", "waxing", "expected"),
    [
        pytest.param(0, True, "", id="new-waxing"),
        pytest.param(0, False, "", id="new-waning"),
        pytest.param(100, True, FULL_DISC, id="full-waxing"),
        pytest.param(100, False, FULL_DISC, id="full-waning"),
        pytest.param(50, True, "M50 6A44 44 0 0 1 50 94Z", id="half-waxing-right"),
        pytest.param(50, False, "M50 6A44 44 0 0 0 50 94Z", id="half-waning-left"),
        pytest.param(25, True, "M50 6A44 44 0 0 1 50 94A22 44 0 0 0 50 6Z", id="crescent-waxing"),
        pytest.param(25, False, "M50 6A44 44 0 0 0 50 94A22 44 0 0 1 50 6Z", id="crescent-waning"),
        pytest.param(75, True, "M50 6A44 44 0 0 1 50 94A22 44 0 0 1 50 6Z", id="gibbous-waxing"),
        pytest.param(75, False, "M50 6A44 44 0 0 0 50 94A22 44 0 0 0 50 6Z", id="gibbous-waning"),
        pytest.param(3, True, "M50 6A44 44 0 0 1 50 94A41.36 44 0 0 0 50 6Z", id="thin-crescent"),
        # number formatting: no trailing zeros, no trailing point (derived from the rule in 6.4.1)
        pytest.param(10, True, "M50 6A44 44 0 0 1 50 94A35.2 44 0 0 0 50 6Z", id="one-decimal"),
        pytest.param(90, False, "M50 6A44 44 0 0 0 50 94A35.2 44 0 0 0 50 6Z", id="gibbous-90"),
        pytest.param(51, True, "M50 6A44 44 0 0 1 50 94A0.88 44 0 0 1 50 6Z", id="just-gibbous"),
        pytest.param(49, False, "M50 6A44 44 0 0 0 50 94A0.88 44 0 0 1 50 6Z", id="just-crescent"),
        pytest.param(99, True, "M50 6A44 44 0 0 1 50 94A43.12 44 0 0 1 50 6Z", id="nearly-full"),
    ],
)
def test_moon_lit_path_matches_the_table_letter_for_letter(illumination, waxing, expected):
    assert moon_lit_path(illumination, waxing) == expected


@pytest.mark.parametrize("illumination", [-1, 101, 1000], ids=["below-zero", "101", "1000"])
def test_moon_lit_path_outside_0_to_100_raises_value_error(illumination):
    with pytest.raises(ValueError):
        moon_lit_path(illumination, True)


# Midnight of the Belgrade date after the night: 2026-12-17 night -> 2026-12-17 23:00Z (UTC+1),
# 2026-07-15 night -> 2026-07-15 22:00Z (UTC+2).
WINTER_NIGHT = date(2026, 12, 17)
WINTER_MIDNIGHT = datetime(2026, 12, 17, 23, 0, tzinfo=UTC)
SUMMER_NIGHT = date(2026, 7, 15)
SUMMER_MIDNIGHT = datetime(2026, 7, 15, 22, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


@pytest.mark.parametrize(
    ("phase", "expected"),
    [
        (MoonPhase.WAXING_CRESCENT, True),
        (MoonPhase.FIRST_QUARTER, True),
        (MoonPhase.WAXING_GIBBOUS, True),
        (MoonPhase.WANING_GIBBOUS, False),
        (MoonPhase.LAST_QUARTER, False),
        (MoonPhase.WANING_CRESCENT, False),
    ],
    ids=lambda value: str(getattr(value, "value", value)),
)
def test_moon_waxing_by_the_phase_name_ignores_the_moment(phase, expected):
    assert moon_waxing(phase, None, WINTER_NIGHT) is expected


@pytest.mark.parametrize(
    ("phase", "night", "midnight", "shift", "expected"),
    [
        pytest.param("new_moon", WINTER_NIGHT, WINTER_MIDNIGHT, -MINUTE, True, id="new-before"),
        pytest.param("new_moon", WINTER_NIGHT, WINTER_MIDNIGHT, MINUTE * 0, True, id="new-at"),
        pytest.param("new_moon", WINTER_NIGHT, WINTER_MIDNIGHT, MINUTE, False, id="new-after"),
        pytest.param("full_moon", WINTER_NIGHT, WINTER_MIDNIGHT, -MINUTE, False, id="full-before"),
        pytest.param("full_moon", WINTER_NIGHT, WINTER_MIDNIGHT, MINUTE * 0, False, id="full-at"),
        pytest.param("full_moon", WINTER_NIGHT, WINTER_MIDNIGHT, MINUTE, True, id="full-after"),
        pytest.param("new_moon", SUMMER_NIGHT, SUMMER_MIDNIGHT, -MINUTE, True, id="new-dst-before"),
        pytest.param("new_moon", SUMMER_NIGHT, SUMMER_MIDNIGHT, MINUTE, False, id="new-dst-after"),
        pytest.param("full_moon", SUMMER_NIGHT, SUMMER_MIDNIGHT, -MINUTE, False, id="full-dst-bef"),
        pytest.param("full_moon", SUMMER_NIGHT, SUMMER_MIDNIGHT, MINUTE, True, id="full-dst-after"),
    ],
)
def test_moon_waxing_new_and_full_moon_depend_on_belgrade_midnight(
    phase, night, midnight, shift, expected
):
    assert moon_waxing(MoonPhase(phase), midnight + shift, night) is expected


@pytest.mark.parametrize("phase", ["new_moon", "full_moon"])
def test_moon_waxing_principal_phase_without_a_moment_is_waxing(phase):
    assert moon_waxing(MoonPhase(phase), None, WINTER_NIGHT) is True
