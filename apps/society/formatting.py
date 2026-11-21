"""Pure formatting helpers (days, time ranges, amounts).

Kept free of model imports so models can use them in ``__str__`` and properties;
``apps.society.services`` re-exports them as the public API.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import time

from django.utils.text import capfirst
from django.utils.translation import gettext as _

from .weekdays import Weekday

EN_DASH = "\u2013"


def format_weekdays(days: Iterable[int]) -> str:
    """Format ISO weekdays: "Friday and Saturday", "Monday–Friday", "Monday, Wed and Friday"."""
    ordered = sorted(set(days))
    if not ordered:
        return ""
    names = [str(Weekday(day).label) for day in ordered]
    if len(ordered) == 1:
        text = names[0]
    elif len(ordered) == 2:
        text = _("%(first)s and %(last)s") % {"first": names[0], "last": names[1]}
    elif ordered == list(range(ordered[0], ordered[0] + len(ordered))):
        text = f"{names[0]}{EN_DASH}{names[-1]}"
    else:
        text = _("%(first)s and %(last)s") % {
            "first": ", ".join(names[:-1]),
            "last": names[-1],
        }
    return capfirst(text)


def format_time_range(opens_at: time, closes_at: time | None) -> str:
    """Format "20:00–22:00", or "from 19:00" when the closing time is unknown."""
    start = f"{opens_at:%H:%M}"
    if closes_at is None:
        return _("from %(time)s") % {"time": start}
    return f"{start}{EN_DASH}{closes_at:%H:%M}"


def format_rsd(amount: int) -> str:
    """Format a price in dinars: "100 RSD" / "100 дин."; zero means "free"."""
    if amount == 0:
        return _("free")
    return _("%(amount)s RSD") % {"amount": amount}
