"""Automatic Latin slugs for models with a free-text title."""

from __future__ import annotations

from django.db import models

from .transliteration import slugify_sr

SLUG_BASE_LENGTH = 100


def slug_base(text: str, fallback: str, max_length: int = SLUG_BASE_LENGTH) -> str:
    """Latin slug of ``text`` cut to ``max_length`` without a hanging "-"; ``fallback`` if empty."""
    base = slugify_sr(text)[:max_length].strip("-")
    return base or fallback


def unique_slug(model: type[models.Model], slug: str, pk: object | None = None) -> str:
    """Return ``slug``, or ``slug-2``, ``slug-3`` ... if it is taken by another row."""
    manager = model._default_manager
    candidate = slug
    number = 2
    while manager.filter(slug=candidate).exclude(pk=pk).exists():
        candidate = f"{slug}-{number}"
        number += 1
    return candidate
