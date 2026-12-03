"""Astronomical calculations with Skyfield: the only module that imports ``skyfield`` and ``numpy``.

It is imported lazily by ``refresh_sky`` (and by tests), never by views, so web workers do not load
numpy. The ephemeris is an excerpt of JPL DE440s from ``apps/sky/data`` read from disk: nothing is
ever downloaded (``load_file``, ``timescale(builtin=True)``).

Definitions (as in the USNO tables the results are checked against): the Sun rises and sets with
its upper limb on the horizon (centre at -0.8333 degrees); the Moon with its upper limb, 34' of
refraction and the semi-diameter from the actual distance; twilights are the centre of the Sun at
-6, -12 and -18 degrees; altitudes are geometric (no refraction) at sea level (elevation 0 m).
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from django.conf import settings
from skyfield import almanac
from skyfield.api import load, load_file, wgs84
from skyfield.errors import EphemerisRangeError

from apps.core.dates import BELGRADE

from .night import (
    PLANET_MIN_ALTITUDE,
    PLANETS,
    SAMPLE_STEP,
    SKY_FIRST_NIGHT,
    SKY_LAST_NIGHT,
    choose_interval,
    illumination_percent,
    night_window,
    phase_name,
    visibility_intervals,
)

__all__ = [
    "EphemerisUnavailable",
    "NightSky",
    "Observer",
    "PlanetSky",
    "SkyEvent",
    "altaz",
    "compute_night",
    "load_ephemeris",
    "moon_elongation",
    "moon_events",
    "moon_illumination",
    "moon_phase_events",
    "moon_up",
    "planet_transit",
    "sun_events",
    "timescale",
]

logger = logging.getLogger(__name__)

# Event kinds. The twilight kinds are listed by the direction of the Sun's altitude change.
_SUN_SETTING = (
    ("sunset", None),
    ("civil_dusk", -6.0),
    ("nautical_dusk", -12.0),
    ("astronomical_dusk", -18.0),
)
_SUN_RISING = (
    ("sunrise", None),
    ("civil_dawn", -6.0),
    ("nautical_dawn", -12.0),
    ("astronomical_dawn", -18.0),
)
_PHASE_KINDS = ("new_moon", "first_quarter", "full_moon", "last_quarter")

# Same values as Skyfield uses in its rise/set code (the Moon: refraction and mean radius).
_REFRACTION_RADIANS = -34.0 / 60.0 * np.pi / 180.0
_MOON_RADIUS_M = 1_737_400.0

# Body name -> key in the ephemeris. There are no centres of Mars, Jupiter, Saturn in DE440s.
_BODIES = {
    "sun": "sun",
    "moon": "moon",
    "mercury": "mercury",
    "venus": "venus",
    "mars": "mars barycenter",
    "jupiter": "jupiter barycenter",
    "saturn": "saturn barycenter",
}


class EphemerisUnavailable(Exception):
    """The ephemeris file is missing or unreadable, or a moment is outside its coverage."""


@dataclass(frozen=True, slots=True)
class Observer:
    """A place on the Earth at sea level (elevation 0 m), degrees north and east."""

    latitude: float
    longitude: float


@dataclass(frozen=True, slots=True)
class SkyEvent:
    kind: str
    time: datetime


@dataclass(frozen=True, slots=True)
class PlanetSky:
    body: str
    sort_order: int
    is_visible: bool
    visible_from: datetime | None
    visible_until: datetime | None
    best_time: datetime | None
    best_altitude: Decimal | None
    best_azimuth: Decimal | None


@dataclass(frozen=True, slots=True)
class NightSky:
    """Result of ``compute_night``: the fields of ``SkyTonight`` (except ``computed_at``)."""

    date: date
    latitude: float
    longitude: float
    sunset: datetime | None
    civil_dusk: datetime | None
    nautical_dusk: datetime | None
    astronomical_dusk: datetime | None
    astronomical_dawn: datetime | None
    nautical_dawn: datetime | None
    civil_dawn: datetime | None
    sunrise: datetime | None
    moonrise: datetime | None
    moonset: datetime | None
    moon_transit: datetime | None
    moon_up_at_start: bool
    moon_phase: str
    moon_phase_at: datetime | None
    moon_illumination: int
    planets: tuple[PlanetSky, ...]


# --- Ephemeris and time ----------------------------------------------------------------------


@functools.cache
def _open(path: str) -> Any:
    try:
        return load_file(path)
    except Exception as exc:  # missing file, not an SPK file, unreadable
        raise EphemerisUnavailable(f"ephemeris not found: {path}") from exc


def load_ephemeris() -> Any:
    """The ephemeris named by ``SKYFIELD_EPHEMERIS_PATH``, opened once per process and path."""
    return _open(str(settings.SKYFIELD_EPHEMERIS_PATH))


load_ephemeris.cache_clear = _open.cache_clear  # type: ignore[attr-defined]


@functools.cache
def timescale() -> Any:
    """Skyfield timescale from the tables bundled with the package (no download)."""
    return load.timescale(builtin=True)


def _guarded[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Turn Skyfield's out-of-coverage error into ``EphemerisUnavailable``."""

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return function(*args, **kwargs)
        except EphemerisRangeError as exc:
            raise EphemerisUnavailable(f"moment outside the ephemeris coverage: {exc}") from exc

    return wrapper


