"""Domain rules of the society app: seasons, opening hours, price lists, formatting.

Single source for the home page, the footer and the pages (see the inclusion tags).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.utils.translation import pgettext_lazy

from apps.core.dates import format_day_month
from apps.core.models import SiteSettings

from .formatting import format_rsd, format_time_range, format_weekdays
from .models import OpeningHours, PriceItem
from .weekdays import Weekday

__all__ = [
    "FirstVisit",
    "HoursRow",
    "MembershipOffer",
    "NextOpening",
    "OpeningSession",
    "PriceGroup",
    "PriceRow",
    "VenueHours",
    "VisitFact",
    "first_visit",
    "format_rsd",
    "format_time_range",
    "format_weekdays",
    "hours_by_venue",
    "hours_for_day",
    "membership_offer",
    "next_opening",
    "next_opening_session",
    "observation_price",
    "price_groups",
    "season_for",
    "split_common_notes",
    "visit_facts",
    "weekday_accusative",
]

BELGRADE = ZoneInfo("Europe/Belgrade")
NEXT_OPENING_DAYS = 14
# An opening without a closing time counts as open for the evening forecast window (20:00-23:00).
# Also the source of ``apps.sky.services.DEFAULT_WINDOW_HOURS`` and the ``.ics`` DTEND.
OPEN_ENDED_SESSION = timedelta(hours=3)
# Accusative weekday names for "for Saturday" (literal calls, so makemessages extracts them).
_WEEKDAY_ACCUSATIVE = {
    1: pgettext_lazy("weekday, accusative", "Monday"),
    2: pgettext_lazy("weekday, accusative", "Tuesday"),
    3: pgettext_lazy("weekday, accusative", "Wednesday"),
    4: pgettext_lazy("weekday, accusative", "Thursday"),
    5: pgettext_lazy("weekday, accusative", "Friday"),
    6: pgettext_lazy("weekday, accusative", "Saturday"),
    7: pgettext_lazy("weekday, accusative", "Sunday"),
}


def weekday_accusative(day: date) -> str:
    """Weekday of ``day`` in the accusative, for "for Saturday" (sr: "за суботу")."""
    return str(_WEEKDAY_ACCUSATIVE[day.isoweekday()])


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


@dataclass(frozen=True)
class NextOpening:
    """The nearest observatory opening: today (not yet closed) or the next day with hours."""

    date: date
    is_today: bool
    weekday_label: str
    date_label: str
    time_label: str
    weekday_for_label: str = ""  # accusative, for "for Saturday" (sr: "за суботу")


@dataclass(frozen=True)
class VisitFact:
    """One venue in the "when and how much" block of the visit card."""

    venue: str
    venue_label: str
    days_label: str
    time_label: str
    price_label: str
    place: str = ""  # address of the venue (observatory: address, planetarium: its own)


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


def _day_hours(items: Sequence[OpeningHours], day: date) -> list[OpeningHours]:
    """Rows of ``items`` that apply on ``day`` (weekday and season), earliest opening first."""
    current = season_for(day)
    return sorted(
        (
            item
            for item in items
            if item.season in ("all", current) and day.isoweekday() in item.weekdays
        ),
        key=lambda item: (item.opens_at, item.order, item.pk),
    )


def _is_over(item: OpeningHours, local: datetime) -> bool:
    """True if today's session of ``item`` has ended at ``local`` (Belgrade time).

    Without a closing time the session is assumed to last ``OPEN_ENDED_SESSION``.
    """
    if item.closes_at is not None:
        return local.time() >= item.closes_at
    started = datetime.combine(local.date(), item.opens_at, BELGRADE)
    return local >= started + OPEN_ENDED_SESSION


def _find_opening(
    now: datetime, horizon_days: int = NEXT_OPENING_DAYS
) -> tuple[NextOpening, OpeningHours] | None:
    """Return the nearest observatory opening, or ``None`` if there is none in the horizon.

    Today counts until the closing time (or opening + ``OPEN_ENDED_SESSION`` when the closing
    time is unknown); otherwise the nearest following day within ``horizon_days`` is taken.
    Hours are read with one query.
    """
    local = now.astimezone(BELGRADE)
    items = list(OpeningHours.objects.filter(venue=OpeningHours.Venue.OBSERVATORY))
    for offset in range(horizon_days + 1):
        day = local.date() + timedelta(days=offset)
        rows = _day_hours(items, day)
        if offset == 0:
            rows = [r for r in rows if not _is_over(r, local)]
        if not rows:
            continue
        first = rows[0]
        weekday = Weekday(day.isoweekday())
        opening = NextOpening(
            date=day,
            is_today=offset == 0,
            weekday_label=str(weekday.label),
            weekday_for_label=str(_WEEKDAY_ACCUSATIVE[weekday.value]),
            date_label=format_day_month(day),
            time_label=f"{first.opens_at:%H:%M}",
        )
        return opening, first
    return None


def next_opening(now: datetime, horizon_days: int = NEXT_OPENING_DAYS) -> NextOpening | None:
    """Return the nearest observatory opening, or ``None`` if there is none in the horizon."""
    found = _find_opening(now, horizon_days)
    return found[0] if found else None


@dataclass(frozen=True)
class OpeningSession:
    """The nearest observatory evening as a time span (for the calendar file)."""

    date: date
    starts_at: datetime  # UTC
    ends_at: datetime  # UTC; opening + ``OPEN_ENDED_SESSION`` when the hours have no closing time
    note: str


def next_opening_session(
    now: datetime, horizon_days: int = NEXT_OPENING_DAYS
) -> OpeningSession | None:
    """The nearest observatory evening with its start, end and the hours note; ``None`` if none."""
    found = _find_opening(now, horizon_days)
    if found is None:
        return None
    opening, row = found
    start = datetime.combine(opening.date, row.opens_at, BELGRADE)
    end = (
        datetime.combine(opening.date, row.closes_at, BELGRADE)
        if row.closes_at is not None
        else start + OPEN_ENDED_SESSION
    )
    return OpeningSession(
        date=opening.date,
        starts_at=start.astimezone(UTC),
        ends_at=end.astimezone(UTC),
        note=row.note,
    )


def visit_facts(day: date, site_settings: SiteSettings | None = None) -> tuple[VisitFact, ...]:
    """Hours and the first valid price per venue (observatory, planetarium) for ``day``."""
    current = season_for(day)
    items = sorted(
        OpeningHours.objects.filter(season__in=["all", current]),
        key=lambda item: (item.order, item.pk),
    )
    prices = [item for item in PriceItem.objects.all() if item.is_active_on(day)]
    site = site_settings or SiteSettings.load()
    places: dict[str, str] = {
        OpeningHours.Venue.OBSERVATORY: str(site.address or ""),
        OpeningHours.Venue.PLANETARIUM: str(site.planetarium_address or ""),
    }
    facts: list[VisitFact] = []
    for venue in _VENUE_ORDER:
        rows = [item for item in items if item.venue == venue]
        if not rows:
            continue
        row = _row(rows[0], current)
        price = next(
            (p for p in prices if p.category == venue and p.price_rsd > 0),
            None,
        )
        facts.append(
            VisitFact(
                venue=venue,
                venue_label=row.venue_label,
                days_label=row.days_label,
                time_label=row.time_label,
                price_label=format_rsd(price.price_rsd) if price else "",
                place=places.get(venue, ""),
            )
        )
    return tuple(facts)


@dataclass(frozen=True)
class FirstVisit:
    """Data for the "first visit" steps of the home page."""

    observatory: HoursRow | None
    planetarium: HoursRow | None
    planetarium_price_note: str


@dataclass(frozen=True)
class MembershipOffer:
    """The membership price shown on the home page."""

    membership: PriceRow | None


def _price_row(item: PriceItem) -> PriceRow:
    return PriceRow(
        name=item.name,
        unit=item.unit,
        note=item.note,
        amount_label=format_rsd(item.price_rsd),
    )


def first_visit(day: date) -> FirstVisit:
    """First current-season hours row of the observatory and planetarium, planetarium price note."""
    rows = hours_for_day(day)
    observatory = next((r for r in rows if r.venue == OpeningHours.Venue.OBSERVATORY), None)
    planetarium = next((r for r in rows if r.venue == OpeningHours.Venue.PLANETARIUM), None)
    note = next(
        (
            item.note
            for item in PriceItem.objects.all()
            if item.category == PriceItem.Category.PLANETARIUM
            and item.price_rsd > 0
            and item.is_active_on(day)
        ),
        "",
    )
    return FirstVisit(observatory=observatory, planetarium=planetarium, planetarium_price_note=note)


def membership_offer(day: date) -> MembershipOffer:
    """First valid membership price (``None`` if there is none)."""
    membership = next(
        (
            item
            for item in PriceItem.objects.all()
            if item.category == PriceItem.Category.MEMBERSHIP and item.is_active_on(day)
        ),
        None,
    )
    return MembershipOffer(membership=_price_row(membership) if membership else None)


def observation_price(day: date) -> PriceRow | None:
    """First price of the observatory category valid on ``day`` and above zero, else ``None``."""
    for item in PriceItem.objects.filter(category=PriceItem.Category.OBSERVATORY):
        if item.price_rsd > 0 and item.is_active_on(day):
            return _price_row(item)
    return None


def split_common_notes(
    groups: Sequence[PriceGroup],
) -> tuple[list[PriceGroup], tuple[str, ...]]:
    """Move notes that repeat on two or more rows out of the rows.

    Returns the groups without those notes and the common notes in order of first appearance.
    Notes are compared after ``strip``; empty notes are ignored; single notes stay in their rows.
    """
    counts: dict[str, int] = {}
    for group in groups:
        for row in group.rows:
            note = row.note.strip()
            if note:
                counts[note] = counts.get(note, 0) + 1
    common = tuple(note for note, count in counts.items() if count >= 2)
    if not common:
        return list(groups), ()
    shared = set(common)
    result = [
        replace(
            group,
            rows=tuple(
                replace(row, note="") if row.note.strip() in shared else row for row in group.rows
            ),
        )
        for group in groups
    ]
    return result, common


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
