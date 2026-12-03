"""Pure rules of the sky page: nights, moon phase names, planet visibility, compass points.

No Skyfield, no database, no clock: everything is a function of its arguments. Times are aware
UTC datetimes; Belgrade time is ``apps.core.dates.BELGRADE``. The rules are in
docs/proposals/stage-6.md, section 6.3.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import NamedTuple, Protocol

from apps.core.dates import BELGRADE

from .windows import Window

__all__ = [
    "COMPASS_POINTS",
    "MOON_ABSENT",
    "MOON_BRIGHT",
    "MOON_BRIGHT_MIN",
    "MOON_MIN_OVERLAP_MINUTES",
    "MOON_UP",
    "NIGHT_ROLLOVER_HOUR",
    "NIGHT_START",
    "PLANETS",
    "PLANET_MIN_ALTITUDE",
    "SAMPLE_STEP",
    "SKY_FIRST_NIGHT",
    "SKY_LAST_NIGHT",
    "SUN_MAX_ALTITUDE",
    "Interval",
    "MoonNight",
    "MoonNote",
    "choose_interval",
    "compass_point",
    "illumination_percent",
    "moon_note",
    "moon_up_intervals",
    "night_date",
    "night_window",
    "overlap_minutes",
    "parse_night_date",
    "phase_name",
    "planet_period",
    "round_to_minute",
    "visibility_intervals",
]

NIGHT_START = time(12, 0)
NIGHT_ROLLOVER_HOUR = 6
PLANETS = ("mercury", "venus", "mars", "jupiter", "saturn")
PLANET_MIN_ALTITUDE = 10.0
SUN_MAX_ALTITUDE = -6.0  # informational: planets are judged between civil dusk and civil dawn
SAMPLE_STEP = timedelta(minutes=1)
MOON_MIN_OVERLAP_MINUTES = 30
MOON_BRIGHT_MIN = 50
COMPASS_POINTS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
# Bounds of the ephemeris excerpt in apps/sky/data (the last night ends before 2051-01-01).
SKY_FIRST_NIGHT = date(2025, 1, 1)
SKY_LAST_NIGHT = date(2050, 12, 30)

# Codes of the moon note shown with a forecast day.
MOON_BRIGHT = "moon_bright"
MOON_UP = "moon_up"
MOON_ABSENT = "moon_absent"

_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_PRINCIPAL_PHASES = ("new_moon", "first_quarter", "full_moon", "last_quarter")
_QUARTER_PHASES = ("waxing_crescent", "waxing_gibbous", "waning_gibbous", "waning_crescent")


# --- Night ---------------------------------------------------------------------------------


def night_window(day: date) -> Window:
    """The night of ``day``: 12:00 Belgrade of ``day`` to 12:00 of the next day, in UTC."""
    start = datetime.combine(day, NIGHT_START, BELGRADE)
    end = datetime.combine(day + timedelta(days=1), NIGHT_START, BELGRADE)
    return Window(start=start.astimezone(UTC), end=end.astimezone(UTC))


def night_date(now: datetime) -> date:
    """The night shown by default: before 06:00 Belgrade time it is still the previous night."""
    local = now.astimezone(BELGRADE)
    if local.hour < NIGHT_ROLLOVER_HOUR:
        return local.date() - timedelta(days=1)
    return local.date()


def round_to_minute(moment: datetime) -> datetime:
    """Round to the nearest minute, half up (``16:58:30`` becomes ``16:59``)."""
    return (moment + timedelta(seconds=30)).replace(second=0, microsecond=0)


# --- Moon phase ----------------------------------------------------------------------------


def phase_name(principal: str | None, elongation: float) -> str:
    """Phase code: the principal phase if it happens in the night, else the 90-degree sector."""
    if principal is not None:
        if principal not in _PRINCIPAL_PHASES:
            raise ValueError(f"unknown principal phase {principal!r}")
        return principal
    return _QUARTER_PHASES[int((elongation % 360.0) // 90.0)]


def illumination_percent(fraction: float) -> int:
    """Illuminated fraction 0..1 as whole percent, half up (``0.495`` is 50)."""
    percent = (Decimal(repr(fraction)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return max(0, min(100, int(percent)))


# --- Planet visibility ---------------------------------------------------------------------


class Interval(NamedTuple):
    """A run of consecutive samples: indices of the first and the last one (both included)."""

    first: int
    last: int

    @property
    def length(self) -> int:
        return self.last - self.first + 1


def visibility_intervals(
    times: Sequence[datetime],
    altitudes: Sequence[float],
    min_altitude: float = PLANET_MIN_ALTITUDE,
) -> list[Interval]:
    """Maximal runs of consecutive samples with altitude at or above ``min_altitude``."""
    if len(times) != len(altitudes):
        raise ValueError("times and altitudes must have the same length")
    runs: list[Interval] = []
    first: int | None = None
    for index, altitude in enumerate(altitudes):
        if altitude >= min_altitude:
            if first is None:
                first = index
        elif first is not None:
            runs.append(Interval(first, index - 1))
            first = None
    if first is not None:
        runs.append(Interval(first, len(altitudes) - 1))
    return runs


def choose_interval(intervals: Sequence[Interval]) -> Interval | None:
    """The longest run by sample count; the earliest one if several are equally long."""
    best: Interval | None = None
    for interval in intervals:
        if best is None or interval.length > best.length:
            best = interval
    return best


def planet_period(visible_from: datetime, day: date) -> str:
    """``evening`` if the planet becomes visible on the date of the night, else ``morning``."""
    return "evening" if visible_from.astimezone(BELGRADE).date() == day else "morning"


# --- Compass -------------------------------------------------------------------------------


def compass_point(azimuth: float) -> str:
    """One of eight compass points for an azimuth in degrees (north is 0, east is 90)."""
    return COMPASS_POINTS[int(((azimuth + 22.5) % 360.0) // 45.0)]


# --- The Moon during observing -------------------------------------------------------------


class MoonNight(Protocol):
    """What ``moon_note`` reads from a night: ``SkyTonight`` fits."""

    @property
    def date(self) -> date: ...
    @property
    def moon_up_at_start(self) -> bool: ...
    @property
    def moonrise(self) -> datetime | None: ...
    @property
    def moonset(self) -> datetime | None: ...
    @property
    def moon_illumination(self) -> int: ...


@dataclass(frozen=True, slots=True)
class MoonNote:
    code: str
    illumination: int


def moon_up_intervals(
    night: Window, up_at_start: bool, rise: datetime | None, set: datetime | None
) -> tuple[Window, ...]:
    """Periods of the night when the Moon is above the horizon.

    Events that do not change the state are skipped (a rise while up, a set while down).
    """
    events = sorted(
        [(moment, True) for moment in (rise,) if moment is not None]
        + [(moment, False) for moment in (set,) if moment is not None],
        key=lambda item: item[0],
    )
    intervals: list[Window] = []
    up = up_at_start
    since = night.start if up else None
    for moment, is_rise in events:
        if is_rise and not up:
            up, since = True, moment
        elif not is_rise and up and since is not None:
            intervals.append(Window(since, moment))
            up, since = False, None
    if up and since is not None:
        intervals.append(Window(since, night.end))
    clipped = [Window(max(item.start, night.start), min(item.end, night.end)) for item in intervals]
    return tuple(item for item in clipped if item.end > item.start)


def overlap_minutes(window: Window, intervals: Sequence[Window]) -> int:
    """Total overlap of ``window`` with the intervals, in whole minutes (seconds // 60)."""
    seconds = 0.0
    for item in intervals:
        start = max(window.start, item.start)
        end = min(window.end, item.end)
        if end > start:
            seconds += (end - start).total_seconds()
    return int(seconds) // 60


def moon_note(window: Window, night: MoonNight | None) -> MoonNote | None:
    """Note about the Moon for an observing window; ``None`` if the night is not calculated."""
    if night is None:
        return None
    intervals = moon_up_intervals(
        night_window(night.date), night.moon_up_at_start, night.moonrise, night.moonset
    )
    overlap = overlap_minutes(window, intervals)
    if overlap < MOON_MIN_OVERLAP_MINUTES:
        return MoonNote(MOON_ABSENT, night.moon_illumination)
    if night.moon_illumination >= MOON_BRIGHT_MIN:
        return MoonNote(MOON_BRIGHT, night.moon_illumination)
    return MoonNote(MOON_UP, night.moon_illumination)


# --- Date parameter ------------------------------------------------------------------------


def parse_night_date(
    raw: str | None, default: date, min_date: date, max_date: date
) -> tuple[date, bool]:
    """The date from the ``datum`` parameter and whether the value was invalid.

    Only ``YYYY-MM-DD`` (ASCII digits) of a real calendar date between ``min_date`` and
    ``max_date`` is accepted; anything else gives ``default`` and ``True``.
    """
    if raw is None or raw == "":
        return default, False
    if _DATE_RE.fullmatch(raw) is None:
        return default, True
    try:
        parsed = date(int(raw[0:4]), int(raw[5:7]), int(raw[8:10]))
    except ValueError:
        return default, True
    if not min_date <= parsed <= max_date:
        return default, True
    return parsed, False
