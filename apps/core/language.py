"""Site language codes for output that is not HTML (calendars, RSS, links).

The site has three languages: ``sr`` (Cyrillic), ``sr-latn`` (Latin, made by transliteration)
and ``en``. Content exists only in ``sr`` and ``en``; for ``sr-latn`` it is read in ``sr`` and
transliterated by the code that builds the response (the middleware only handles HTML).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from django.utils import translation

from .transliteration import cyr_to_lat

LATIN = "sr-latn"


def normalize_language(code: str | None) -> str:
    """Map any language code to one of ``sr``, ``sr-latn``, ``en`` (default ``sr``)."""
    lowered = (code or "").lower().replace("_", "-")
    if lowered == LATIN or lowered.startswith("sr-latn"):
        return LATIN
    if lowered.startswith("en"):
        return "en"
    return "sr"


def current_language() -> str:
    """The active site language as one of ``sr``, ``sr-latn``, ``en``."""
    return normalize_language(translation.get_language())


@contextmanager
def content_language(code: str) -> Iterator[None]:
    """Activate the language used to read content and messages (``sr`` for ``sr-latn``)."""
    language = normalize_language(code)
    with translation.override("sr" if language == LATIN else language):
        yield


def localize_text(text: str, code: str) -> str:
    """Transliterate ``text`` to Latin if ``code`` is ``sr-latn``; otherwise return it unchanged."""
    return cyr_to_lat(text) if normalize_language(code) == LATIN else text
