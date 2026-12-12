"""Visibility rules of blog posts (single source for pages, RSS, sitemap and home page)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import QuerySet
from django.utils.translation import gettext

from apps.core.language import current_language
from apps.core.transliteration import cyr_to_lat

from .models import Post, Tag

__all__ = [
    "PostAuthor",
    "observation_posts",
    "observation_posts_for_night",
    "post_author",
    "tags_with_posts",
    "visible_posts",
]


@dataclass(frozen=True, slots=True)
class PostAuthor:
    """Author as shown to visitors: ``label`` is "Name Surname (role)" or just the name."""

    name: str
    role: str
    label: str


def visible_posts(now: datetime) -> QuerySet[Post]:
    """Published posts whose publication time has come, newest first."""
    return (
        Post.objects.filter(status=Post.Status.PUBLISHED, published_at__lte=now)
        .select_related("author__profile")
        .order_by("-published_at", "-pk")
    )


def observation_posts(now: datetime) -> QuerySet[Post]:
    """Visible posts about an observing, the latest observing night first."""
    return (
        visible_posts(now)
        .filter(observed_night__isnull=False)
        .order_by("-observed_night", "-published_at", "-pk")
    )


def observation_posts_for_night(day: date, now: datetime) -> QuerySet[Post]:
    """Visible posts about the observing of one night, newest first."""
    return visible_posts(now).filter(observed_night=day).order_by("-published_at", "-pk")


def tags_with_posts(now: datetime) -> QuerySet[Tag]:
    """Tags that have at least one visible post."""
    return Tag.objects.filter(
        posts__status=Post.Status.PUBLISHED, posts__published_at__lte=now
    ).distinct()


def post_author(post: Post) -> PostAuthor | None:
    """Author of a post by the rules of docs/proposals/stage-r4.md, section 6.6.

    The login is never shown. Serbian Latin is made by transliterating the response, so it reads
    the Cyrillic values; English writes the name in Latin and takes the role only from ``role_en``.
    """
    language = current_language()
    english = language == "en"
    user = post.author
    if user is None:
        guest = str(post.author_name or "").strip()
        return PostAuthor(name=guest, role="", label=guest) if guest else None
    first = str(user.first_name or "").strip()
    last = str(user.last_name or "").strip()
    if not first or not last:
        return None
    name = f"{first} {last}"
    if english:
        name = cyr_to_lat(name)
    try:
        profile = user.profile
    except ObjectDoesNotExist:
        profile = None
    role = ""
    if profile is not None:
        # role_en / role_sr are added by modeltranslation, which mypy cannot see.
        translated: Any = profile
        raw_role: str | None = translated.role_en if english else translated.role_sr
        role = str(raw_role or "").strip()
    label = gettext("%(name)s (%(role)s)") % {"name": name, "role": role} if role else name
    return PostAuthor(name=name, role=role, label=label)
