"""Inclusion tag for the home page: the observing forecast widget."""

from __future__ import annotations

from typing import Any

from django import template
from django.urls import reverse
from django.utils import timezone

from ..services import forecast_overview

register = template.Library()


@register.inclusion_tag("sky/_home_forecast.html")
def forecast_block() -> dict[str, Any]:
    """Verdicts for the next observing days with a link to the detailed forecast."""
    return {
        "forecast": forecast_overview(timezone.now()),
        "forecast_url": reverse("sky:forecast"),
    }
