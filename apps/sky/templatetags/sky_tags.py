"""Inclusion tags for the home page: the observing forecast widget and the sky block."""

from __future__ import annotations

from typing import Any

from django import template
from django.urls import reverse
from django.utils import timezone

from ..services import forecast_overview
from ..tonight import sky_home

register = template.Library()


@register.inclusion_tag("sky/_home_forecast.html")
def forecast_block() -> dict[str, Any]:
    """Verdicts for the next observing days with a link to the detailed forecast."""
    return {
        "forecast": forecast_overview(timezone.now()),
        "forecast_url": reverse("sky:forecast"),
    }


@register.inclusion_tag("sky/_home_sky.html")
def sky_block() -> dict[str, Any]:
    """The sky of tonight (Moon, visible planets, darkness) with a link to the sky page."""
    return {"sky": sky_home(timezone.now()), "sky_url": reverse("sky:tonight")}
