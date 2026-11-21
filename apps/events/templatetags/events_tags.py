"""Inclusion tag for the home page: the nearest events."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from ..services import upcoming_events

register = template.Library()
HOME_EVENTS = 3


@register.inclusion_tag("events/_home_events.html", takes_context=True)
def upcoming_events_block(context: Context) -> dict[str, Any]:
    """Up to three nearest events with links to the list and the archive."""
    found = context.get("site_settings")
    result: dict[str, Any] = {
        "events": list(upcoming_events(timezone.now())[:HOME_EVENTS]),
        "events_url": reverse("events:list"),
        "archive_url": reverse("events:archive"),
        "site_settings": found if isinstance(found, SiteSettings) else SiteSettings.load(),
    }
    request = context.get("request")
    if request is not None:
        result["request"] = request
    return result
