"""Builders for the lunar-month tests (spec 2026-12-15, 6.4): `SkyTonight` rows, explicit values.

The 30-night set M1 starts on 2026-12-15. Its principal phases (all times UTC, winter = UTC+1):

    night 12-17  new_moon       2026-12-17 19:40  (Belgrade 20:40)
    night 12-23  first_quarter  2026-12-24 01:14  (Belgrade 02:14, the next morning)
    night 12-31  full_moon      2026-12-31 22:30  (before Belgrade midnight: already waning)
    night 01-07  last_quarter   2027-01-07 12:05  (Belgrade 13:05)

The illumination and the phase of the other nights follow the table `CYCLE` (day index from the
start of the set). The values check the display, not the astronomy.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from tests.sky_factories import make_night

START = date(2026, 12, 15)

# (phase, illumination) by index of the night in the set; principal ones are marked in PRINCIPAL.
CYCLE: list[tuple[str, int]] = [
    ("waning_crescent", 9),
    ("waning_crescent", 3),
    ("new_moon", 0),
    ("waxing_crescent", 4),
    ("waxing_crescent", 10),
    ("waxing_crescent", 17),
    ("waxing_crescent", 24),
    ("waxing_crescent", 33),
    ("first_quarter", 50),
    ("waxing_gibbous", 58),
    ("waxing_gibbous", 67),
    ("waxing_gibbous", 76),
    ("waxing_gibbous", 84),
    ("waxing_gibbous", 91),
    ("waxing_gibbous", 96),
    ("waxing_gibbous", 99),
    ("full_moon", 100),
    ("waning_gibbous", 98),
    ("waning_gibbous", 94),
    ("waning_gibbous", 88),
    ("waning_gibbous", 80),
    ("waning_gibbous", 70),
    ("waning_gibbous", 60),
    ("last_quarter", 50),
    ("waning_crescent", 40),
    ("waning_crescent", 30),
    ("waning_crescent", 20),
    ("waning_crescent", 12),
    ("waning_crescent", 6),
    ("waning_crescent", 2),
]
PRINCIPAL_PHASES = {"new_moon", "first_quarter", "full_moon", "last_quarter"}

# night date -> (phase code, moment of the principal phase in UTC)
PRINCIPAL: dict[date, tuple[str, datetime]] = {
    date(2026, 12, 17): ("new_moon", datetime(2026, 12, 17, 19, 40, tzinfo=UTC)),
    date(2026, 12, 23): ("first_quarter", datetime(2026, 12, 24, 1, 14, tzinfo=UTC)),
    date(2026, 12, 31): ("full_moon", datetime(2026, 12, 31, 22, 30, tzinfo=UTC)),
    date(2027, 1, 7): ("last_quarter", datetime(2027, 1, 7, 12, 5, tzinfo=UTC)),
}
PRINCIPAL_ILLUMINATION = {"new_moon": 0, "first_quarter": 50, "full_moon": 100, "last_quarter": 50}


def make_moon_nights(
    start: date = START,
    count: int = 30,
    *,
    principal: dict[date, tuple[str, datetime]] | None = None,
    skip: set[date] | None = None,
) -> list[Any]:
    """`count` consecutive `SkyTonight` rows from `start`, the cycle repeating after 30 nights.

    `principal` maps a night to (phase code, moment of the phase); default: the set M1. Other
    nights never carry a principal phase code (it exists only together with its moment).
    `skip` leaves some nights out.
    """
    marks = PRINCIPAL if principal is None else principal
    rows = []
    for index in range(count):
        day = start + timedelta(days=index)
        if skip and day in skip:
            continue
        if day in marks:
            phase, at = marks[day]
            illumination = PRINCIPAL_ILLUMINATION[phase]
        else:
            phase, illumination = CYCLE[(day - START).days % len(CYCLE)]
            at = None
            if phase in PRINCIPAL_PHASES:
                phase, illumination = (
                    ("waxing_crescent", 20) if phase == "new_moon" else ("waxing_gibbous", 80)
                )
        rows.append(
            make_night(day, moon_phase=phase, moon_phase_at=at, moon_illumination=illumination)
        )
    return rows
