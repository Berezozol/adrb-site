"""Composition of the "Can I come?" answer on the home page.

Glues together the society (hours, prices), sky (forecast) and events apps; the inclusion
tag ``visit_answer`` stays thin and only calls ``build_visit_answer``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

from apps.core.models import SiteSettings
from apps.events.calendar import event_location
from apps.events.models import Event
from apps.events.services import upcoming_events
from apps.sky.formatting import pending_for_text, pending_tonight_text
from apps.sky.services import (
    DayForecast,
    forecast_available_from,
    forecast_pending,
    night_forecast,
)
from apps.sky.verdict import NO_DATA
from apps.society.services import (
    BELGRADE,
    NextOpening,
    VisitFact,
    next_opening,
    visit_facts,
    weekday_accusative,
)


@dataclass(frozen=True)
class VisitAnswer:
    opening: NextOpening | None
    forecast: DayForecast | None
    facts: tuple[VisitFact, ...]
    nearest: Event | None
    nearest_ongoing: bool
    # Why there is no verdict for the opening evening: the sentence and its kind
    # ("not_yet" | "unavailable"); both empty when the forecast has a verdict.
    forecast_note: str = ""
    forecast_pending: str = ""
    # True when the shown verdict was computed while a forecast source is stale.
    forecast_stale: bool = False
    # Place of the nearest event (its location, else the society address); "" without an event.
    nearest_place: str = ""


def _forecast_note(
    opening: NextOpening, forecast: DayForecast | None, now: datetime
) -> tuple[str, str]:
    """``(note, pending)`` for an opening evening without a verdict; ``("", "")`` otherwise."""
    if forecast is not None and forecast.state != NO_DATA:
        return "", ""
    pending = forecast_pending(opening.date, now.astimezone(BELGRADE).date())
    if opening.is_today:
        return pending_tonight_text(), pending
    first = forecast_available_from(opening.date)
    return pending_for_text(weekday_accusative(opening.date), pending, first), pending


@dataclass(frozen=True)
class EventForecast:
    """Forecast of the evening of an upcoming observation event.

    ``day`` is set when there is a verdict; otherwise ``note`` says why there is none.
    """

    day: DayForecast | None
    note: str = ""
    # True when the shown verdict was computed while a forecast source is stale.
    is_stale: bool = False


def is_upcoming_observation(event: Event, now: datetime) -> bool:
    """True for a published observation event that has not ended yet."""
    return (
        event.kind == Event.Kind.OBSERVATION
        and event.status == Event.Status.PUBLISHED
        and now < event.ends_at
    )


def event_forecast(event: Event, now: datetime) -> EventForecast | None:
    """The forecast block of an upcoming, published observation event; ``None`` for the rest."""
    if not is_upcoming_observation(event, now):
        return None
    night = event.starts_at.astimezone(BELGRADE).date()
    forecast = night_forecast(night, now)
    if forecast is not None and forecast.state != NO_DATA:
        return EventForecast(day=forecast, note="", is_stale=forecast.stale)
    pending = forecast_pending(night, now.astimezone(BELGRADE).date())
    note = pending_for_text(weekday_accusative(night), pending, forecast_available_from(night))
    return EventForecast(day=None, note=note)


def build_visit_answer(
    now: datetime,
    known: Mapping[date, DayForecast] | None = None,
    *,
    full: bool = True,
    with_forecast: bool = True,
    site_settings: SiteSettings | None = None,
) -> VisitAnswer | None:
    """Return the answer, or ``None`` when there is nothing to say (no hours, no facts).

    ``known`` holds nights the page has already computed; they are reused, not re-read.
    ``full=False`` skips the facts and the nearest event (the invitation needs only the opening).
    ``with_forecast=False`` does not read the forecast at all (``forecast`` is ``None`` and the
    forecast notes are empty).
    """
    opening = next_opening(now)
    facts = visit_facts(now.astimezone(BELGRADE).date(), site_settings) if full else ()
    if opening is None and (not full or not facts):
        return None
    forecast: DayForecast | None = None
    note, pending = "", ""
    if opening is not None and with_forecast:
        forecast = known.get(opening.date) if known else None
        if forecast is None:
            forecast = night_forecast(opening.date, now)
        note, pending = _forecast_note(opening, forecast, now)
    nearest = upcoming_events(now).exclude(status=Event.Status.CANCELLED).first() if full else None
    return VisitAnswer(
        opening=opening,
        forecast=forecast,
        facts=facts,
        nearest=nearest,
        nearest_ongoing=nearest is not None and nearest.starts_at <= now < nearest.ends_at,
        forecast_note=note,
        forecast_pending=pending,
        forecast_stale=forecast is not None and forecast.state != NO_DATA and forecast.stale,
        nearest_place=event_location(nearest, site_settings) if nearest is not None else "",
    )
