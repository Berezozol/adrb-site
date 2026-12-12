"""Inclusion tag for the home page: the strip of fresh Mars photos."""

from __future__ import annotations

from typing import Any

from django import template
from django.urls import reverse
from django.utils import timezone
from django.utils.html import conditional_escape
from django.utils.safestring import SafeString, mark_safe

from ..services import mars_home

register = template.Library()


@register.filter
def credit_breaks(value: object) -> SafeString:
    """Escape a credit line and allow a line break after every ``/`` (``<wbr>``)."""
    if value is None:
        return mark_safe("")
    return mark_safe(str(conditional_escape(str(value))).replace("/", "/<wbr>"))  # noqa: S308


@register.inclusion_tag("mars/_home_mars.html")
def mars_block() -> dict[str, Any]:
    """Up to four fresh photos with a link to the "Mars today" page."""
    return {
        "mars": mars_home(timezone.now()),
        "mars_url": reverse("mars:today"),
    }
