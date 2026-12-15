"""Sky nights of the "Moon phases" scale (spec 2026-12-15, 6.4; no imports from ``tests/``).

The clock is the default moment (Thursday 10 December 2026), so the scale starts on that night and
shows 30 nights up to 2027-01-08. The rows run to 2027-01-13 so the home page finds four phases.
Principal phases (UTC): new Moon night 12-17 19:40, first quarter night 12-23 (moment 2026-12-24
01:14, the next morning in Belgrade), full Moon night 12-31 22:30, last quarter night 01-07 12:05.
"""

from datetime import UTC, date, datetime, timedelta

START = date(2026, 12, 10)  # the first night of the scale at the default moment
LAST = date(2027, 1, 8)  # the thirtieth night
ROWS_UNTIL = date(2027, 1, 13)
REFERENCE = date(2026, 12, 15)  # the day the cycle table is counted from

# (phase, illumination) by index from REFERENCE; the principal ones sit at 2, 8, 16, 23.
CYCLE = [
    ("waning_crescent", 9), ("waning_crescent", 3), ("new_moon", 0), ("waxing_crescent", 4),
    ("waxing_crescent", 10), ("waxing_crescent", 17), ("waxing_crescent", 24),
    ("waxing_crescent", 33), ("first_quarter", 50), ("waxing_gibbous", 58),
    ("waxing_gibbous", 67), ("waxing_gibbous", 76), ("waxing_gibbous", 84),
    ("waxing_gibbous", 91), ("waxing_gibbous", 96), ("waxing_gibbous", 99), ("full_moon", 100),
    ("waning_gibbous", 98), ("waning_gibbous", 94), ("waning_gibbous", 88),
    ("waning_gibbous", 80), ("waning_gibbous", 70), ("waning_gibbous", 60),
    ("last_quarter", 50), ("waning_crescent", 40), ("waning_crescent", 30),
    ("waning_crescent", 20), ("waning_crescent", 12), ("waning_crescent", 6),
    ("waning_crescent", 2),
]  # fmt: skip

# night -> (phase code, moment of the phase in UTC), in the order of time
PRINCIPAL = {
    date(2026, 12, 17): ("new_moon", datetime(2026, 12, 17, 19, 40, tzinfo=UTC)),
    date(2026, 12, 23): ("first_quarter", datetime(2026, 12, 24, 1, 14, tzinfo=UTC)),
    date(2026, 12, 31): ("full_moon", datetime(2026, 12, 31, 22, 30, tzinfo=UTC)),
    date(2027, 1, 7): ("last_quarter", datetime(2027, 1, 7, 12, 5, tzinfo=UTC)),
}
PRINCIPAL_ILLUMINATION = {"new_moon": 0, "first_quarter": 50, "full_moon": 100, "last_quarter": 50}

# Spec 6.4.1: the lit path of the first quarter (50 %, waxing) and of the 9 % waning crescent.
FIRST_QUARTER_PATH = "M50 6A44 44 0 0 1 50 94Z"


def nights() -> list[date]:
    count = (ROWS_UNTIL - START).days + 1
    return [START + timedelta(days=index) for index in range(count)]


def scale_dates() -> list[date]:
    """The thirty nights the scale shows."""
    return [START + timedelta(days=index) for index in range(30)]


def seed_moon_nights() -> None:
    from scenario_data.sky import make_night

    for day in nights():
        if day in PRINCIPAL:
            phase, at = PRINCIPAL[day]
            make_night(
                day,
                moon_phase=phase,
                moon_phase_at=at,
                moon_illumination=PRINCIPAL_ILLUMINATION[phase],
            )
        else:
            phase, illumination = CYCLE[(day - REFERENCE).days % len(CYCLE)]
            make_night(day, moon_phase=phase, moon_phase_at=None, moon_illumination=illumination)
