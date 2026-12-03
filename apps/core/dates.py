"""Long date formatting shared by the society, events and blog apps."""

from __future__ import annotations

from datetime import date
from zoneinfo import ZoneInfo

from django.utils.translation import gettext, pgettext_lazy

BELGRADE = ZoneInfo("Europe/Belgrade")

# Month names are in the nominative case, lowercase in Serbian (msgctxt "month").
MONTHS = (
    pgettext_lazy("month", "January"),
    pgettext_lazy("month", "February"),
    pgettext_lazy("month", "March"),
    pgettext_lazy("month", "April"),
    pgettext_lazy("month", "May"),
    pgettext_lazy("month", "June"),
    pgettext_lazy("month", "July"),
    pgettext_lazy("month", "August"),
    pgettext_lazy("month", "September"),
    pgettext_lazy("month", "October"),
    pgettext_lazy("month", "November"),
    pgettext_lazy("month", "December"),
)


def format_day_month(day: date) -> str:
    """Format a date without the year: "4 December" / "4. децембар"."""
    return gettext("%(day)s %(month)s") % {
        "day": day.day,
        "month": str(MONTHS[day.month - 1]),
    }


def format_long_date(day: date) -> str:
    """Format a date as "28 November 2026" / "28. новембар 2026" (the year is always shown)."""
    return gettext("%(day)s %(month)s %(year)s") % {
        "day": day.day,
        "month": str(MONTHS[day.month - 1]),
        "year": day.year,
    }
