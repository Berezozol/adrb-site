"""Visibility rules of blog posts (single source for pages, RSS, sitemap and home page)."""

from __future__ import annotations

from datetime import datetime

from django.db.models import QuerySet

from .models import Post, Tag

__all__ = ["tags_with_posts", "visible_posts"]


def visible_posts(now: datetime) -> QuerySet[Post]:
    """Published posts whose publication time has come, newest first."""
    return Post.objects.filter(status=Post.Status.PUBLISHED, published_at__lte=now).order_by(
        "-published_at", "-pk"
    )


def tags_with_posts(now: datetime) -> QuerySet[Tag]:
    """Tags that have at least one visible post."""
    return Tag.objects.filter(
        posts__status=Post.Status.PUBLISHED, posts__published_at__lte=now
    ).distinct()
