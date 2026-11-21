"""Inclusion tags: the single place where opening hours and prices are rendered."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from .. import services

register = template.Library()


def _site_settings(context: Context) -> SiteSettings:
    found = context.get("site_settings")
    return found if isinstance(found, SiteSettings) else SiteSettings.load()


@register.inclusion_tag("society/_opening_hours_summary.html", takes_context=True)
def opening_hours_summary(context: Context) -> dict[str, Any]:
    """Opening hours that apply today (home page, footer, contact page)."""
    return {
        "hours_rows": services.hours_for_day(timezone.localdate()),
        "site_settings": _site_settings(context),
    }


@register.inclusion_tag("society/_opening_hours_full.html", takes_context=True)
def opening_hours_full(context: Context) -> dict[str, Any]:
    """All opening hours grouped by venue and season (schedule page)."""
    return {
        "venues": services.hours_by_venue(timezone.localdate()),
        "site_settings": _site_settings(context),
    }


@register.inclusion_tag("society/_price_list.html", takes_context=True)
def price_list(context: Context, categories: str = "") -> dict[str, Any]:
    """Prices valid today; ``"observatory,planetarium"`` limits the categories (summary mode)."""
    wanted = [part.strip() for part in categories.split(",") if part.strip()]
    return {
        "price_groups": services.price_groups(timezone.localdate(), wanted or None),
        "is_summary": bool(wanted),
        "prices_url": reverse("society:prices"),
        "site_settings": _site_settings(context),
    }
