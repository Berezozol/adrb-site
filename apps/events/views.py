from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.core.context_processors import site_settings_for
from apps.core.dates import BELGRADE
from apps.core.language import content_language, current_language
from apps.core.models import SiteSettings
from apps.core.pagination import paginate
from apps.core.seo import absolute_url, jsonld_payload
from apps.core.visit import event_forecast, is_upcoming_observation
from apps.society.services import observation_price

from .calendar import event_location, google_calendar_url, ics_calendar
from .models import Event
from .services import past_events, upcoming_events, visible_events

ARCHIVE_PAGE_SIZE = 20
SUBSCRIPTION_PAST_DAYS = 365
META_DESCRIPTION_LENGTH = 160
# Same msgid as the description of events/list.html; used when an event has no text.
LIST_DESCRIPTION = _(
    "Lectures, courses, public observing and meetings of the Astronomical Society "
    "“Rudjer Bošković”."
)
SCHEMA_STATUS = {
    Event.Status.PUBLISHED: "https://schema.org/EventScheduled",
    Event.Status.CANCELLED: "https://schema.org/EventCancelled",
}


def _kind_filter(request: HttpRequest, base_url: str) -> tuple[str, list[dict[str, Any]]]:
    """Read ``?type=``; return the current kind ("" = all) and the filter links."""
    current = request.GET.get("type", "")
    if current and current not in Event.Kind.values:
        raise Http404("Unknown event type")
    kinds: list[dict[str, Any]] = [
        {"value": "", "label": _("All"), "url": base_url, "is_current": current == ""}
    ]
    kinds.extend(
        {
            "value": value,
            "label": label,
            "url": f"{base_url}?type={value}",
            "is_current": current == value,
        }
        for value, label in Event.Kind.choices
    )
    return current, kinds


def event_list(request: HttpRequest) -> HttpResponse:
    """Upcoming events with a filter by type and the calendar subscription block."""
    base_url = reverse("events:list")
    current_kind, kinds = _kind_filter(request, base_url)
    events = upcoming_events(timezone.now())
    if current_kind:
        events = events.filter(kind=current_kind)
    feed_url = absolute_url(request, reverse("events:calendar"))
    parts = urlsplit(feed_url)
    context = {
        "events": list(events),
        "kinds": kinds,
        "current_kind": current_kind,
        "calendar_feed_url": feed_url,
        "calendar_webcal_url": urlunsplit(parts._replace(scheme="webcal")),
    }
    return render(request, "events/list.html", context)


def event_archive(request: HttpRequest) -> HttpResponse:
    """Past events, newest first, 20 per page."""
    base_url = reverse("events:archive")
    current_kind, kinds = _kind_filter(request, base_url)
    events = past_events(timezone.now())
    if current_kind:
        events = events.filter(kind=current_kind)
    page_obj = paginate(request, events, ARCHIVE_PAGE_SIZE)
    context = {
        "page_obj": page_obj,
        "events": list(page_obj.object_list),
        "kinds": kinds,
        "current_kind": current_kind,
    }
    return render(request, "events/archive.html", context)


def _event_jsonld(
    request: HttpRequest, event: Event, location: str, site_settings: SiteSettings, url: str
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": str(event.title),
        "startDate": event.starts_at.astimezone(BELGRADE).isoformat(),
        "endDate": event.ends_at.astimezone(BELGRADE).isoformat(),
        "eventStatus": SCHEMA_STATUS[Event.Status(event.status)],
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "organizer": {
            "@type": "Organization",
            "name": str(site_settings.society_name),
            "url": absolute_url(request, "/"),
        },
        "url": url,
    }
    if event.summary_text:
        data["description"] = event.summary_text
    if location:
        data["location"] = {"@type": "Place", "name": location, "address": location}
    if event.price_rsd is not None:
        offer: dict[str, Any] = {
            "@type": "Offer",
            "price": str(event.price_rsd),
            "priceCurrency": "RSD",
            "url": event.safe_registration_url or url,
        }
        data["offers"] = offer
        if event.price_rsd == 0:
            data["isAccessibleForFree"] = True
    if event.cover:
        data["image"] = absolute_url(request, event.cover.url)
    return data


def event_detail(request: HttpRequest, slug: str) -> HttpResponse:
    """A single event with calendar buttons (only for upcoming, published events)."""
    event = get_object_or_404(visible_events(), slug=slug)
    site_settings = site_settings_for(request)
    language = current_language()
    location = event_location(event)
    url = absolute_url(request, event.get_absolute_url())
    google_url = ""
    ics_url = ""
    if event.shows_calendar_links:
        google_url = google_calendar_url(event, language=language, event_url=url)
        ics_url = reverse("events:event_ics", kwargs={"slug": event.slug})
    now = timezone.now()
    has_directions = site_settings.has_directions
    contact_url = reverse("society:contact")
    upcoming_observation = is_upcoming_observation(event, now)
    price = None
    if upcoming_observation and event.price_rsd is None:
        price = observation_price(event.starts_at.astimezone(BELGRADE).date())
    context = {
        "event": event,
        "is_upcoming_observation": upcoming_observation,
        "observation_price": price,
        "event_forecast": event_forecast(event, now),
        "contact_url": contact_url,
        "directions_url": f"{contact_url}#directions",
        "has_directions": has_directions,
        "event_location": location,
        "google_calendar_url": google_url,
        "ics_url": ics_url,
        "page_jsonld": jsonld_payload(_event_jsonld(request, event, location, site_settings, url)),
        "og_image_url": absolute_url(request, event.cover.url) if event.cover else "",
        "meta_description": Truncator(event.summary_text or str(LIST_DESCRIPTION)).chars(
            META_DESCRIPTION_LENGTH
        ),
    }
    return render(request, "events/detail.html", context)


def _calendar_response(body: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _event_url_builder(request: HttpRequest) -> Callable[[Event], str]:
    def build(event: Event) -> str:
        return absolute_url(request, event.get_absolute_url())

    return build


@require_safe
@cache_control(public=True, max_age=900)
def event_ics(request: HttpRequest, slug: str) -> HttpResponse:
    """``.ics`` file of one event (also for cancelled and past events)."""
    event = get_object_or_404(visible_events(), slug=slug)
    body = ics_calendar([event], language=current_language(), event_url=_event_url_builder(request))
    return _calendar_response(body, f"{event.slug}.ics")


@require_safe
@cache_control(public=True, max_age=900)
def calendar_feed(request: HttpRequest) -> HttpResponse:
    """Calendar subscription: visible events of the last 365 days and all future ones."""
    since = timezone.now() - timedelta(days=SUBSCRIPTION_PAST_DAYS)
    events = visible_events().filter(starts_at__gte=since).order_by("starts_at", "pk")
    language = current_language()
    with content_language(language):
        name = gettext("ADRB events")
    body = ics_calendar(
        events, language=language, event_url=_event_url_builder(request), calendar_name=name
    )
    return _calendar_response(body, "adrb-events.ics")
