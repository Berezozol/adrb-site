"""RSS feed of the blog. The feed is built per request (addresses follow SITE_URL)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from django.contrib.syndication.views import Feed
from django.http import HttpRequest
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext

from apps.core.context_processors import site_settings_for
from apps.core.language import current_language, localize_text
from apps.core.seo import absolute_url

from .models import Post
from .services import post_author, visible_posts

FEED_SIZE = 20
# Characters that are not allowed in XML 1.0 (control characters except tab, LF, CR).
_XML_INVALID_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


class LatestPostsFeed(Feed):  # type: ignore[type-arg]
    """The latest visible posts; text is plain (no markup), so XML escaping is enough."""

    def __init__(self, request: HttpRequest) -> None:
        self.request = request
        self.site_language = current_language()

    def _text(self, text: object) -> str:
        return _XML_INVALID_RE.sub("", localize_text(str(text or ""), self.site_language)).strip()

    def title(self, obj: Any) -> str:
        name = site_settings_for(self.request).society_name
        return self._text(f"{name} — {gettext('Blog')}")

    def link(self, obj: Any) -> str:
        return absolute_url(self.request, reverse("blog:list"))

    def feed_url(self, obj: Any) -> str:
        return absolute_url(self.request, self.request.path)

    def description(self, obj: Any) -> str:
        return self._text(gettext("The oldest astronomical society in the Balkans"))

    def items(self, obj: Any) -> list[Post]:
        return list(visible_posts(timezone.now()).prefetch_related("tags")[:FEED_SIZE])

    def item_title(self, item: Post) -> str:
        return self._text(item.title)

    def item_description(self, item: Post) -> str:
        return self._text(item.excerpt_text)

    def item_link(self, item: Post) -> str:
        return absolute_url(self.request, item.get_absolute_url())

    def item_guid(self, item: Post) -> str:
        return self.item_link(item)

    def item_pubdate(self, item: Post) -> datetime:
        return item.published_at

    def item_updateddate(self, item: Post) -> datetime:
        return item.updated_at

    def item_author_name(self, item: Post) -> str | None:
        author = post_author(item)
        return self._text(author.name) or None if author else None

    def item_categories(self, item: Post) -> list[str]:
        return [self._text(tag.name) for tag in item.tags.all()]
