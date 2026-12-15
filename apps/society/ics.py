"""Calendar file of the nearest public observing evening (hours, not an ``Event``).

Built like ``apps.events.calendar``: UTC times without ``VTIMEZONE``, UID per date, so adding
the file again updates the calendar entry instead of duplicating it.
"""

from __future__ import annotations

from datetime import UTC

from django.utils import timezone
from django.utils.translation import gettext
from icalendar import Calendar
from icalendar import Event as IcsEvent

from apps.core.language import content_language, localize_text
from apps.core.models import SiteSettings
from apps.events.calendar import ICS_UID_DOMAIN, PRODID, multi_line, single_line

from .services import OpeningSession

__all__ = ["session_ics", "session_uid"]


def session_uid(session: OpeningSession) -> str:
    """Stable UID of an observing evening: ``observing-20261218@adrb.org``."""
    return f"observing-{session.date:%Y%m%d}@{ICS_UID_DOMAIN}"


def session_ics(session: OpeningSession, *, language: str, home_url: str) -> bytes:
    """Build an iCalendar document (``METHOD:PUBLISH``) with one ``VEVENT`` for ``session``."""
    with content_language(language):
        summary = gettext("Public observing at the observatory")
        location = str(SiteSettings.load().address or "")
        note = str(session.note or "")
    description = f"{note}\n\n{home_url}" if note else home_url
    stamp = timezone.now().astimezone(UTC)
    item = IcsEvent()
    item.add("uid", session_uid(session))
    item.add("dtstamp", stamp)
    item.add("dtstart", session.starts_at.astimezone(UTC))
    item.add("dtend", session.ends_at.astimezone(UTC))
    item.add("summary", single_line(localize_text(summary, language)))
    if location:
        item.add("location", single_line(localize_text(location, language)))
    item.add("description", multi_line(localize_text(description, language)))
    item.add("url", single_line(home_url))
    calendar = Calendar()
    calendar.add("version", "2.0")
    calendar.add("prodid", PRODID)
    calendar.add("calscale", "GREGORIAN")
    calendar.add("method", "PUBLISH")
    calendar.add_component(item)
    return bytes(calendar.to_ical())
