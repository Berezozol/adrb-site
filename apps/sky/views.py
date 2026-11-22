from __future__ import annotations

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .services import forecast_overview

META_DESCRIPTION = _(
    "Will the sky be clear on Friday and Saturday? Observing forecast for the public "
    "observatory in Belgrade: clouds, wind, seeing and transparency."
)


def forecast(request: HttpRequest) -> HttpResponse:
    """Observing forecast for the next Friday and Saturday (reads the database only)."""
    context = {
        "forecast": forecast_overview(timezone.now()),
        "meta_description": META_DESCRIPTION,
    }
    return render(request, "sky/forecast.html", context)
