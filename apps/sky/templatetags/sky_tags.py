"""Inclusion tags for the home page: the observing forecast widget and the sky block."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from ..moon_month import next_phases
from ..services import forecast_home_for_request
from ..tonight import sky_home

register = template.Library()


@register.inclusion_tag("sky/_home_forecast.html", takes_context=True)
def forecast_block(context: Context) -> dict[str, Any]:
    """Verdicts for the next nights with a link to the detailed forecast.

    Passes ``site_settings`` on (the phone of the "ask by phone" line).
    """
    found = context.get("site_settings")
    result: dict[str, Any] = {
        "forecast": forecast_home_for_request(context.get("request")),
        "forecast_url": reverse("sky:forecast"),
        "site_settings": found if isinstance(found, SiteSettings) else SiteSettings.load(),
    }
    request = context.get("request")
    if request is not None:
        result["request"] = request
    return result


@register.inclusion_tag("sky/_home_sky.html")
def sky_block() -> dict[str, Any]:
    """The sky of tonight (Moon, visible planets, darkness) with a link to the sky page."""
    now = timezone.now()
    return {
        "sky": sky_home(now),
        "sky_url": reverse("sky:tonight"),
        "moon_next": next_phases(now),
    }
