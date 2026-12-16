"""Shared base class for the project's model admins: Unfold theme + modeltranslation tabs."""

from __future__ import annotations

from typing import Any

from django.http import HttpRequest, HttpResponse
from django.middleware.csp import get_nonce
from django.utils.html import format_html
from django.utils.safestring import SafeString
from js_asset.media import Media
from modeltranslation.admin import TabbedTranslationAdmin
from unfold.admin import ModelAdmin


class CSPNonceMediaMixin:
    """Give the change form's ``media`` the request CSP nonce (ADR 0015).

    Unfold's ``admin/change_form.html`` renders ``{{ media }}`` without a nonce, so the inline
    ``<script type="importmap">`` of the rich-text editor would be blocked by ``script-src``.
    ``js_asset.media.Media`` renders its nonce into the importmap and all other tags; no template
    is overridden.
    """

    def render_change_form(
        self, request: HttpRequest, context: dict[str, Any], *args: Any, **kwargs: Any
    ) -> HttpResponse:
        media = context.get("media")
        if media is not None:
            context["media"] = Media.from_media(media, nonce=get_nonce(request))
        return super().render_change_form(  # type: ignore[misc, no-any-return]
            request, context, *args, **kwargs
        )


class TranslatedModelAdmin(CSPNonceMediaMixin, TabbedTranslationAdmin, ModelAdmin):  # type: ignore[type-arg]
    """Unfold ``ModelAdmin`` with modeltranslation language tabs.

    The order of bases (tabs first) is the one proven by the Unfold spike. Admin CSS is attached
    through ``UNFOLD["STYLES"]`` in the settings, not through ``Media``. Rolling the theme back
    means changing this one base class (plus ``INSTALLED_APPS`` and ``UNFOLD``).
    """


def safe_url_link(url: str) -> SafeString | str:
    """Readonly-field helper: a link for http(s) URLs, plain escaped text for anything else.

    Other schemes (``javascript:``, ``data:``, ``vbscript:``, scheme-relative ``//host``) are
    shown as text, never as ``href``. An empty value is shown as a dash.
    """
    if not url:
        return "—"
    if url.lower().startswith(("http://", "https://")):
        return format_html('<a href="{0}" rel="noopener noreferrer" target="_blank">{0}</a>', url)
    return format_html("{}", url)
