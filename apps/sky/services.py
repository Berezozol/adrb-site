"""Forecast services: observing days and windows, page data, snapshot storage and refresh.

Pages read only the database (``forecast_overview``); the ``refresh_*`` commands call
``refresh_source``. Time is a parameter (``now``), never read from the clock here.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from types import TracebackType
from typing import Any, Protocol

from django.db import transaction
from django.utils import timezone
from django.utils.timesince import timesince
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core.dates import BELGRADE, format_day_month_genitive, format_long_date
from apps.core.models import SiteSettings, SourceStatus
from apps.society.models import OpeningHours
from apps.society.services import OPEN_ENDED_SESSION, season_for, weekday_accusative
from apps.society.weekdays import Weekday

from .formatting import (
    FORECAST_LEAD_DAYS,
    PENDING_NOT_YET,
    PENDING_UNAVAILABLE,
    cloud_level,
    darkness_text,
    day_label,
    day_label_short,
    first_forecast_label,
    pending_night_text,
    pending_short_text,
    precipitation_label,
    reason_text,
    seeing_label,
    transparency_label,
    verdict_label,
)
from .models import ForecastPoint, ForecastRecord, ForecastSnapshot, SkyTonight
from .night import moon_note, round_to_minute
from .sources import (
    OPEN_METEO_LICENSE_URL,
    OPEN_METEO_SITE_URL,
    SEVENTIMER_SITE_URL,
    NormalizedPoint,
    SourceForecast,
)
from .tonight import MoonNoteView, moon_note_view
from .verdict import (
    GO,
    MAYBE,
    NO_DATA,
    NO_GO,
    NO_SESSION,
    OPEN_METEO,
    SEVENTIMER,
    Reason,
    evaluate,
    window_summary,
)
from .windows import Window, expected_hours, expected_points

__all__ = [
    "DEFAULT_WINDOW_HOURS",
    "FORECAST_LEAD_DAYS",
    "OBSERVING_WEEKDAYS",
    "PENDING_NOT_YET",
    "PENDING_UNAVAILABLE",
    "REFRESH_INTERVALS",
    "SNAPSHOT_RETENTION",
    "ArchiveError",
    "DayForecast",
    "ForecastOverview",
    "HourRow",
    "PointRow",
    "ReasonView",
    "RefreshResult",
    "SourceFreshness",
    "Window",
    "expected_hours",
    "expected_points",
    "forecast_available_from",
    "forecast_home",
    "forecast_home_for_request",
    "forecast_nights",
    "forecast_overview",
    "forecast_pending",
    "night_forecast",
    "observing_days",
    "observing_window",
    "record_forecasts",
    "refresh_source",
    "source_freshness",
    "store_snapshot",
]

logger = logging.getLogger(__name__)

OBSERVING_WEEKDAYS = (5, 6)  # ISO: Friday, Saturday
# Single source of truth lives in society (it is the lower layer; sky already imports it).
DEFAULT_WINDOW_HOURS = int(OPEN_ENDED_SESSION.total_seconds() // 3600)
DAYS_SHOWN = 2
# The forecast page shows the coming nights, not only the observatory's evenings (owner, R3).
NIGHTS_SHOWN = 3
# FORECAST_LEAD_DAYS (formatting.py) equals NIGHTS_SHOWN - 1: the first forecast of a night
# appears that many days ahead.
SNAPSHOT_RETENTION = timedelta(days=7)
REFRESH_INTERVALS: dict[str, timedelta] = {
    ForecastSnapshot.Source.SEVENTIMER: timedelta(hours=3),
    ForecastSnapshot.Source.OPEN_METEO: timedelta(hours=1),
}
_SOURCE_NAMES = {
    ForecastSnapshot.Source.SEVENTIMER: SEVENTIMER,
    ForecastSnapshot.Source.OPEN_METEO: OPEN_METEO,
}
_SOURCE_ATTRIBUTIONS = {
    ForecastSnapshot.Source.SEVENTIMER: _("7Timer! (NOAA/NCEP GFS)"),
    ForecastSnapshot.Source.OPEN_METEO: _("Weather data by Open-Meteo.com"),
}
_SOURCE_SITES = {
    ForecastSnapshot.Source.SEVENTIMER: SEVENTIMER_SITE_URL,
    ForecastSnapshot.Source.OPEN_METEO: OPEN_METEO_SITE_URL,
}
# Look this far ahead for observing days (more than enough for two of them).
_SCAN_DAYS = 21


# --- Observing days and windows ----------------------------------------------


def _observatory_hours() -> list[OpeningHours]:
    return list(OpeningHours.objects.filter(venue=OpeningHours.Venue.OBSERVATORY))


def _window_from(hours: Sequence[OpeningHours], day: date) -> Window | None:
    season = season_for(day)
    matching = [
        item
        for item in hours
        if day.isoweekday() in item.weekdays and item.season in ("all", season)
    ]
    return _window_of(matching, day)


def _evening_window(hours: Sequence[OpeningHours], day: date) -> Window | None:
    """Window of any night: the observatory's own window, else its evening hours of the season.

    An ordinary night borrows the hours of the observatory's evenings in that season, so every
    night is judged for the same part of the evening. None only without any observatory hours.
    """
    window = _window_from(hours, day)
    if window is not None:
        return window
    season = season_for(day)
    return _window_of([item for item in hours if item.season in ("all", season)], day)


def _window_of(matching: Sequence[OpeningHours], day: date) -> Window | None:
    if not matching:
        return None
    start = min(datetime.combine(day, item.opens_at, BELGRADE) for item in matching)
    end = max(
        datetime.combine(day, item.closes_at, BELGRADE)
        if item.closes_at is not None
        else datetime.combine(day, item.opens_at, BELGRADE) + timedelta(hours=DEFAULT_WINDOW_HOURS)
        for item in matching
    )
    return Window(start=start.astimezone(UTC), end=end.astimezone(UTC))


def observing_window(day: date) -> Window | None:
    """Forecast window of the public observing on ``day``; None if there is none."""
    return _window_from(_observatory_hours(), day)


def observing_days(now: datetime) -> list[date]:
    """The next two observing days (Friday/Saturday) whose window has not ended yet."""
    return _days_for(_observatory_hours(), now)


def _days_for(
    hours: Sequence[OpeningHours],
    now: datetime,
    *,
    only_with_window: bool = False,
) -> list[date]:
    """Rule of ``observing_days`` over already loaded opening hours.

    ``only_with_window`` skips days without observatory hours (the home block counts only real
    evenings, so a Saturday without hours does not use up one of the ``DAYS_SHOWN``).
    """
    day = now.astimezone(BELGRADE).date()
    found: list[date] = []
    for _offset in range(_SCAN_DAYS):
        if day.isoweekday() in OBSERVING_WEEKDAYS:
            window = _window_from(hours, day)
            # Without a window the day counts until its local midnight.
            end = (
                window.end
                if window is not None
                else datetime.combine(day + timedelta(days=1), time(0), BELGRADE)
            )
            if end > now and not (only_with_window and window is None):
                found.append(day)
                if len(found) == DAYS_SHOWN:
                    break
        day += timedelta(days=1)
    return found


def forecast_nights(now: datetime) -> list[date]:
    """The next ``NIGHTS_SHOWN`` nights in a row, from tonight while its evening has not ended."""
    return _nights_for(_observatory_hours(), now)


def _nights_for(hours: Sequence[OpeningHours], now: datetime) -> list[date]:
    day = now.astimezone(BELGRADE).date()
    window = _evening_window(hours, day)
    end = (
        window.end
        if window is not None
        else datetime.combine(day + timedelta(days=1), time(0), BELGRADE)
    )
    if end <= now:
        day += timedelta(days=1)
    return [day + timedelta(days=offset) for offset in range(NIGHTS_SHOWN)]


# --- Page data ----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ReasonView:
    code: str
    text: str


@dataclass(frozen=True, slots=True)
class HourRow:
    """One Open-Meteo hour; ``time`` is Belgrade time, missing values are None."""

    time: datetime
    cloud_cover: int | None
    cloud_low: int | None
    cloud_mid: int | None
    cloud_high: int | None
    cloud_level: int | None
    low_level: int | None
    mid_level: int | None
    high_level: int | None
    wind_speed: Decimal | None
    precipitation_mm: Decimal | None


@dataclass(frozen=True, slots=True)
class PointRow:
    """One 7Timer point; ``time`` is Belgrade time."""

    time: datetime
    cloud_cover: int | None
    cloud_level: int | None
    seeing: int | None
    seeing_label: str
    transparency: int | None
    transparency_label: str
    precipitation_label: str


@dataclass(frozen=True, slots=True)
class DayForecast:
    date: date
    name_label: str
    window: Window | None
    window_label: str
    state: str
    state_label: str
    reasons: tuple[ReasonView, ...]
    open_meteo_hours: tuple[HourRow, ...]
    seventimer_points: tuple[PointRow, ...]
    moon_note: MoonNoteView | None = None
    darkness_label: str = ""
    is_session: bool = False
    # For a night without a verdict: "not_yet" or "unavailable" (else ""), and its line of text.
    pending: str = ""
    pending_label: str = ""
    # The same line without the date in front, for the state card of an observatory evening.
    pending_short: str = ""
    # The verdict was computed while a forecast source is stale (same rule as ``has_stale``).
    stale: bool = False


@dataclass(frozen=True, slots=True)
class SourceFreshness:
    source: str
    name: str
    site_url: str
    fetched_at: datetime | None
    state: str  # fresh | stale | missing
    text: str
    attribution: str


@dataclass(frozen=True, slots=True)
class ForecastOverview:
    days: tuple[DayForecast, ...]
    sources: tuple[SourceFreshness, ...]
    is_empty: bool
    has_stale: bool
    license_url: str = OPEN_METEO_LICENSE_URL
    has_forecast: bool = False
    next_session_note: str = ""
    # Every night shown lacks a forecast although it is within the sources' reach.
    all_unavailable: bool = False
    # At least one night shown is ``unavailable`` (also true when all of them are).
    # Not read by the templates since N10 (they use the two fields below); kept for the API.
    has_unavailable: bool = False
    # At least one ``unavailable`` night is an ordinary one (not an observatory evening): only
    # then the page needs a separate "check by phone" block.
    has_unavailable_regular: bool = False
    # Line "<date>: the observatory is open; the forecast is not available right now." for the
    # first ``unavailable`` observatory evening shown; "" when there is none.
    unavailable_session_label: str = ""
    # Home block only: nights of the forecast page that are not observatory evenings.
    closed_nights: int = 0
    # Names (SourceFreshness.name) of the stale sources, in the order of ``sources``.
    stale_names: tuple[str, ...] = ()
    # Home block only: one sentence "The forecast for Friday arrives on Wednesday, 16 December."
    # when no shown evening has a verdict yet and the first one is not in reach; else "".
    pending_note: str = ""
    # The oldest ``fetched_at`` among the sources shown (UTC); None without any snapshot.
    updated_at: datetime | None = None
    # ``updated_at`` in Belgrade time as text ("13 December, 22:00"); "" without ``updated_at``.
    updated_label: str = ""


def forecast_pending(day: date, today: date) -> str:
    """Why the night ``day`` has no forecast on ``today`` (Belgrade dates).

    ``not_yet`` while the sources do not reach it, ``unavailable`` once they should.
    """
    if day - timedelta(days=FORECAST_LEAD_DAYS) > today:
        return PENDING_NOT_YET
    return PENDING_UNAVAILABLE


def forecast_available_from(day: date) -> date:
    """The first day the forecast of the night ``day`` appears."""
    return day - timedelta(days=FORECAST_LEAD_DAYS)


def source_freshness(
    snapshot: ForecastSnapshot | None, source: str, now: datetime
) -> SourceFreshness:
    """Freshness of a source: stale if the snapshot is older than 3 refresh intervals."""
    name = _SOURCE_NAMES[ForecastSnapshot.Source(source)]
    site_url = _SOURCE_SITES[ForecastSnapshot.Source(source)]
    attribution = str(_SOURCE_ATTRIBUTIONS[ForecastSnapshot.Source(source)])
    if snapshot is None:
        text = gettext("%(source)s: no data yet") % {"source": name}
        return SourceFreshness(source, name, site_url, None, "missing", text, attribution)
    limit = SourceStatus.STALE_FACTOR * REFRESH_INTERVALS[source]
    state = "stale" if now - snapshot.fetched_at > limit else "fresh"
    text = gettext("%(source)s: updated %(age)s ago") % {
        "source": name,
        "age": timesince(snapshot.fetched_at, now, depth=1),
    }
    return SourceFreshness(source, name, site_url, snapshot.fetched_at, state, text, attribution)


def _latest_snapshot(source: str) -> ForecastSnapshot | None:
    return ForecastSnapshot.objects.filter(source=source).order_by("-fetched_at", "-pk").first()


def _points_in(snapshot: ForecastSnapshot | None, windows: Sequence[Window]) -> list[ForecastPoint]:
    """Points of the snapshot that can matter for the given windows (one query)."""
    if snapshot is None or not windows:
        return []
    # Margins cover the 7Timer grid (+-90 min) and the hour containing the window ends.
    low = min(w.start for w in windows) - timedelta(hours=2)
    high = max(w.end for w in windows) + timedelta(hours=2)
    return list(snapshot.points.filter(time__gte=low, time__lte=high))


def _name_label(day: date) -> str:
    return day_label(day)


def _window_label(window: Window) -> str:
    return gettext("Forecast for %(start)s–%(end)s") % {
        "start": f"{window.start.astimezone(BELGRADE):%H:%M}",
        "end": f"{window.end.astimezone(BELGRADE):%H:%M}",
    }


def _hour_rows(window: Window, points: Iterable[ForecastPoint]) -> tuple[HourRow, ...]:
    by_time = {point.time: point for point in points}
    wanted = expected_hours(window)
    if not any(moment in by_time for moment in wanted):
        return ()
    rows: list[HourRow] = []
    for moment in wanted:
        point = by_time.get(moment)
        rows.append(
            HourRow(
                time=moment.astimezone(BELGRADE),
                cloud_cover=point.cloud_cover if point else None,
                cloud_low=point.cloud_low if point else None,
                cloud_mid=point.cloud_mid if point else None,
                cloud_high=point.cloud_high if point else None,
                cloud_level=cloud_level(point.cloud_cover) if point else None,
                low_level=cloud_level(point.cloud_low) if point else None,
                mid_level=cloud_level(point.cloud_mid) if point else None,
                high_level=cloud_level(point.cloud_high) if point else None,
                wind_speed=point.wind_speed if point else None,
                precipitation_mm=point.precipitation_mm if point else None,
            )
        )
    return tuple(rows)


def _point_rows(window: Window, points: Iterable[ForecastPoint]) -> tuple[PointRow, ...]:
    by_time = {point.time: point for point in points}
    wanted = expected_points(window)
    if not any(moment in by_time for moment in wanted):
        return ()
    rows: list[PointRow] = []
    for moment in wanted:
        point = by_time.get(moment)
        rows.append(
            PointRow(
                time=moment.astimezone(BELGRADE),
                cloud_cover=point.cloud_cover if point else None,
                cloud_level=cloud_level(point.cloud_cover) if point else None,
                seeing=point.seeing if point else None,
                seeing_label=seeing_label(point.seeing if point else None),
                transparency=point.transparency if point else None,
                transparency_label=transparency_label(point.transparency if point else None),
                precipitation_label=precipitation_label(
                    point.precipitation_type if point else None
                ),
            )
        )
    return tuple(rows)


def _day_forecast(
    day: date,
    window: Window | None,
    open_meteo: list[ForecastPoint],
    seventimer: list[ForecastPoint],
    night: SkyTonight | None = None,
    *,
    is_session: bool = False,
    today: date,
    stale: bool = False,
) -> DayForecast:
    if window is None:
        reasons = (Reason(NO_SESSION),)
        return DayForecast(
            date=day,
            name_label=_name_label(day),
            window=None,
            window_label="",
            state=NO_SESSION,
            state_label=verdict_label(NO_SESSION),
            reasons=tuple(ReasonView(r.code, reason_text(r)) for r in reasons),
            open_meteo_hours=(),
            seventimer_points=(),
            is_session=is_session,
        )
    verdict = evaluate(window, open_meteo, seventimer)
    pending = forecast_pending(day, today) if verdict.code == NO_DATA else ""
    return DayForecast(
        date=day,
        name_label=_name_label(day),
        window=window,
        window_label=_window_label(window),
        state=verdict.code,
        state_label=verdict_label(verdict.code),
        reasons=tuple(ReasonView(r.code, reason_text(r)) for r in verdict.reasons),
        open_meteo_hours=_hour_rows(window, open_meteo),
        seventimer_points=_point_rows(window, seventimer),
        moon_note=_moon_note_view(window, verdict.code, night),
        darkness_label=_darkness_label(night),
        is_session=is_session,
        pending=pending,
        pending_label=pending_night_text(day, pending) if pending else "",
        pending_short=pending_short_text(day, pending) if pending else "",
        stale=stale,
    )


def _moon_note_view(window: Window, state: str, night: SkyTonight | None) -> MoonNoteView | None:
    """Moon note of a day with a window; not shown when the verdict is ``no_go``."""
    if state not in (GO, MAYBE, NO_DATA):
        return None
    note = moon_note(window, night)
    return None if note is None else moon_note_view(note.code, note.illumination)


def _darkness_label(night: SkyTonight | None) -> str:
    if night is None or night.astronomical_dusk is None:
        return ""
    local = round_to_minute(night.astronomical_dusk).astimezone(BELGRADE)
    return darkness_text(f"{local:%H:%M}")


def night_forecast(day: date, now: datetime) -> DayForecast | None:
    """The forecast of one night from the latest snapshots (database only); None without any.

    For the home "Can I come?" answer: the observatory's next evening may lie beyond the nights
    the forecast page shows; its card then says ``no_data`` (with ``pending`` set, relative to
    ``now``) until the sources reach it.
    """
    om_snapshot = _latest_snapshot(ForecastSnapshot.Source.OPEN_METEO)
    st_snapshot = _latest_snapshot(ForecastSnapshot.Source.SEVENTIMER)
    if om_snapshot is None and st_snapshot is None:
        return None
    hours = _observatory_hours()
    window = _evening_window(hours, day)
    windows = [window] if window is not None else []
    stale = any(
        source_freshness(snapshot, source, now).state == "stale"
        for snapshot, source in (
            (om_snapshot, ForecastSnapshot.Source.OPEN_METEO),
            (st_snapshot, ForecastSnapshot.Source.SEVENTIMER),
        )
        if snapshot is not None
    )
    return _day_forecast(
        day,
        window,
        _points_in(om_snapshot, windows),
        _points_in(st_snapshot, windows),
        SkyTonight.objects.filter(date=day).first(),
        is_session=_window_from(hours, day) is not None,
        today=now.astimezone(BELGRADE).date(),
        stale=stale,
    )


def forecast_overview(now: datetime) -> ForecastOverview:
    """Everything the forecast page shows, read from the database only."""
    return _overview_for(now, _observatory_hours())


def _overview_for(
    now: datetime,
    hours: Sequence[OpeningHours],
    *,
    snapshots: tuple[ForecastSnapshot | None, ForecastSnapshot | None] | None = None,
    sources: tuple[SourceFreshness, ...] | None = None,
) -> ForecastOverview:
    """Everything the forecast page and the home widget show, read from the database only.

    A caller that has already read the latest snapshots passes ``snapshots`` (Open-Meteo,
    7Timer) and their ``sources`` to avoid repeating the queries.
    """
    if snapshots is None:
        snapshots = (
            _latest_snapshot(ForecastSnapshot.Source.OPEN_METEO),
            _latest_snapshot(ForecastSnapshot.Source.SEVENTIMER),
        )
    om_snapshot, st_snapshot = snapshots
    if sources is None:
        sources = (
            source_freshness(st_snapshot, ForecastSnapshot.Source.SEVENTIMER, now),
            source_freshness(om_snapshot, ForecastSnapshot.Source.OPEN_METEO, now),
        )
    is_empty = om_snapshot is None and st_snapshot is None
    if is_empty:
        return ForecastOverview(days=(), sources=sources, is_empty=True, has_stale=False)

    planned = [(day, _evening_window(hours, day)) for day in _nights_for(hours, now)]
    sessions = [day for day in _days_for(hours, now) if _window_from(hours, day) is not None]
    return _build_overview(
        now,
        planned=planned,
        sessions=sessions,
        sources=sources,
        snapshots=(om_snapshot, st_snapshot),
        next_session_note=_next_session_note(sessions, {day for day, _window in planned}),
    )


_HOME_OVERVIEW_ATTR = "_forecast_home_overview"


def forecast_home_for_request(request: Any) -> ForecastOverview:
    """``forecast_home(now)`` computed once per request (memoised on ``request``)."""
    if request is None:
        return forecast_home(timezone.now())
    if not hasattr(request, _HOME_OVERVIEW_ATTR):
        setattr(request, _HOME_OVERVIEW_ATTR, forecast_home(timezone.now()))
    overview: ForecastOverview = getattr(request, _HOME_OVERVIEW_ATTR)
    return overview


def forecast_home(now: datetime) -> ForecastOverview:
    """The home page block: the observatory's evenings only; other nights are counted.

    Shows up to ``DAYS_SHOWN`` evenings with an observatory window (also those without a
    forecast yet); ``closed_nights`` is the number of nights of ``forecast_overview`` that are
    not among them. Without observatory evenings the result equals ``forecast_overview``.
    """
    om_snapshot = _latest_snapshot(ForecastSnapshot.Source.OPEN_METEO)
    st_snapshot = _latest_snapshot(ForecastSnapshot.Source.SEVENTIMER)
    sources = (
        source_freshness(st_snapshot, ForecastSnapshot.Source.SEVENTIMER, now),
        source_freshness(om_snapshot, ForecastSnapshot.Source.OPEN_METEO, now),
    )
    if om_snapshot is None and st_snapshot is None:
        return ForecastOverview(days=(), sources=sources, is_empty=True, has_stale=False)
    hours = _observatory_hours()
    sessions = _days_for(hours, now, only_with_window=True)
    if not sessions:
        return _with_pending_note(
            _overview_for(now, hours, snapshots=(om_snapshot, st_snapshot), sources=sources), now
        )
    planned = [(day, _window_from(hours, day)) for day in sorted(sessions)]
    closed = sum(1 for night in _nights_for(hours, now) if night not in sessions)
    overview = _build_overview(
        now,
        planned=planned,
        sessions=sessions,
        sources=sources,
        snapshots=(om_snapshot, st_snapshot),
        next_session_note="",
        closed_nights=closed,
        stale_needs_verdict=True,
    )
    return _with_pending_note(overview, now)


def _build_overview(
    now: datetime,
    *,
    planned: Sequence[tuple[date, Window | None]],
    sessions: Sequence[date],
    sources: tuple[SourceFreshness, ...],
    snapshots: tuple[ForecastSnapshot | None, ForecastSnapshot | None],
    next_session_note: str,
    closed_nights: int = 0,
    stale_needs_verdict: bool = False,
) -> ForecastOverview:
    """Verdict cards for ``planned`` days; ``snapshots`` is ``(Open-Meteo, 7Timer)``."""
    om_snapshot, st_snapshot = snapshots
    has_stale = any(item.state == "stale" for item in sources)
    updated_at = min(
        (item.fetched_at for item in sources if item.fetched_at is not None), default=None
    )
    windows = [window for _day, window in planned if window is not None]
    om_points = _points_in(om_snapshot, windows)
    st_points = _points_in(st_snapshot, windows)
    nights = {
        night.date: night
        for night in SkyTonight.objects.filter(date__in=[day for day, _window in planned])
    }
    today = now.astimezone(BELGRADE).date()
    days = tuple(
        _day_forecast(
            day,
            window,
            om_points,
            st_points,
            nights.get(day),
            is_session=day in sessions,
            today=today,
            stale=has_stale,
        )
        for day, window in planned
    )
    # The home block names stale sources only when a shown evening has a verdict built on them.
    note_stale = has_stale and (
        not stale_needs_verdict or any(day.state != NO_DATA for day in days)
    )
    return ForecastOverview(
        days=days,
        sources=sources,
        is_empty=False,
        has_stale=note_stale,
        has_forecast=any(day.state != NO_DATA for day in days),
        next_session_note=next_session_note,
        all_unavailable=bool(days) and all(day.pending == PENDING_UNAVAILABLE for day in days),
        has_unavailable=any(day.pending == PENDING_UNAVAILABLE for day in days),
        has_unavailable_regular=any(
            day.pending == PENDING_UNAVAILABLE and not day.is_session for day in days
        ),
        unavailable_session_label=_unavailable_session_label(days),
        closed_nights=closed_nights,
        stale_names=tuple(item.name for item in sources if item.state == "stale")
        if note_stale
        else (),
        updated_at=updated_at,
        updated_label=_updated_label(updated_at),
    )


def _updated_label(updated_at: datetime | None) -> str:
    """``updated_at`` as "13 December, 22:00" in Belgrade time (genitive month)."""
    if updated_at is None:
        return ""
    local = updated_at.astimezone(BELGRADE)
    return gettext("%(date)s, %(time)s") % {
        "date": format_day_month_genitive(local.date()),
        "time": local.strftime("%H:%M"),
    }


def _with_pending_note(overview: ForecastOverview, now: datetime) -> ForecastOverview:
    """Add ``pending_note`` when no shown evening has a verdict and the first is ``not_yet``."""
    days = overview.days
    if not days or any(day.state != NO_DATA for day in days):
        return overview
    first = days[0]
    if first.pending != PENDING_NOT_YET:
        return overview
    available_from = forecast_available_from(first.date)
    note = gettext("The forecast for %(day)s arrives on %(first)s.") % {
        "day": weekday_accusative(first.date),
        "first": gettext("%(weekday)s, %(date)s")
        % {
            "weekday": weekday_accusative(available_from),
            "date": format_day_month_genitive(available_from),
        },
    }
    return replace(overview, pending_note=note)


def _unavailable_session_label(days: Sequence[DayForecast]) -> str:
    for day in days:
        if day.is_session and day.pending == PENDING_UNAVAILABLE:
            return gettext(
                "%(date)s: the observatory is open; the forecast is not available right now."
            ) % {"date": day_label_short(day.date)}
    return ""


def _next_session_note(sessions: Sequence[date], shown: set[date]) -> str:
    """Note on the observatory's next evening while it is beyond the nights shown."""
    if not sessions or sessions[0] in shown:
        return ""
    session = sessions[0]
    # Mid-sentence, so the weekday keeps its own case: "петак" in Serbian, "Friday" in English.
    session_label = gettext("%(weekday)s, %(date)s") % {
        "weekday": Weekday(session.isoweekday()).label,
        "date": format_long_date(session),
    }
    return gettext(
        "Next public observing at the observatory: %(day)s. "
        "Its forecast arrives two days earlier (%(first)s)."
    ) % {"day": session_label, "first": first_forecast_label(forecast_available_from(session))}


