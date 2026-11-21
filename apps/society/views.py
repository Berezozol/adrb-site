from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.core.context_processors import site_settings_for
from apps.core.models import SiteSettings

from .models import HistorySection, Meeting, Person, Telescope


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
