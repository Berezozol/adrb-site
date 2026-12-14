"""Sky nights for scenarios 9 and 10 (stage 6 specification, 6.3.8 and 6.8).

The values follow the set N1 (night of 2026-12-04) shifted to any date: every moment is written as
"day offset + UTC clock time" relative to the night. The numbers are synthetic - they check what
the page shows, not astronomy. Expected labels are derived here with ``zoneinfo`` (never from the
site code) so a daylight-saving change in the test date is accounted for.

The set is written out on purpose: e2e does not import from ``tests/``.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

BELGRADE = ZoneInfo("Europe/Belgrade")
SKY_FIRST_NIGHT = date(2025, 1, 1)
SKY_DAYS_AHEAD = 60
NIGHT_ROLLOVER_HOUR = 6
PLANET_BODIES = ("mercury", "venus", "mars", "jupiter", "saturn")

# (day offset from the night, hour, minute, second) in UTC.
_EVENTS = {
    "sunset": (0, 15, 58, 10),
    "civil_dusk": (0, 16, 30, 40),
    "nautical_dusk": (0, 17, 6, 20),
    "astronomical_dusk": (0, 17, 22, 40),
    "astronomical_dawn": (1, 4, 58, 0),
    "nautical_dawn": (1, 5, 30, 0),
    "civil_dawn": (1, 6, 6, 0),
    "sunrise": (1, 6, 38, 0),
    "moonrise": (0, 13, 40, 0),
    "moonset": (1, 3, 10, 0),
    "moon_transit": (0, 20, 25, 0),
}
# body -> (from, until, best time, altitude, azimuth); Mercury and Mars are not visible.
_PLANETS = {
    "venus": ((0, 16, 30, 40), (0, 17, 40, 0), (0, 16, 30, 40), "18.0", "225.0"),
    "saturn": ((0, 16, 45, 0), (0, 21, 50, 0), (0, 17, 55, 0), "32.4", "180.4"),
    "jupiter": ((0, 19, 30, 0), (1, 6, 6, 0), (1, 2, 10, 0), "64.0", "181.0"),
}
VISIBLE_ORDER = ["venus", "saturn", "jupiter"]  # by the start of visibility
INVISIBLE_ORDER = ["mercury", "mars"]
EVENING_KINDS = ["sunset", "civil_dusk", "nautical_dusk", "astronomical_dusk"]
MORNING_KINDS = ["astronomical_dawn", "nautical_dawn", "civil_dawn", "sunrise"]


def _moment(day: date, spec: tuple[int, int, int, int]) -> datetime:
    offset, hour, minute, second = spec
    return datetime.combine(day + timedelta(days=offset), time(hour, minute, second), tzinfo=UTC)


def event_moment(day: date, kind: str) -> datetime:
    """UTC moment of a Sun or Moon event of the night ``day`` (before any rounding)."""
    return _moment(day, _EVENTS[kind])


def planet_best_time(day: date, body: str) -> datetime:
    return _moment(day, _PLANETS[body][2])


def time_label(moment: datetime) -> str:
    """``HH:MM`` in Belgrade, rounded to the nearest minute (30 s and more round up)."""
    return rounded_minute(moment).astimezone(BELGRADE).strftime("%H:%M")


def rounded_minute(moment: datetime) -> datetime:
    """Round to the nearest minute, 30 s and more up (spec 6.3.2)."""
    rounded = moment.replace(second=0, microsecond=0)
    return rounded + timedelta(minutes=1) if moment.second >= 30 else rounded


def iso_utc(moment: datetime) -> str:
    """The ``data-time`` of ``sky-event``: the minute-rounded moment, ISO UTC with ``Z``."""
    return rounded_minute(moment).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def tonight_date(now: datetime | None = None) -> date:
    """The default night: before 06:00 in Belgrade it is still the night that began yesterday."""
    local = (now or datetime.now(UTC)).astimezone(BELGRADE)
    return local.date() - timedelta(days=1) if local.hour < NIGHT_ROLLOVER_HOUR else local.date()


def last_selectable_night(today: date) -> date:
    return today + timedelta(days=SKY_DAYS_AHEAD)


@dataclass(frozen=True)
class SkyDates:
    """The nights of scenario 9 relative to the tonight ``D0`` of the (frozen) clock."""

    tonight: date  # D0
    next_night: date  # D0 + 1
    after_next: date  # D0 + 2
    empty: date  # D0 + 3: no row
    past: date  # D0 - 30: row
    past_empty: date  # D0 - 31: no row


def sky_dates() -> SkyDates:
    d0 = tonight_date()
    return SkyDates(
        tonight=d0,
        next_night=d0 + timedelta(days=1),
        after_next=d0 + timedelta(days=2),
        empty=d0 + timedelta(days=3),
        past=d0 - timedelta(days=30),
        past_empty=d0 - timedelta(days=31),
    )


def make_night(day: date, **overrides):
    """A ``SkyTonight`` row with five ``SkyPlanet`` rows: the set N1 shifted to ``day``."""
    from apps.sky.models import SkyPlanet, SkyTonight

    fields = {kind: _moment(day, spec) for kind, spec in _EVENTS.items()}
    fields.update(
        latitude=Decimal("44.8233"),
        longitude=Decimal("20.4503"),
        computed_at=datetime.combine(day, time(1, 17), tzinfo=UTC),
        moon_up_at_start=False,
        moon_phase="waxing_gibbous",
        moon_phase_at=None,
        moon_illumination=78,
    )
    fields.update(overrides)
    night = SkyTonight.objects.create(date=day, **fields)
    rows = []
    for order, body in enumerate(PLANET_BODIES, start=1):
        visible = _PLANETS.get(body)
        values = dict.fromkeys(
            ("visible_from", "visible_until", "best_time", "best_altitude", "best_azimuth")
        )
        if visible is not None:
            first, last, best, altitude, azimuth = visible
            values = {
                "visible_from": _moment(day, first),
                "visible_until": _moment(day, last),
                "best_time": _moment(day, best),
                "best_altitude": Decimal(altitude),
                "best_azimuth": Decimal(azimuth),
            }
        rows.append(
            SkyPlanet(
                night=night, body=body, sort_order=order, is_visible=visible is not None, **values
            )
        )
    SkyPlanet.objects.bulk_create(rows)
    return night


# The Moon is above the horizon for the whole night and 80 % lit (scenario 10, variant A).
MOON_UP_ALL_NIGHT = {
    "moonrise": None,
    "moonset": None,
    "moon_transit": None,
    "moon_up_at_start": True,
    "moon_illumination": 80,
}
