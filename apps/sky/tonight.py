"""Sky over Belgrade: page data (read from the database) and the daily calculation.

Pages call ``sky_overview`` / ``sky_home`` and never calculate anything. ``refresh_sky`` is the only
writer: it imports ``astronomy`` (Skyfield, numpy) lazily and works without network.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import transaction
from django.utils.translation import gettext

from apps.core.dates import BELGRADE, format_long_date
from apps.core.models import SiteSettings, SourceStatus

from .formatting import (
    darkness_range_text,
    day_label,
    direction_label,
    event_label,
    illumination_label,
    moon_note_text,
    no_darkness_text,
    no_event_label,
    period_label,
    phase_label,
    planet_label,
    planet_when_label,
    suffix_next_day,
)
from .models import SkyPlanet, SkyTonight
from .night import (
    SKY_FIRST_NIGHT,
    SKY_LAST_NIGHT,
    compass_point,
    night_date,
    parse_night_date,
    planet_period,
    round_to_minute,
)

if TYPE_CHECKING:
    from .astronomy import NightSky

__all__ = [
    "SKY_SOURCE",
    "EventRow",
    "MoonNoteView",
    "MoonView",
    "NightView",
    "PlanetView",
    "SkyArgumentError",
    "SkyOverview",
    "SkyRefreshResult",
    "date_bounds",
    "moon_note_view",
    "night_view",
    "refresh_sky",
    "sky_home",
    "sky_overview",
    "validate_from_date",
]

logger = logging.getLogger(__name__)

SKY_SOURCE = "sky"
REFRESH_INTERVAL = timedelta(days=1)
_SAMPLE_STEP = timedelta(minutes=1)
_FAR = datetime(9999, 1, 1, tzinfo=UTC)
Day = date  # the dataclass below has a field named ``date``

_EVENING_KINDS = ("sunset", "civil_dusk", "nautical_dusk", "astronomical_dusk")
_MORNING_KINDS = ("astronomical_dawn", "nautical_dawn", "civil_dawn", "sunrise")
_MOON_KINDS = ("moonrise", "moonset", "moon_transit")


# --- Page data ---------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class EventRow:
    """One event of the night; ``time`` is Belgrade time rounded to the minute, or None."""

    kind: str
    label: str
    time: datetime | None
    time_label: str


@dataclass(frozen=True, slots=True)
class MoonView:
    phase: str
    phase_label: str
    illumination: int
    phase_at_label: str
    events: tuple[EventRow, ...]
    illumination_label: str = ""  # "78%"
    summary_label: str = ""  # "Waxing gibbous, 78%" (home page)


@dataclass(frozen=True, slots=True)
class PlanetView:
    body: str
    name: str
    is_visible: bool
    period: str
    period_label: str
    from_label: str
    until_label: str
    when_label: str
    altitude: int | None
    best_time_label: str
    direction: str
    direction_label: str
    visible_from: datetime | None
    visible_until: datetime | None
    best_time: datetime | None


@dataclass(frozen=True, slots=True)
class NightView:
    evening: tuple[EventRow, ...]
    morning: tuple[EventRow, ...]
    darkness: EventRow
    moon: MoonView
    planets: tuple[PlanetView, ...]
    visible_planets: tuple[PlanetView, ...]
    darkness_summary: str = ""  # "Full darkness from 17:12 to 05:43." or the no-darkness text


@dataclass(frozen=True, slots=True)
class SkyOverview:
    date: Day
    date_label: str
    is_tonight: bool
    is_past: bool
    date_min: Day
    date_max: Day
    prev_date: Day | None
    next_date: Day | None
    date_invalid: bool
    night: NightView | None
    date_min_label: str = ""
    date_max_label: str = ""


@dataclass(frozen=True, slots=True)
class MoonNoteView:
    """Moon note of a forecast day: ``code`` is moon_bright, moon_up or moon_absent."""

    code: str
    illumination: int
    text: str


def _local(moment: datetime | None) -> datetime | None:
    return None if moment is None else round_to_minute(moment).astimezone(BELGRADE)


def _hhmm(moment: datetime) -> str:
    return f"{moment:%H:%M}"


def _clock(local: datetime, night_date: date) -> str:
    """HH:MM, with the "(next day)" mark when the moment falls after the night's date."""
    text = _hhmm(local)
    return suffix_next_day(text) if local.date() > night_date else text


