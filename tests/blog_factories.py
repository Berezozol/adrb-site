"""Builders for blog tests (data is created in tests, never from content/)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from apps.blog.models import Post, Tag
from tests.events_factories import NOW


def make_tag(**kwargs: Any) -> Tag:
    defaults: dict[str, Any] = {"name_sr": "Марс", "name_en": "Mars"}
    return Tag.objects.create(**{**defaults, **kwargs})


def make_post(*, tags: list[Tag] | None = None, **kwargs: Any) -> Post:
    defaults: dict[str, Any] = {
        "title_sr": "Вест",
        "title_en": "News item",
        "kind": "news",
        "status": "published",
        "published_at": NOW - timedelta(hours=1),
        "body_sr": "<p>Текст</p>",
        "body_en": "<p>Text</p>",
    }
    post = Post.objects.create(**{**defaults, **kwargs})
    if tags:
        post.tags.set(tags)
    return post
