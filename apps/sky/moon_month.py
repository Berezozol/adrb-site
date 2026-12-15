"""The lunar month: the Moon of the next 30 nights and the dates of the principal phases.

Reads ``SkyTonight`` rows only (written by ``refresh_sky``); nothing is calculated here except the
shape of the lit part of the disc, which the page draws as an SVG path (demo content
specification, 6.4; ADR 0016).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.utils.text import capfirst
from django.utils.translation import gettext, pgettext, pgettext_lazy

from apps.core.dates import BELGRADE
from apps.society.weekdays import Weekday

from .formatting import illumination_label, phase_label
from .models import MoonPhase, SkyTonight
from .night import night_date, round_to_minute

__all__ = [
    "MONTH_DAYS",
    "NEXT_PHASES",
    "MoonDay",
    "MoonMonthView",
    "moon_lit_path",
    "moon_month",
    "moon_waxing",
    "next_phases",
]

MONTH_DAYS = 30
NEXT_PHASES = 4
# The disc of the Moon in a 100 x 100 viewBox (the same as the sprite of the home page).
_CENTER = 50
_RADIUS = 44
_TOP = _CENTER - _RADIUS
_BOTTOM = _CENTER + _RADIUS

# Plain strings: an enum member hashes by its name, not by its value.
_WAXING = frozenset(
    {
        MoonPhase.WAXING_CRESCENT.value,
        MoonPhase.FIRST_QUARTER.value,
        MoonPhase.WAXING_GIBBOUS.value,
    }
)
_WANING = frozenset(
    {
        MoonPhase.WANING_GIBBOUS.value,
        MoonPhase.LAST_QUARTER.value,
        MoonPhase.WANING_CRESCENT.value,
    }
)

# Short month names (msgctxt "month, short"): "Dec" / "дец".
_SHORT_MONTHS = (
    pgettext_lazy("month, short", "Jan"),
    pgettext_lazy("month, short", "Feb"),
    pgettext_lazy("month, short", "Mar"),
    pgettext_lazy("month, short", "Apr"),
    pgettext_lazy("month, short", "May"),
    pgettext_lazy("month, short", "Jun"),
    pgettext_lazy("month, short", "Jul"),
    pgettext_lazy("month, short", "Aug"),
    pgettext_lazy("month, short", "Sep"),
    pgettext_lazy("month, short", "Oct"),
    pgettext_lazy("month, short", "Nov"),
    pgettext_lazy("month, short", "Dec"),
)


def _number(value: Decimal) -> str:
    """At most two decimals, no trailing zeros or point: ``41.36``, ``35.2``, ``22``."""
    text = f"{value:.2f}"
    return text.rstrip("0").rstrip(".")


def moon_lit_path(illumination: int, waxing: bool) -> str:
    """SVG path (viewBox 0 0 100 100) of the lit part of the Moon; empty at 0 %.

    The outer arc is the limb (right side when waxing, left when waning); the terminator is an
    ellipse arc with ``rx = r * |1 - 2k|`` for the illuminated fraction ``k``: a crescent below
    50 %, a gibbous Moon above it.
    """
    if not 0 <= illumination <= 100:
        raise ValueError(f"illumination must be 0..100, got {illumination}")
    if illumination == 0:
        return ""
    limb = 1 if waxing or illumination == 100 else 0
    start = f"M{_CENTER} {_TOP}A{_RADIUS} {_RADIUS} 0 0 {limb} {_CENTER} {_BOTTOM}"
    if illumination == 100:
        return f"{start}A{_RADIUS} {_RADIUS} 0 0 1 {_CENTER} {_TOP}Z"
    if illumination == 50:
        return f"{start}Z"
    radius_x = Decimal(_RADIUS * abs(100 - 2 * illumination)) / 100
    crescent = illumination < 50
    terminator = (0 if waxing else 1) if crescent else (1 if waxing else 0)
    return f"{start}A{_number(radius_x)} {_RADIUS} 0 0 {terminator} {_CENTER} {_TOP}Z"


def moon_waxing(phase: str, phase_at: datetime | None, night_date_: date) -> bool:
    """True if the Moon is waxing at the midnight after the evening of ``night_date_``.

    A phase between the principal ones tells it by name. A new or full Moon is a turning point:
    the Moon waxes after the new Moon and wanes after the full Moon, so it depends on whether the
    moment is before Belgrade midnight (the moment the illumination is taken at).
    """
    code = str(getattr(phase, "value", phase))
    if code in _WAXING:
        return True
    if code in _WANING:
        return False
    if phase_at is None:
        return True
    midnight = datetime.combine(night_date_ + timedelta(days=1), time(0), BELGRADE)
    happened = phase_at <= midnight
    return happened if code == MoonPhase.NEW_MOON.value else not happened


def _short_date(day: date) -> str:
    """ "23 Dec" / "23. дец"."""
    return pgettext("date, short", "%(day)s %(month)s") % {
        "day": day.day,
        "month": str(_SHORT_MONTHS[day.month - 1]),
    }


@dataclass(frozen=True, slots=True)
class MoonDay:
    """One night of the scale: the Moon's shape and, for a principal phase, its moment."""

    date: date
    date_label: str
    weekday_label: str
    phase: str
    phase_label: str
    illumination: int
    illumination_label: str
    waxing: bool
    lit_path: str
    is_principal: bool
    principal_at: datetime | None
    principal_label: str
    principal_when_label: str
    aria_label: str