def _event_row(kind: str, moment: datetime | None, day: date, *, next_day_mark: bool) -> EventRow:
    local = _local(moment)
    if local is None:
        text = no_event_label(kind)
    else:
        text = _clock(local, day) if next_day_mark else _hhmm(local)
    return EventRow(kind=kind, label=event_label(kind), time=local, time_label=text)


def _moon_view(night: SkyTonight) -> MoonView:
    rows = [
        _event_row(kind, getattr(night, kind), night.date, next_day_mark=True)
        for kind in _MOON_KINDS
    ]
    # Events in time order, the missing ones at the end.
    rows.sort(key=lambda row: row.time or _FAR)
    phase_at = _local(night.moon_phase_at)
    phase_text = phase_label(night.moon_phase)
    phase_at_label = (
        gettext("%(phase)s at %(time)s")
        % {"phase": phase_text, "time": _clock(phase_at, night.date)}
        if phase_at is not None
        else ""
    )
    percent = illumination_label(night.moon_illumination)
    return MoonView(
        phase=night.moon_phase,
        phase_label=phase_text,
        illumination=night.moon_illumination,
        phase_at_label=phase_at_label,
        events=tuple(rows),
        illumination_label=percent,
        summary_label=gettext("%(phase)s, %(percent)s%%")
        % {"phase": phase_text, "percent": night.moon_illumination},
    )


