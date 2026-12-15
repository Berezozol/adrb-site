from __future__ import annotations

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe

from apps.core.context_processors import site_settings_for
from apps.core.language import current_language
from apps.core.models import SiteSettings
from apps.core.seo import absolute_url

from .ics import session_ics
from .models import HistorySection, Meeting, Person, Telescope
from .services import next_opening_session


def about(request: HttpRequest) -> HttpResponse:
    """History of the society and its people, grouped by role."""
    people = Person.objects.all()
    context = {
        "history_sections": HistorySection.objects.all(),
        "founders": people.filter(role=Person.Role.FOUNDER),
        "presidents": people.filter(role=Person.Role.PRESIDENT),
        "board_members": people.filter(role=Person.Role.BOARD),
    }
    return render(request, "society/about.html", context)


def telescopes(request: HttpRequest) -> HttpResponse:
    """The society's telescopes."""
    return render(request, "society/telescopes.html", {"telescopes": Telescope.objects.all()})


def prices(request: HttpRequest) -> HttpResponse:
    """Price list (rendered by the ``price_list`` tag)."""
    return render(request, "society/prices.html")


def schedule(request: HttpRequest) -> HttpResponse:
    """Opening hours (``opening_hours_full`` tag) and regular meetings."""
    return render(request, "society/schedule.html", {"meetings": Meeting.objects.all()})


def _map_url(site_settings: SiteSettings) -> str:
    lat, lon = site_settings.observatory_lat, site_settings.observatory_lon
    if not lat and not lon:
        return ""
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=17/{lat}/{lon}"


def contact(request: HttpRequest) -> HttpResponse:
    """Contact details and a link to the map."""
    return render(
        request, "society/contact.html", {"map_url": _map_url(site_settings_for(request))}
    )


@require_safe
@cache_control(public=True, max_age=900)
def visit_ics(request: HttpRequest) -> HttpResponse:
    """``.ics`` file of the nearest public observing evening (404 without observatory hours)."""
    session = next_opening_session(timezone.now())
    if session is None:
        raise Http404("No observatory opening ahead")
    body = session_ics(
        session,
        language=current_language(),
        home_url=absolute_url(request, reverse("home")),
    )
    response = HttpResponse(body, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="posmatranje-{session.date:%Y-%m-%d}.ics"'
    )
    return response
