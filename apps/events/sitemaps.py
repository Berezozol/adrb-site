"""Sitemap sections (SITE_URL aware, x-default = default language)."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.core.sitemaps import SiteUrlSitemap

from .models import Event
from .services import visible_events


class EventsSitemap(SiteUrlSitemap):
    """Published and cancelled events."""

    def items(self) -> QuerySet[Event]:
        return visible_events().order_by("starts_at", "pk")

    def lastmod(self, item: Event) -> Any:
        return item.updated_at