def _round_degrees(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _planet_view(planet: SkyPlanet, night: SkyTonight) -> PlanetView:
    name = planet_label(planet.body)
    if (
        not planet.is_visible
        or planet.visible_from is None
        or planet.visible_until is None
        or planet.best_time is None
        or planet.best_altitude is None
        or planet.best_azimuth is None
    ):
        return PlanetView(
            body=planet.body,
            name=name,
            is_visible=False,
            period="",
            period_label="",
            from_label="",
            until_label="",
            when_label="",
            altitude=None,
            best_time_label="",
            direction="",
            direction_label="",
            visible_from=None,
            visible_until=None,
            best_time=None,
        )
    first = _local(planet.visible_from)
    last = _local(planet.visible_until)
    best = _local(planet.best_time)
    assert first is not None and last is not None and best is not None  # noqa: S101 - for mypy
    from_dusk = night.civil_dusk is not None and planet.visible_from == night.civil_dusk
    until_dawn = (
        night.civil_dawn is not None
        and timedelta(0) <= night.civil_dawn - planet.visible_until < _SAMPLE_STEP
    )
    from_text, until_text = _hhmm(first), _hhmm(last)
    altitude = _round_degrees(planet.best_altitude)
    direction = compass_point(float(planet.best_azimuth))
    period = planet_period(planet.visible_from, night.date)
    return PlanetView(
        body=planet.body,
        name=name,
        is_visible=True,
        period=period,
        period_label=period_label(period),
        from_label=from_text,
        until_label=until_text,
        when_label=planet_when_label(from_text, until_text, from_dusk, until_dawn),
        altitude=altitude,
        best_time_label=gettext("%(altitude)s° at %(time)s")
        % {"altitude": altitude, "time": _clock(best, night.date)},
        direction=direction,
        direction_label=direction_label(direction),
        visible_from=first,
        visible_until=last,
        best_time=best,
    )


def night_view(night: SkyTonight) -> NightView:
    evening = tuple(
        _event_row(kind, getattr(night, kind), night.date, next_day_mark=False)
        for kind in _EVENING_KINDS
    )
    morning = tuple(
        _event_row(kind, getattr(night, kind), night.date, next_day_mark=False)
        for kind in _MORNING_KINDS
    )
    darkness = next(row for row in evening if row.kind == "astronomical_dusk")
    dawn = next(row for row in morning if row.kind == "astronomical_dawn")
    if darkness.time is not None and dawn.time is not None:
        summary = darkness_range_text(_hhmm(darkness.time), _hhmm(dawn.time))
    else:
        summary = no_darkness_text()
    planets = list(night.planets.all())
    views = {planet.body: _planet_view(planet, night) for planet in planets}
    ordered = sorted(planets, key=lambda planet: planet.sort_order)
    visible = sorted(
        (planet for planet in ordered if views[planet.body].is_visible and planet.visible_from),
        key=lambda planet: (planet.visible_from or _FAR, planet.sort_order),
    )
    hidden = [planet for planet in ordered if not views[planet.body].is_visible]
    sequence = tuple(views[planet.body] for planet in [*visible, *hidden])
    return NightView(
        evening=evening,
        morning=morning,
        darkness=darkness,
        moon=_moon_view(night),
        planets=sequence,
        visible_planets=tuple(view for view in sequence if view.is_visible),
        darkness_summary=summary,
    )


def date_bounds(today: date) -> tuple[date, date]:
    """First and last night that can be chosen when the default night is ``today``."""
    return SKY_FIRST_NIGHT, min(today + timedelta(days=settings.SKY_DAYS_AHEAD), SKY_LAST_NIGHT)


def sky_overview(now: datetime, raw_date: str | None = None) -> SkyOverview:
    """Data of the sky page for the night in the ``datum`` parameter (default: tonight)."""
    today = night_date(now)
    date_min, date_max = date_bounds(today)
    chosen, invalid = parse_night_date(raw_date, today, date_min, date_max)
    row = SkyTonight.objects.filter(date=chosen).prefetch_related("planets").first()
    return SkyOverview(
        date=chosen,
        date_label=day_label(chosen),
        is_tonight=chosen == today,
        is_past=chosen < today,
        date_min=date_min,
        date_max=date_max,
        prev_date=chosen - timedelta(days=1) if chosen > date_min else None,
        next_date=chosen + timedelta(days=1) if chosen < date_max else None,
        date_invalid=invalid,
        night=night_view(row) if row is not None else None,
        date_min_label=format_long_date(date_min),
        date_max_label=format_long_date(date_max),
    )


def sky_home(now: datetime) -> SkyOverview:
    """The sky of the default night for the home page."""
    return sky_overview(now, None)


def moon_note_view(code: str, illumination: int) -> MoonNoteView:
    return MoonNoteView(code, illumination, moon_note_text(code, illumination))


# --- Calculation and storage -------------------------------------------------------------------


class SkyArgumentError(ValueError):
    """Wrong ``--from`` / ``--recompute`` arguments; raised before anything is written."""


@dataclass(frozen=True, slots=True)
class SkyRefreshResult:
    """``first``..``last`` are the future nights calculated; ``backfilled`` counts past nights."""

    first: date
    last: date
    created: int
    updated: int
    backfilled: int


def validate_from_date(from_date: date, now: datetime) -> None:
    """``from_date`` must be a past night inside the ephemeris coverage."""
    today = night_date(now)
    if not SKY_FIRST_NIGHT <= from_date < today:
        raise SkyArgumentError(
            f"--from must be a past night from {SKY_FIRST_NIGHT} to {today - timedelta(days=1)}, "
            f"got {from_date}"
        )


def _days(first: date, last: date) -> Iterator[date]:
    day = first
    while day <= last:
        yield day
        day += timedelta(days=1)


def _store(night: NightSky, site: SiteSettings, now: datetime) -> bool:
    """Create or update the row of a night with its five planets; True if it was created."""
    row, created = SkyTonight.objects.update_or_create(
        date=night.date,
        defaults={
            "latitude": site.observatory_lat,
            "longitude": site.observatory_lon,
            "computed_at": now,
            "sunset": night.sunset,
            "civil_dusk": night.civil_dusk,
            "nautical_dusk": night.nautical_dusk,
            "astronomical_dusk": night.astronomical_dusk,
            "astronomical_dawn": night.astronomical_dawn,
            "nautical_dawn": night.nautical_dawn,
            "civil_dawn": night.civil_dawn,
            "sunrise": night.sunrise,
            "moonrise": night.moonrise,
            "moonset": night.moonset,
            "moon_transit": night.moon_transit,
            "moon_up_at_start": night.moon_up_at_start,
            "moon_phase": night.moon_phase,
            "moon_phase_at": night.moon_phase_at,
            "moon_illumination": night.moon_illumination,
        },
    )
    if not created:
        row.planets.all().delete()
    SkyPlanet.objects.bulk_create(
        SkyPlanet(
            night=row,
            body=planet.body,
            sort_order=planet.sort_order,
            is_visible=planet.is_visible,
            visible_from=planet.visible_from,
            visible_until=planet.visible_until,
            best_time=planet.best_time,
            best_altitude=planet.best_altitude,
            best_azimuth=planet.best_azimuth,
        )
        for planet in night.planets
    )
    return created


def _missing_past(first: date, today: date) -> list[date]:
    """Past nights ``first``..``today - 1`` that have no row, oldest first."""
    if first >= today:
        return []
    existing = set(
        SkyTonight.objects.filter(date__gte=first, date__lt=today).values_list("date", flat=True)
    )
    return [day for day in _days(first, today - timedelta(days=1)) if day not in existing]


def _calculate(days: Sequence[date], observer_args: tuple[float, float]) -> list[NightSky]:
    from . import astronomy  # lazy: loads numpy and the ephemeris

    observer = astronomy.Observer(*observer_args)
    return [astronomy.compute_night(observer, day) for day in days]


def refresh_sky(
    now: datetime, from_date: date | None = None, recompute: bool = False
) -> SkyRefreshResult:
    """Calculate the future nights, fill in missing past nights, record the source status.

    Rows are only created or updated, never deleted. Each step (future nights, past backfill,
    or one ``--from`` batch) is its own transaction: a failing step writes nothing, while
    steps committed before it stay. On any error the failure is recorded in
    ``SourceStatus("sky")`` and the error is re-raised.
    """
    if recompute and from_date is None:
        raise SkyArgumentError("--recompute needs --from")
    if from_date is not None:
        validate_from_date(from_date, now)
    try:
        result = _refresh(now, from_date, recompute)
    except Exception as exc:
        logger.warning("Refresh of %s failed: %s: %s", SKY_SOURCE, type(exc).__name__, exc)
        SourceStatus.record_failure(
            SKY_SOURCE, REFRESH_INTERVAL, now, f"{type(exc).__name__}: {exc}"
        )
        raise
    SourceStatus.record_success(SKY_SOURCE, REFRESH_INTERVAL, now)
    return result


def _refresh(now: datetime, from_date: date | None, recompute: bool) -> SkyRefreshResult:
    from . import astronomy  # lazy: loads numpy and the ephemeris

    site = SiteSettings.load()
    observer_args = (float(site.observatory_lat), float(site.observatory_lon))
    astronomy.load_ephemeris()  # fails early and clearly if the file is missing
    today = night_date(now)
    last = min(today + timedelta(days=settings.SKY_DAYS_AHEAD + 1), SKY_LAST_NIGHT)
    future_days = list(_days(today, last))

    # Future nights: calculated in memory, written in one transaction.
    nights = _calculate(future_days, observer_args)
    created = updated = 0
    with transaction.atomic():
        for night in nights:
            if _store(night, site, now):
                created += 1
            else:
                updated += 1

    backfilled = 0
    if from_date is None:
        wanted = _missing_past(SKY_FIRST_NIGHT, today)
        batches = [sorted(wanted, reverse=True)[: settings.SKY_BACKFILL_PER_RUN]]
    else:
        if recompute:
            past = list(_days(from_date, today - timedelta(days=1)))
        else:
            past = _missing_past(from_date, today)
        size = settings.SKY_BATCH_NIGHTS
        batches = [past[index : index + size] for index in range(0, len(past), size)]
    for batch in batches:
        if not batch:
            continue
        calculated = _calculate(batch, observer_args)
        with transaction.atomic():
            for night in calculated:
                _store(night, site, now)
        backfilled += len(calculated)
    return SkyRefreshResult(
        first=today, last=last, created=created, updated=updated, backfilled=backfilled
    )
