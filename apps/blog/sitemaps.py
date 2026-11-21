from __future__ import annotations

from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.core.sitemaps import SiteUrlSitemap

from .models import Post
from .services import visible_posts


class PostsSitemap(SiteUrlSitemap):
    """Visible posts."""

    def items(self) -> QuerySet[Post]:
        return visible_posts(timezone.now())

    def lastmod(self, item: Post) -> Any:
        return item.updated_at
