"""Composition of the "Can I come?" answer on the home page.

Glues together the society (hours, prices), sky (forecast) and events apps; the inclusion
tag ``visit_answer`` stays thin and only calls ``build_visit_answer``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from apps.events.models import Event
from apps.events.services import upcoming_events
from apps.sky.services import DayForecast, forecast_overview
from apps.society.services import (
    BELGRADE,
    NextOpening,
    VisitFact,
    next_opening,
    visit_facts,
)


@dataclass(frozen=True)
class VisitAnswer:
    opening: NextOpening | None
    forecast: DayForecast | None
    facts: tuple[VisitFact, ...]
    nearest: Event | None
    nearest_ongoing: bool


def build_visit_answer(now: datetime) -> VisitAnswer | None:
    """Return the answer, or ``None`` when there is nothing to say (no hours, no facts)."""
    opening = next_opening(now)
    facts = visit_facts(now.astimezone(BELGRADE).date())
    if opening is None and not facts:
        return None
    forecast: DayForecast | None = None
    if opening is not None:
        forecast = next(
            (day for day in forecast_overview(now).days if day.date == opening.date),
            None,
        )
    nearest = upcoming_events(now).exclude(status=Event.Status.CANCELLED).first()
    return VisitAnswer(
        opening=opening,
        forecast=forecast,
        facts=facts,
        nearest=nearest,
        nearest_ongoing=nearest is not None and nearest.starts_at <= now < nearest.ends_at,
    )
