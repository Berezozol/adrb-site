"""Template helpers of the core app."""

from __future__ import annotations

from django import template
from django.utils.safestring import SafeString, mark_safe

from apps.core.html import sanitize_html

register = template.Library()


@register.filter
def rich_text(value: object) -> SafeString:
    """Sanitise user-written HTML at output time (the only place that marks it safe)."""
    return mark_safe(sanitize_html(str(value or "")))  # noqa: S308 - sanitised by nh3
