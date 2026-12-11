"""Inclusion tags: the single place where opening hours and prices are rendered."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from .. import services
from ..models import Telescope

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
def price_list(context: Context) -> dict[str, Any]:
    """Prices valid today, all categories."""
    groups, common_notes = services.split_common_notes(services.price_groups(timezone.localdate()))
    return {
        "price_groups": groups,
        "price_common_notes": common_notes,
        "is_summary": False,
        "prices_url": reverse("society:prices"),
        "site_settings": _site_settings(context),
    }


@register.inclusion_tag("society/_home_first_visit.html", takes_context=True)
def first_visit_block(context: Context) -> dict[str, Any]:
    """ "First visit" steps of the home page."""
    visit = services.first_visit(timezone.localdate())
    return {
        "address": _site_settings(context).address,
        "observatory": visit.observatory,
        "planetarium": visit.planetarium,
        "planetarium_price_note": visit.planetarium_price_note,
        "forecast_url": reverse("sky:forecast"),
    }


@register.inclusion_tag("society/_home_membership.html", takes_context=True)
def membership_block(context: Context) -> dict[str, Any]:
    """ "Become a member" block of the home page."""
    offer = services.membership_offer(timezone.localdate())
    site_settings = _site_settings(context)
    return {
        "membership": offer.membership,
        "phone": site_settings.phone,
        "phone_href": site_settings.phone_href,
        "email": site_settings.email,
        "prices_url": reverse("society:prices"),
    }


@register.inclusion_tag("society/_home_telescopes.html")
def home_telescopes_block() -> dict[str, Any]:
    """Telescope names of the home page, in the order of the telescopes page."""
    return {
        "telescopes": list(Telescope.objects.all()),
        "telescopes_url": reverse("society:telescopes"),
    }
