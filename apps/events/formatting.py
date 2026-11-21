"""Event time formatting. Times are stored in UTC and always shown in Belgrade time."""

from __future__ import annotations

from datetime import datetime

from django.utils.text import capfirst

from apps.core.dates import BELGRADE, format_long_date
from apps.society.weekdays import Weekday

EN_DASH = "–"


def format_event_when(starts_at: datetime, ends_at: datetime) -> str:
    """Format an event interval in Belgrade time.

    One local day: "Saturday, 28 November 2026, 19:00–21:00" (weekday capitalised, no spaces
    around the dash). Several days: "27 November 2026, 18:00 – 29 November 2026, 14:00".
    """
    start = starts_at.astimezone(BELGRADE)
    end = ends_at.astimezone(BELGRADE)
    if start.date() == end.date():
        weekday = capfirst(str(Weekday(start.isoweekday()).label))
        return f"{weekday}, {format_long_date(start.date())}, {start:%H:%M}{EN_DASH}{end:%H:%M}"
    return (
        f"{format_long_date(start.date())}, {start:%H:%M} {EN_DASH} "
        f"{format_long_date(end.date())}, {end:%H:%M}"
    )