def _check_covered(moment: datetime) -> None:
    """Supported moments: from the start of the first night to the end of the last one.

    Skyfield itself only fails much later (the excerpt is padded), so the bounds are explicit.
    """
    low = night_window(SKY_FIRST_NIGHT).start
    high = night_window(SKY_LAST_NIGHT).end
    if not low <= moment <= high:
        raise EphemerisUnavailable(
            f"moment {moment.isoformat()} is outside the ephemeris coverage "
            f"({low.isoformat()} .. {high.isoformat()})"
        )


def _time(moment: datetime) -> Any:
    if moment.tzinfo is None:
        raise ValueError("moments must be timezone-aware")
    _check_covered(moment)
    return timescale().from_datetime(moment)


def _datetime(value: Any) -> datetime:
    moment: datetime = value.utc_datetime()
    return moment.astimezone(UTC)


def _to_second(moment: datetime) -> datetime:
    """Round to the nearest second (stored times have no microseconds)."""
    return (moment + timedelta(microseconds=500_000)).replace(microsecond=0)


def _position(observer: Observer) -> Any:
    """Earth + the observer's place; this is what Skyfield's rise/set functions expect."""
    ephemeris = load_ephemeris()
    return ephemeris["earth"] + wgs84.latlon(observer.latitude, observer.longitude, 0.0)


def _body(name: str) -> Any:
    return load_ephemeris()[_BODIES[name]]


def _events_between(
    found: tuple[Any, Any], kind: str, start: datetime, end: datetime
) -> list[SkyEvent]:
    times, crossed = found
    events = []
    for moment, real in zip(times, crossed, strict=True):
        value = _to_second(_datetime(moment))
        # Skyfield may return the next event just beyond the interval; keep the interval only.
        if real and start <= value <= end:
            events.append(SkyEvent(kind, value))
    return events


# --- Events ----------------------------------------------------------------------------------


@_guarded
def sun_events(observer: Observer, start: datetime, end: datetime) -> list[SkyEvent]:
    """Sunset, sunrise and the six twilight boundaries between ``start`` and ``end``."""
    position = _position(observer)
    sun = _body("sun")
    t0, t1 = _time(start), _time(end)
    events: list[SkyEvent] = []
    for kind, horizon in _SUN_SETTING:
        found = almanac.find_settings(position, sun, t0, t1, horizon)
        events.extend(_events_between(found, kind, start, end))
    for kind, horizon in _SUN_RISING:
        found = almanac.find_risings(position, sun, t0, t1, horizon)
        events.extend(_events_between(found, kind, start, end))
    return sorted(events, key=lambda event: event.time)


@_guarded
def moon_events(observer: Observer, start: datetime, end: datetime) -> list[SkyEvent]:
    """Moonrise, moonset and the upper transit of the Moon between ``start`` and ``end``."""
    position = _position(observer)
    moon = _body("moon")
    t0, t1 = _time(start), _time(end)
    events = _events_between(almanac.find_risings(position, moon, t0, t1), "moonrise", start, end)
    events += _events_between(almanac.find_settings(position, moon, t0, t1), "moonset", start, end)
    transits = almanac.find_transits(position, moon, t0, t1)
    for moment in transits:
        value = _to_second(_datetime(moment))
        if start <= value <= end:
            events.append(SkyEvent("moon_transit", value))
    return sorted(events, key=lambda event: event.time)


@_guarded
def moon_phase_events(start: datetime, end: datetime) -> list[SkyEvent]:
    """Moments of the four principal phases of the Moon between ``start`` and ``end``."""
    function = almanac.moon_phases(load_ephemeris())
    times, phases = almanac.find_discrete(_time(start), _time(end), function)
    return [
        SkyEvent(_PHASE_KINDS[int(phase)], _to_second(_datetime(moment)))
        for moment, phase in zip(times, phases, strict=True)
    ]


@_guarded
def planet_transit(
    observer: Observer, body: str, start: datetime, end: datetime
) -> datetime | None:
    """The first upper transit of a body across the meridian in the interval, if any."""
    position = _position(observer)
    for moment in almanac.find_transits(position, _body(body), _time(start), _time(end)):
        value = _to_second(_datetime(moment))
        if start <= value <= end:
            return value
    return None


# --- Moon state ------------------------------------------------------------------------------


@_guarded
def moon_illumination(moment: datetime) -> float:
    """Illuminated fraction of the Moon's disc in percent (no rounding)."""
    fraction = almanac.fraction_illuminated(load_ephemeris(), "moon", _time(moment))
    return float(fraction) * 100.0


@_guarded
def moon_elongation(moment: datetime) -> float:
    """Moon-Sun angle along the ecliptic in degrees [0, 360): 0 new, 90 first quarter."""
    return float(almanac.moon_phase(load_ephemeris(), _time(moment)).degrees)


