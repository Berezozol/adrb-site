"""Inclusion tag for the home page: the latest posts."""

from __future__ import annotations

from typing import Any

from django import template
from django.template.context import Context
from django.urls import reverse
from django.utils import timezone

from apps.core.models import SiteSettings

from ..services import visible_posts

register = template.Library()
HOME_POSTS = 3


@register.inclusion_tag("blog/_home_posts.html", takes_context=True)
def latest_posts_block(context: Context) -> dict[str, Any]:
    """Up to three latest visible posts with a link to the blog."""
    found = context.get("site_settings")
    result: dict[str, Any] = {
        "posts": list(visible_posts(timezone.now())[:HOME_POSTS]),
        "blog_url": reverse("blog:list"),
        "site_settings": found if isinstance(found, SiteSettings) else SiteSettings.load(),
    }
    request = context.get("request")
    if request is not None:
        result["request"] = request
    return result
