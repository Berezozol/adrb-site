from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse, translate_url
from django.utils import translation
from django.utils.safestring import SafeString

from .models import SiteSettings
from .seo import absolute_url, canonical_path, jsonld_payload


def _organization_jsonld(request: HttpRequest, site_settings: SiteSettings) -> SafeString:
    """Organization JSON-LD, safe to embed inside <script type="application/ld+json">."""
    data: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": site_settings.society_name,
        "url": absolute_url(request, "/"),
    }
    optional = {
        "address": site_settings.address,
        "telephone": site_settings.phone,
        "email": site_settings.email,
    }
    data.update({key: value for key, value in optional.items() if value})
    return jsonld_payload(data)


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
    # A view may set a normalised path so that raw query values are not reflected in links.
    full_path = getattr(request, "language_switch_path", None) or request.get_full_path()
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
    path = canonical_path(request)
    alternate_links = [
        {"code": code, "url": absolute_url(request, translate_url(path, code))}
        for code, _name in settings.LANGUAGES
    ]
    try:
        rss_url = absolute_url(request, reverse("blog:rss"))
    except NoReverseMatch:
        rss_url = ""
    return {
        "rss_url": rss_url,
        "canonical_url": absolute_url(request, path),
        "alternate_links": alternate_links,
        "site_settings": site_settings,
        "language_urls": language_urls,
        "site_jsonld": _organization_jsonld(request, site_settings),
    }