@dataclass(frozen=True, slots=True)
class MoonMonthView:
    """The scale (``days``, by date) and the principal phases in it (``phases``, by time)."""

    start: date
    days: tuple[MoonDay, ...]
    phases: tuple[MoonDay, ...]


def _moon_day(row: SkyTonight) -> MoonDay:
    phase = str(row.moon_phase)
    illumination = int(row.moon_illumination)
    waxing = moon_waxing(phase, row.moon_phase_at, row.date)
    name = phase_label(phase)
    date_text = _short_date(row.date)
    principal_at: datetime | None = None
    principal_label = ""
    principal_when_label = ""
    if row.moon_phase_at is not None:
        principal_at = round_to_minute(row.moon_phase_at).astimezone(BELGRADE)
        when = {"date": _short_date(principal_at.date()), "time": f"{principal_at:%H:%M}"}
        principal_when_label = gettext("%(date)s at %(time)s") % when
        principal_label = gettext("%(phase)s: %(date)s at %(time)s") % {"phase": name, **when}
    if principal_label:
        aria_label = gettext("%(date)s: %(moment)s, %(percent)s%% lit") % {
            "date": date_text,
            "moment": principal_label,
            "percent": illumination,
        }
    else:
        aria_label = gettext("%(date)s: %(phase)s, %(percent)s%% lit") % {
            "date": date_text,
            "phase": name,
            "percent": illumination,
        }
    return MoonDay(
        date=row.date,
        date_label=date_text,
        weekday_label=capfirst(str(Weekday(row.date.isoweekday()).label)),
        phase=phase,
        phase_label=name,
        illumination=illumination,
        illumination_label=illumination_label(illumination),
        waxing=waxing,
        lit_path=moon_lit_path(illumination, waxing),
        is_principal=principal_at is not None,
        principal_at=principal_at,
        principal_label=principal_label,
        principal_when_label=principal_when_label,
        aria_label=aria_label,
    )


def moon_month(start: date) -> MoonMonthView | None:
    """The 30 nights from ``start`` (one query); only the nights that exist; ``None`` if none."""
    last = start + timedelta(days=MONTH_DAYS - 1)
    rows = (
        SkyTonight.objects.filter(date__gte=start, date__lte=last)
        .only("date", "moon_phase", "moon_phase_at", "moon_illumination")
        .order_by("date")
    )
    found = list(rows)
    if not found:
        return None
    days = tuple(_moon_day(row) for row in found)
    phases = tuple(
        sorted(
            (day for day in days if day.principal_at is not None),
            key=lambda day: day.principal_at or datetime.min.replace(tzinfo=BELGRADE),
        )
    )
    return MoonMonthView(start=start, days=days, phases=phases)


def next_phases(now: datetime) -> tuple[MoonDay, ...]:
    """The next four principal phases that have not happened yet (home page).

    Nights are taken from the one before the default night: a phase found early in the morning
    belongs to the previous night. Only moments from ``now`` on are kept.
    """
    view = moon_month(night_date(now) - timedelta(days=1))
    if view is None:
        return ()
    upcoming = [day for day in view.phases if day.principal_at and day.principal_at >= now]
    return tuple(upcoming[:NEXT_PHASES])
