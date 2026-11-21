"""Sanitising of user-written HTML (articles, event descriptions) and plain-text extraction.

The white list equals the toolbar of the admin editor (see ``apps.core.admin_editor``): the
editor cannot produce anything the sanitiser would remove.
"""

from __future__ import annotations

import html as html_lib
import re

import nh3

ALLOWED_TAGS: frozenset[str] = frozenset(
    {"p", "br", "strong", "em", "a", "ul", "ol", "li", "h2", "h3", "blockquote"}
)
ALLOWED_ATTRIBUTES: dict[str, set[str]] = {"a": {"href"}}
ALLOWED_URL_SCHEMES: frozenset[str] = frozenset({"http", "https", "mailto", "tel"})
LINK_REL = "noopener noreferrer"

_BLOCK_TAGS_RE = re.compile(
    r"</?(?:p|br|li|ul|ol|h[1-6]|blockquote|div|tr|td|th|table)\b[^>]*>", re.IGNORECASE
)
# script and style elements are dropped with their content, like in sanitize_html.
_RAW_CONTENT_RE = re.compile(r"<(script|style)\b[^>]*>.*?(?:</\1\s*>|$)", re.IGNORECASE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]*>")
# Control characters except tab and newline (which count as whitespace).
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_SPACE_RE = re.compile(r"\s+")


def sanitize_html(html: str) -> str:
    """Return ``html`` reduced to the white list: tags, ``a[href]``, safe URL schemes.

    ``script`` and ``style`` are removed with their content; other forbidden tags are removed
    and their text stays. Links get ``rel="noopener noreferrer"``.
    """
    if not html:
        return ""
    return nh3.clean(
        html,
        tags=set(ALLOWED_TAGS),
        attributes={tag: set(attrs) for tag, attrs in ALLOWED_ATTRIBUTES.items()},
        url_schemes=set(ALLOWED_URL_SCHEMES),
        link_rel=LINK_REL,
        strip_comments=True,
    )


def plain_text(html: str) -> str:
    """Text of ``html`` without markup: entities decoded, control characters dropped.

    Block boundaries become spaces, runs of whitespace collapse to one space.
    """
    if not html:
        return ""
    text = _RAW_CONTENT_RE.sub(" ", html)
    text = _BLOCK_TAGS_RE.sub(" ", text)
    text = _TAG_RE.sub("", text)
    text = html_lib.unescape(text)
    text = _CONTROL_RE.sub("", text)
    return _SPACE_RE.sub(" ", text).strip()