# --- Storage and refresh ------------------------------------------------------


def _point_data(point: NormalizedPoint) -> dict[str, object]:
    return {
        "time": point.time.isoformat(),
        "cloud_cover": point.cloud_cover,
        "cloud_low": point.cloud_low,
        "cloud_mid": point.cloud_mid,
        "cloud_high": point.cloud_high,
        "precipitation_mm": None if point.precipitation_mm is None else str(point.precipitation_mm),
        "precipitation_type": point.precipitation_type,
        "wind_speed": None if point.wind_speed is None else str(point.wind_speed),
        "seeing": point.seeing,
        "transparency": point.transparency,
    }


def content_hash(forecast: SourceForecast) -> str:
    """sha256 of the normalised points and ``issued_at`` (``raw`` has volatile fields)."""
    payload = {
        "issued_at": forecast.issued_at.isoformat() if forecast.issued_at else None,
        "points": [_point_data(p) for p in sorted(forecast.points, key=lambda p: p.time)],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def store_snapshot(
    source: str, forecast: SourceForecast, now: datetime
) -> tuple[ForecastSnapshot, bool]:
    """Save a parsed forecast; returns ``(snapshot, created)``.

    If the points equal those of the source's latest snapshot, that snapshot is only confirmed
    (``fetched_at`` = now) and no duplicate is created.
    """
    digest = content_hash(forecast)
    last = ForecastSnapshot.objects.filter(source=source).order_by("-fetched_at", "-pk").first()
    if last is not None and last.content_hash == digest:
        last.fetched_at = now
        last.raw = forecast.raw
        last.save(update_fields=["fetched_at", "raw"])
        return last, False
    snapshot = ForecastSnapshot.objects.create(
        source=source,
        fetched_at=now,
        issued_at=forecast.issued_at,
        content_hash=digest,
        raw=forecast.raw,
    )
    ForecastPoint.objects.bulk_create(
        ForecastPoint(
            snapshot=snapshot,
            time=p.time,
            cloud_cover=p.cloud_cover,
            cloud_low=p.cloud_low,
            cloud_mid=p.cloud_mid,
            cloud_high=p.cloud_high,
            precipitation_mm=p.precipitation_mm,
            precipitation_type=p.precipitation_type,
            wind_speed=p.wind_speed,
            seeing=p.seeing,
            transparency=p.transparency,
        )
        for p in forecast.points
    )
    return snapshot, True


def _reason_data(reason: Reason) -> dict[str, object]:
    return {
        "code": reason.code,
        "cloud": reason.cloud,
        "wind": reason.wind,
        "source": reason.source,
        "other_cloud": reason.other_cloud,
        "other_source": reason.other_source,
    }


def record_forecasts(now: datetime) -> int:
    """Save the forecast of the coming observing days whose window has not started yet.

    The record of a day is updated by every refresh until its window starts, then it stays as the
    last forecast before the observing (the archive of what the forecast promised). ``no_data``
    days and days without a window are skipped. Returns the number of records written.
    """
    om_snapshot = _latest_snapshot(ForecastSnapshot.Source.OPEN_METEO)
    st_snapshot = _latest_snapshot(ForecastSnapshot.Source.SEVENTIMER)
    hours = _observatory_hours()
    planned = [
        (day, window)
        for day in _nights_for(hours, now)
        if (window := _evening_window(hours, day)) is not None and now < window.start
    ]
    if not planned:
        return 0
    windows = [window for _day, window in planned]
    om_points = _points_in(om_snapshot, windows)
    st_points = _points_in(st_snapshot, windows)
    nights = {
        night.date: night for night in SkyTonight.objects.filter(date__in=[d for d, _w in planned])
    }
    written = 0
    for day, window in planned:
        verdict = evaluate(window, om_points, st_points)
        if verdict.code == NO_DATA:
            continue
        summary = window_summary(window, om_points, st_points)
        note = None if verdict.code == NO_GO else moon_note(window, nights.get(day))
        ForecastRecord.objects.update_or_create(
            night=day,
            defaults={
                "window_start": window.start,
                "window_end": window.end,
                "verdict": verdict.code,
                "reasons": [_reason_data(reason) for reason in verdict.reasons],
                "cloud_open_meteo": summary.cloud_open_meteo,
                "cloud_seventimer": summary.cloud_seventimer,
                "seeing": summary.seeing,
                "transparency": summary.transparency,
                "wind_max": summary.wind_max,
                "precipitation": summary.precipitation,
                "moon_note": note.code if note else "",
                "open_meteo_fetched_at": om_snapshot.fetched_at if om_snapshot else None,
                "seventimer_fetched_at": st_snapshot.fetched_at if st_snapshot else None,
                "computed_at": now,
            },
        )
        written += 1
    return written


class ArchiveError(Exception):
    """The snapshot was saved, but the forecast archive could not be written."""


class ForecastClient(Protocol):
    """What ``refresh_source`` needs from a source client (a context manager with ``fetch``)."""

    def __enter__(self) -> ForecastClient: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    def fetch(self, lat: Decimal, lon: Decimal) -> SourceForecast: ...


@dataclass(frozen=True, slots=True)
class RefreshResult:
    snapshot: ForecastSnapshot
    created: bool
    point_count: int
    issued_at: datetime | None


def refresh_source(
    source: str, client_factory: Callable[[], ForecastClient], now: datetime
) -> RefreshResult:
    """Fetch, store, prune old snapshots and record success; on any error record failure.

    The success part is one transaction, so an error leaves the cache untouched. The original
    exception is re-raised after ``SourceStatus.record_failure``.
    """
    interval = REFRESH_INTERVALS[source]
    try:
        site = SiteSettings.load()
        with client_factory() as client:
            forecast = client.fetch(site.observatory_lat, site.observatory_lon)
        with transaction.atomic():
            snapshot, created = store_snapshot(source, forecast, now)
            ForecastSnapshot.objects.filter(
                source=source, fetched_at__lt=now - SNAPSHOT_RETENTION
            ).delete()
            SourceStatus.record_success(source, interval, now)
    except Exception as exc:
        logger.warning("Refresh of %s failed: %s: %s", source, type(exc).__name__, exc)
        SourceStatus.record_failure(source, interval, now, f"{type(exc).__name__}: {exc}")
        raise
    # The archive is a separate transaction: its failure must not undo the fresh snapshot.
    try:
        with transaction.atomic():
            record_forecasts(now)
    except Exception as exc:
        logger.warning(
            "Forecast archive after %s refresh failed: %s: %s", source, type(exc).__name__, exc
        )
        raise ArchiveError(
            f"snapshot saved, forecast archive failed: {type(exc).__name__}: {exc}"
        ) from exc
    return RefreshResult(snapshot, created, len(forecast.points), forecast.issued_at)
