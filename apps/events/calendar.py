"""Calendar output of events: ``.ics`` files and "Add to Google Calendar" links.

Times are written in UTC (``...Z``) without ``VTIMEZONE``: events do not repeat, so an instant
is unambiguous and every client shows it in the user's own time zone.

For ``sr-latn`` the content is read in Serbian Cyrillic and transliterated here, because the
Latin-script middleware only handles HTML.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from urllib.parse import quote, urlencode

from django.utils import timezone
from django.utils.translation import gettext
from icalendar import Calendar
from icalendar import Event as IcsEvent

from apps.core.language import content_language, localize_text
from apps.core.models import SiteSettings

from .models import Event

__all__ = [
    "ICS_UID_DOMAIN",
    "event_details_text",
    "event_location",
    "event_title",
    "google_calendar_url",
    "ics_calendar",
    "ics_uid",
    "ics_utc",
]

ICS_UID_DOMAIN = "adrb.org"
GOOGLE_CALENDAR_URL = "https://calendar.google.com/calendar/render"
PRODID = "-//ADRB//adrb-site//EN"
TIMEZONE_NAME = "Europe/Belgrade"

# Runs of control characters (CR, LF, tab, ...) in single-line fields become one space.
_CONTROL_RUN_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]+")
# Unicode line breaks (NEL, LS, PS) count as line breaks in multi-line text.
_UNICODE_BREAK_RE = re.compile(r"[\x85\u2028\u2029]")
# Control characters other than a line break are dropped from multi-line text.
_TEXT_CONTROL_RE = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f]")


def ics_utc(moment: datetime) -> str:
    """Format a moment as iCalendar UTC time: ``20270328T170000Z``."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def ics_uid(event: Event) -> str:
    """Stable calendar UID of an event (survives slug, host and database changes)."""
    return f"{event.uid}@{ICS_UID_DOMAIN}"


def single_line(text: str) -> str:
    return _CONTROL_RUN_RE.sub(" ", text).strip()


def multi_line(text: str) -> str:
    text = _UNICODE_BREAK_RE.sub("\n", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return _TEXT_CONTROL_RE.sub("", text)


def event_location(event: Event, site_settings: SiteSettings | None = None) -> str:
    """The event's place in the active language; the society's address if it has none."""
    location = str(event.location or "")
    if location:
        return location
    return str((site_settings or SiteSettings.load()).address or "")


def event_title(event: Event) -> str:
    """The event's title in the active language."""
    return str(event.title or "")


def event_details_text(event: Event, *, language: str, event_url: str) -> str:
    """Description for calendars: the summary, a blank line and the address of the event page."""
    with content_language(language):
        summary = event.summary_text
    text = f"{summary}\n\n{event_url}" if summary else event_url
    return localize_text(text, language)


def google_calendar_url(event: Event, *, language: str, event_url: str) -> str:
    """Link that opens Google Calendar's "new event" form filled in from ``event``."""
    with content_language(language):
        title = event_title(event)
        location = event_location(event)
    params = [
        ("action", "TEMPLATE"),
        ("text", localize_text(title, language)),
        ("dates", f"{ics_utc(event.starts_at)}/{ics_utc(event.ends_at)}"),
        ("details", event_details_text(event, language=language, event_url=event_url)),
        ("location", localize_text(location, language)),
        ("ctz", TIMEZONE_NAME),
    ]
    query = urlencode([(k, v) for k, v in params if v], quote_via=quote, safe="/")
    return f"{GOOGLE_CALENDAR_URL}?{query}"


def _ics_event(event: Event, *, language: str, event_url: str, stamp: datetime) -> IcsEvent:
    cancelled = event.status == Event.Status.CANCELLED
    with content_language(language):
        title = event_title(event)
        if cancelled:
            title = gettext("Cancelled: %(title)s") % {"title": title}
        location = event_location(event)
    item = IcsEvent()
    item.add("uid", ics_uid(event))
    item.add("dtstamp", stamp)
    item.add("dtstart", event.starts_at.astimezone(UTC))
    item.add("dtend", event.ends_at.astimezone(UTC))
    item.add("summary", single_line(localize_text(title, language)))
    location_text = single_line(localize_text(location, language))
    if location_text:
        item.add("location", location_text)
    description = event_details_text(event, language=language, event_url=event_url)
    item.add("description", multi_line(description))
    item.add("url", single_line(event_url))
    item.add("status", "CANCELLED" if cancelled else "CONFIRMED")
    item.add("sequence", event.sequence)
    if event.updated_at is not None:
        item.add("last-modified", event.updated_at.astimezone(UTC))
    return item


def ics_calendar(
    events: Iterable[Event],
    *,
    language: str,
    event_url: Callable[[Event], str],
    calendar_name: str | None = None,
) -> bytes:
    """Build an iCalendar document (``METHOD:PUBLISH``) with one ``VEVENT`` per event."""
    calendar = Calendar()
    calendar.add("version", "2.0")
    calendar.add("prodid", PRODID)
    calendar.add("calscale", "GREGORIAN")
    calendar.add("method", "PUBLISH")
    if calendar_name:
        calendar.add("x-wr-calname", single_line(localize_text(calendar_name, language)))
        calendar.add("x-wr-timezone", TIMEZONE_NAME)
    stamp = timezone.now().astimezone(UTC)
    for event in events:
        calendar.add_component(
            _ics_event(event, language=language, event_url=event_url(event), stamp=stamp)
        )
    return bytes(calendar.to_ical())
