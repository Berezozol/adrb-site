from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.urls import translate_url
from django.utils import translation
from django.utils.safestring import SafeString, mark_safe

from .models import SiteSettings


def _organization_jsonld(request: HttpRequest, site_settings: SiteSettings) -> SafeString:
    """Organization JSON-LD, safe to embed inside <script type="application/ld+json">."""
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": site_settings.society_name,
        "url": request.build_absolute_uri("/"),
    }
    optional = {
        "address": site_settings.address,
        "telephone": site_settings.phone,
        "email": site_settings.email,
    }
    data.update({key: value for key, value in optional.items() if value})
    payload = json.dumps(data, ensure_ascii=False)
    # Escape markup characters so the payload can never close the script element.
    payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(payload)  # noqa: S308 - escaped above


def site_settings_for(request: HttpRequest) -> SiteSettings:
    """Load SiteSettings once per request; views and the context processor share the instance."""
    cached: SiteSettings | None = getattr(request, "_site_settings", None)
    if cached is None:
        cached = SiteSettings.load()
        request._site_settings = cached  # type: ignore[attr-defined]
    return cached


def site(request: HttpRequest) -> dict[str, Any]:
    """Expose site settings and language-switcher data to every template."""
    current = getattr(request, "LANGUAGE_CODE", None) or translation.get_language()
    full_path = request.get_full_path()
    language_urls = [
        {
            "code": code,
            "name": name,
            "url": translate_url(full_path, code),
            "is_current": code == current,
        }
        for code, name in settings.LANGUAGES
    ]
    site_settings = site_settings_for(request)
    return {
        "site_settings": site_settings,
        "language_urls": language_urls,
        "site_jsonld": _organization_jsonld(request, site_settings),
    }
