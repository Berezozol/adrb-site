"""Domain rules of the society app: seasons, opening hours, price lists, formatting.

Single source for the home page, the footer and the pages (see the inclusion tags).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from .formatting import format_rsd, format_time_range, format_weekdays
from .models import OpeningHours, PriceItem

__all__ = [
    "HoursRow",
    "PriceGroup",
    "PriceRow",
    "VenueHours",
    "format_rsd",
    "format_time_range",
    "format_weekdays",
    "hours_by_venue",
    "hours_for_day",
    "price_groups",
    "season_for",
]

BELGRADE = ZoneInfo("Europe/Belgrade")
_VENUE_ORDER = [value for value, _label in OpeningHours.Venue.choices]
_SEASON_ORDER = [
    OpeningHours.Season.ALL_YEAR,
    OpeningHours.Season.WINTER,
    OpeningHours.Season.SUMMER,
]
_CATEGORY_ORDER = [value for value, _label in PriceItem.Category.choices]


@dataclass(frozen=True)
class HoursRow:
    venue: str
    venue_label: str
    season: str
    season_label: str
    days_label: str
    time_label: str
    note: str
    is_current: bool


@dataclass(frozen=True)
class VenueHours:
    venue: str
    venue_label: str
    rows: tuple[HoursRow, ...]


@dataclass(frozen=True)
class PriceRow:
    name: str
    unit: str
    note: str
    amount_label: str


@dataclass(frozen=True)
class PriceGroup:
    category: str
    label: str
    rows: tuple[PriceRow, ...]


def season_for(day: date) -> str:
    """Return "summer" if daylight saving time is in effect in Belgrade at noon of ``day``."""
    noon = datetime.combine(day, time(12), BELGRADE)
    return "summer" if noon.dst() else "winter"


def _row(item: OpeningHours, current_season: str) -> HoursRow:
    return HoursRow(
        venue=item.venue,
        venue_label=str(item.get_venue_display()),
        season=item.season,
        season_label=str(item.get_season_display()),
        days_label=format_weekdays(item.weekdays),
        time_label=format_time_range(item.opens_at, item.closes_at),
        note=item.note,
        is_current=item.season in ("all", current_season),
    )


def hours_for_day(day: date) -> list[HoursRow]:
    """Rows that apply on ``day``: venues in fixed order, then ``order``, ``pk``."""
    current = season_for(day)
    items = sorted(
        OpeningHours.objects.filter(season__in=["all", current]),
        key=lambda item: (_VENUE_ORDER.index(item.venue), item.order, item.pk),
    )
    return [_row(item, current) for item in items]


def hours_by_venue(day: date) -> list[VenueHours]:
    """All rows grouped by venue; inside a venue: season (all, winter, summer), order, pk."""
    current = season_for(day)
    items = sorted(
        OpeningHours.objects.all(),
        key=lambda item: (
            _VENUE_ORDER.index(item.venue),
            _SEASON_ORDER.index(OpeningHours.Season(item.season)),
            item.order,
            item.pk,
        ),
    )
    groups: list[VenueHours] = []
    for venue in _VENUE_ORDER:
        rows = tuple(_row(item, current) for item in items if item.venue == venue)
        if rows:
            groups.append(
                VenueHours(
                    venue=venue,
                    venue_label=str(OpeningHours.Venue(venue).label),
                    rows=rows,
                )
            )
    return groups


def price_groups(day: date, categories: Sequence[str] | None = None) -> list[PriceGroup]:
    """Prices valid on ``day`` grouped by category (fixed order; empty groups are skipped)."""
    items = [item for item in PriceItem.objects.all() if item.is_active_on(day)]
    groups: list[PriceGroup] = []
    for category in _CATEGORY_ORDER:
        if categories is not None and category not in categories:
            continue
        rows = tuple(
            PriceRow(
                name=item.name,
                unit=item.unit,
                note=item.note,
                amount_label=format_rsd(item.price_rsd),
            )
            for item in items
            if item.category == category
        )
        if rows:
            groups.append(
                PriceGroup(
                    category=category,
                    label=str(PriceItem.Category(category).label),
                    rows=rows,
                )
            )
    return groups
