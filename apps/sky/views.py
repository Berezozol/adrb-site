from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.blog.services import observation_posts_for_night

from .moon_month import moon_month
from .services import forecast_overview
from .tonight import sky_overview

META_DESCRIPTION = _(
    "Will the sky be clear in the next three nights? Observing forecast for the public "
    "observatory in Belgrade: clouds, wind, seeing and transparency."
)


def forecast(request: HttpRequest) -> HttpResponse:
    """Observing forecast for the next three nights (reads the database only)."""
    context = {
        "forecast": forecast_overview(timezone.now()),
        "meta_description": META_DESCRIPTION,
    }
    return render(request, "sky/forecast.html", context)


SKY_META_DESCRIPTION = _(
    "What can be seen tonight from the observatory in Belgrade: the Moon and its phase, "
    "the planets with their height and direction, and twilight times."
)


def tonight(request: HttpRequest) -> HttpResponse:
    """Sky of a night over Belgrade: twilight, the Moon and planets (reads the database only)."""
    now = timezone.now()
    overview = sky_overview(now, request.GET.get("datum"))
    # The language switcher must not reflect the raw ``datum`` value.
    request.language_switch_path = (  # type: ignore[attr-defined]
        request.path
        if overview.date_invalid or "datum" not in request.GET
        else f"{request.path}?datum={overview.date.isoformat()}"
    )
    context = {
        "sky": overview,
        "sky_observations": list(observation_posts_for_night(overview.date, now)),
        "moon_month": moon_month(overview.date),
        "meta_description": SKY_META_DESCRIPTION,
    }
    return render(request, "sky/tonight.html", context)
