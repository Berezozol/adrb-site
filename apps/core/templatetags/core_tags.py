"""Template helpers of the core app."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import SafeString, mark_safe

from apps.core.html import sanitize_html
from apps.core.models import SiteSettings
from apps.core.visit import build_visit_answer

register = template.Library()


@register.filter
def rich_text(value: object) -> SafeString:
    """Sanitise user-written HTML at output time (the only place that marks it safe)."""
    return mark_safe(sanitize_html(str(value or "")))  # noqa: S308 - sanitised by nh3


@register.inclusion_tag("components/visit_answer.html", takes_context=True)
def visit_answer(context: Context) -> dict[str, Any]:
    """The "Can I come?" card of the home page: next opening, forecast, facts, nearest event."""
    found = context.get("site_settings")
    site_settings = found if isinstance(found, SiteSettings) else SiteSettings.load()
    result: dict[str, Any] = {
        "answer": build_visit_answer(timezone.now()),
        "phone": site_settings.phone,
        "phone_href": site_settings.phone_href,
        "contact_url": reverse("society:contact"),
    }
    request = context.get("request")
    if request is not None:
        result["request"] = request
    return result
