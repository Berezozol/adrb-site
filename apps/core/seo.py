"""Absolute addresses, canonical paths and JSON-LD helpers shared by all pages."""

from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.utils.safestring import SafeString, mark_safe


def absolute_url(request: HttpRequest, path: str) -> str:
    """Absolute address of ``path``: ``settings.SITE_URL`` if set, else the request's origin."""
    site_url = str(getattr(settings, "SITE_URL", "") or "")
    if site_url:
        return site_url.rstrip("/") + "/" + path.lstrip("/")
    return request.build_absolute_uri(path)


def canonical_path(request: HttpRequest) -> str:
    """Path of the current page; the query is dropped except for ``page`` >= 2."""
    path = request.path
    page = request.GET.get("page", "")
    if page.isascii() and page.isdecimal() and len(page) <= 6 and int(page) >= 2:
        return f"{path}?page={int(page)}"
    return path


def jsonld_payload(data: dict[str, Any]) -> SafeString:
    """Serialise ``data`` for <script type="application/ld+json"> so it cannot close the tag."""
    payload = json.dumps(data, ensure_ascii=False)
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(payload)  # noqa: S308 - markup characters are escaped above