@_guarded
def moon_up(observer: Observer, moment: datetime) -> bool:
    """True if the upper limb of the Moon is above the horizon (34' refraction) at ``moment``."""
    apparent = _position(observer).at(_time(moment)).observe(_body("moon")).apparent()
    altitude, _azimuth, distance = apparent.altaz()
    horizon = _REFRACTION_RADIANS - _MOON_RADIUS_M / distance.m
    return bool(altitude.radians > horizon)


# --- Altitude and azimuth --------------------------------------------------------------------


def _altaz_at(observer: Observer, body: str, times: Any) -> tuple[Any, Any]:
    """Apparent altitude and azimuth (degrees, arrays) without refraction."""
    apparent = _position(observer).at(times).observe(_body(body)).apparent()
    altitude, azimuth, _distance = apparent.altaz()
    return altitude.degrees, azimuth.degrees


@_guarded
def altaz(observer: Observer, body: str, moments: Sequence[datetime]) -> list[tuple[float, float]]:
    """Altitude and azimuth in degrees of a body at the given moments (no refraction)."""
    if not moments:
        return []
    for moment in moments:
        _check_covered(moment)
    times = timescale().from_datetimes(list(moments))
    altitude, azimuth = _altaz_at(observer, body, times)
    return [
        (float(a), float(z))
        for a, z in zip(np.atleast_1d(altitude), np.atleast_1d(azimuth), strict=True)
    ]


# --- A whole night ---------------------------------------------------------------------------


def _first(events: Sequence[SkyEvent], kind: str) -> datetime | None:
    return next((event.time for event in events if event.kind == kind), None)


def _decimal(value: float) -> Decimal:
    return Decimal(str(round(float(value), 1)))


def _samples(dusk: datetime | None, dawn: datetime | None) -> tuple[list[datetime], Any]:
    """Sample moments every minute from civil dusk to civil dawn (empty if either is missing).

    One ``Time`` object serves all planets, so Skyfield computes its nutation only once.
    """
    if dusk is None or dawn is None or dawn < dusk:
        return [], None
    count = int((dawn - dusk) / SAMPLE_STEP) + 1
    moments = [dusk + index * SAMPLE_STEP for index in range(count)]
    minutes = dusk.minute + np.arange(count)
    times = timescale().utc(dusk.year, dusk.month, dusk.day, dusk.hour, minutes, dusk.second)
    return moments, times


def _planet(
    observer: Observer, body: str, order: int, moments: list[datetime], times: Any
) -> PlanetSky:
    """Visibility of one planet over the samples (rules 6.3.4 of the stage 6 specification)."""
    hidden = PlanetSky(body, order, False, None, None, None, None, None)
    if not moments:
        return hidden
    altitude, azimuth = _altaz_at(observer, body, times)
    altitudes = [float(value) for value in altitude]
    chosen = choose_interval(visibility_intervals(moments, altitudes, PLANET_MIN_ALTITUDE))
    if chosen is None:
        return hidden
    best = chosen.first + int(np.argmax(altitude[chosen.first : chosen.last + 1]))
    return PlanetSky(
        body=body,
        sort_order=order,
        is_visible=True,
        visible_from=moments[chosen.first],
        visible_until=moments[chosen.last],
        best_time=moments[best],
        best_altitude=_decimal(altitudes[best]),
        best_azimuth=_decimal(float(azimuth[best]) % 360.0) % 360,
    )


@_guarded
def compute_night(observer: Observer, day: date) -> NightSky:
    """Everything the sky page shows for the night of ``day`` (12:00 to 12:00 Belgrade time)."""
    window = night_window(day)
    sun = sun_events(observer, window.start, window.end)
    moon = moon_events(observer, window.start, window.end)
    phases = moon_phase_events(window.start, window.end)
    principal = phases[0] if phases else None
    reference = datetime.combine(day + timedelta(days=1), time(0), BELGRADE).astimezone(UTC)
    phase = phase_name(principal.kind if principal else None, moon_elongation(reference))
    illumination = illumination_percent(moon_illumination(reference) / 100.0)
    civil_dusk = _first(sun, "civil_dusk")
    civil_dawn = _first(sun, "civil_dawn")
    moments, times = _samples(civil_dusk, civil_dawn)
    planets = tuple(
        _planet(observer, body, order, moments, times)
        for order, body in enumerate(PLANETS, start=1)
    )
    return NightSky(
        date=day,
        latitude=observer.latitude,
        longitude=observer.longitude,
        sunset=_first(sun, "sunset"),
        civil_dusk=civil_dusk,
        nautical_dusk=_first(sun, "nautical_dusk"),
        astronomical_dusk=_first(sun, "astronomical_dusk"),
        astronomical_dawn=_first(sun, "astronomical_dawn"),
        nautical_dawn=_first(sun, "nautical_dawn"),
        civil_dawn=civil_dawn,
        sunrise=_first(sun, "sunrise"),
        moonrise=_first(moon, "moonrise"),
        moonset=_first(moon, "moonset"),
        moon_transit=_first(moon, "moon_transit"),
        moon_up_at_start=moon_up(observer, window.start),
        moon_phase=phase,
        moon_phase_at=principal.time if principal else None,
        moon_illumination=illumination,
        planets=planets,
    )
