"""Inclusion tag for the home page: the strip of fresh Mars photos."""

from __future__ import annotations

from typing import Any

from django import template
from django.urls import reverse
from django.utils import timezone

from ..services import mars_home

register = template.Library()


@register.inclusion_tag("mars/_home_mars.html")
def mars_block() -> dict[str, Any]:
    """Up to four fresh photos with a link to the "Mars today" page."""
    return {
        "mars": mars_home(timezone.now()),
        "mars_url": reverse("mars:today"),
    }
