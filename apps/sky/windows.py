"""Observing window and the forecast points expected inside it (pure, no database)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

__all__ = ["Window", "expected_hours", "expected_points"]

# A 7Timer point stands for the 3 hours around it: +-1.5 h.
_SEVENTIMER_HALF_STEP = timedelta(minutes=90)
_SEVENTIMER_STEP_HOURS = 3


@dataclass(frozen=True, slots=True)
class Window:
    """Observing window; both ends are aware UTC datetimes (``end`` may be on the next day)."""

    start: datetime
    end: datetime


def expected_hours(window: Window) -> list[datetime]:
    """Whole UTC hours from the start of the hour containing ``start`` to that of ``end``."""
    hour = window.start.replace(minute=0, second=0, microsecond=0)
    last = window.end.replace(minute=0, second=0, microsecond=0)
    hours: list[datetime] = []
    while hour <= last:
        hours.append(hour)
        hour += timedelta(hours=1)
    return hours


def expected_points(window: Window) -> list[datetime]:
    """UTC hours divisible by 3 with ``start - 90 min < t < end + 90 min`` (7Timer grid)."""
    low = window.start - _SEVENTIMER_HALF_STEP
    high = window.end + _SEVENTIMER_HALF_STEP
    first = low.replace(minute=0, second=0, microsecond=0)
    first -= timedelta(hours=first.hour % _SEVENTIMER_STEP_HOURS)
    points: list[datetime] = []
    moment = first
    while moment < high:
        if moment > low:
            points.append(moment)
        moment += timedelta(hours=_SEVENTIMER_STEP_HOURS)
    return points
