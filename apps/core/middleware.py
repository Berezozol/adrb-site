"""Middleware that renders the Cyrillic site in Latin script for the sr-latn language."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.middleware.csp import ContentSecurityPolicyMiddleware, get_nonce
from django.urls import get_script_prefix, reverse
from django.utils import translation
from django.utils.csp import CSP, build_policy

from .transliteration import cyr_to_lat

LATIN_LANGUAGE = "sr-latn"
PERMISSIONS_POLICY_HEADER = "Permissions-Policy"
CSP_HEADER = "Content-Security-Policy"


class PermissionsPolicyMiddleware:
    """Add ``Permissions-Policy`` from ``settings.PERMISSIONS_POLICY`` unless a view set it."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if PERMISSIONS_POLICY_HEADER not in response and settings.PERMISSIONS_POLICY:
            response[PERMISSIONS_POLICY_HEADER] = ", ".join(
                f"{feature}=({' '.join(origins)})"
                for feature, origins in settings.PERMISSIONS_POLICY.items()
            )
        return response


class SiteContentSecurityPolicyMiddleware(ContentSecurityPolicyMiddleware):
    """Django's CSP middleware with two path rules.

    ``/admin/`` gets its own policy from ``settings.ADMIN_CSP`` (blocking) and
    ``settings.ADMIN_CSP_REPORT_ONLY`` (ADR 0015), with the request nonce. A header already set
    by a view is kept, ``csp_override`` / ``csp_report_only_override`` on a view take precedence
    over the settings, and an empty dict means no header. ``MEDIA_URL`` gets the blocking
    ``settings.MEDIA_CSP`` and ``nosniff``, never Report-Only. Everything else follows the
    parent: ``SECURE_CSP`` / ``SECURE_CSP_REPORT_ONLY``, and a header already set by a view is
    kept.
    """

    def process_response(self, request: HttpRequest, response: HttpResponse) -> HttpResponse:
        path = request.path_info
        # path_info has no script prefix (FORCE_SCRIPT_NAME), so strip it from the reversed URL.
        admin_path = reverse("admin:index")
        script_prefix = get_script_prefix()
        if admin_path.startswith(script_prefix):
            admin_path = "/" + admin_path[len(script_prefix) :]
        if path.startswith(admin_path):
            nonce = get_nonce(request)
            if nonce is not None:
                # LazyNonce is falsy until used; force it so the policy always carries a nonce
                # (also when the page has no inline script of its own, e.g. the login page).
                str(nonce)
            # Same semantics as the parent: csp_override / csp_report_only_override set
            # response._csp_config / _csp_ro_config; absent means "use the admin settings".
            sentinel: Any = object()
            csp_config: Any
            csp_ro_config: Any
            if (csp_config := getattr(response, "_csp_config", sentinel)) is sentinel:
                csp_config = settings.ADMIN_CSP
            if (csp_ro_config := getattr(response, "_csp_ro_config", sentinel)) is sentinel:
                csp_ro_config = settings.ADMIN_CSP_REPORT_ONLY
            for header, config in (
                (CSP.HEADER_ENFORCE, csp_config),
                (CSP.HEADER_REPORT_ONLY, csp_ro_config),
            ):
                if config and str(header) not in response:
                    response[str(header)] = build_policy(config, nonce)
            return response
        if path.startswith(settings.MEDIA_URL):
            if CSP_HEADER not in response:
                response[CSP_HEADER] = build_policy(settings.MEDIA_CSP)
            if "X-Content-Type-Options" not in response:
                response["X-Content-Type-Options"] = "nosniff"
            return response
        return super().process_response(request, response)


# Attributes whose values are human-readable text.
_TEXT_ATTRS = frozenset(
    {
        "title",
        "alt",
        "aria-label",
        "placeholder",
        "data-label-moving",
        "data-label-still",
        "data-label",
        "data-date-label",
        "data-illumination-label",
    }
)
# Elements whose content is copied as is (raw text; the closing tag is found by search).
_RAW_TEXT_TAGS = frozenset({"script", "style", "textarea"})
# Elements whose whole subtree is copied as is (may contain nested markup).
_VERBATIM_TAGS = frozenset({"pre", "code"})

_TOKEN_RE = re.compile(
    r"""
    (?P<comment><!--.*?-->)
    |(?P<decl><![^>]*>)
    |(?P<pi><\?.*?>)
    |(?P<end></\s*(?P<end_name>[a-zA-Z][^\s>/]*)[^>]*>)
    |(?P<start><(?P<start_name>[a-zA-Z][^\s/>]*)(?:"[^"]*"|'[^']*'|[^'">])*>)
    """,
    re.VERBOSE | re.DOTALL,
)
_ATTR_RE = re.compile(
    r"""(?P<head>[\s/]+(?P<name>[^\s=/>"']+)\s*=\s*)(?P<value>"[^"]*"|'[^']*'|[^\s"'>]+)"""
)


_BARE_AMP_RE = re.compile(r"&(?!(?:#[0-9]+|#[xX][0-9a-fA-F]+|[A-Za-z][A-Za-z0-9]*);)")
_OG_TEXT_PROPERTIES = frozenset({"og:title", "og:description", "og:site_name"})


def _to_latin_text(text: str) -> str:
    """Transliterate text. A bare "&" is escaped first, so that transliteration can never
    turn something like "&лт;" into the entity "&lt;"."""
    return cyr_to_lat(_BARE_AMP_RE.sub("&amp;", text))


def _transliterate_value(raw: str) -> str:
    """Transliterate an attribute value, keeping its quotes."""
    if raw[:1] in {'"', "'"}:
        return raw[0] + _to_latin_text(raw[1:-1]) + raw[-1]
    return _to_latin_text(raw)


def _json_ld_to_latin(body: str) -> str:
    """Transliterate JSON-LD and escape markup characters so the script cannot be closed."""
    return cyr_to_lat(body).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _unquote(raw: str) -> str:
    return raw[1:-1] if raw[:1] in {'"', "'"} else raw


def _rewrite_start_tag(tag: str, name: str) -> str:
    """Transliterate the text-bearing attributes of a start tag, leaving the rest untouched."""
    lname = name.lower()
    attrs = {m["name"].lower(): _unquote(m["value"]).lower() for m in _ATTR_RE.finditer(tag)}
    translate_content = lname == "meta" and (
        attrs.get("name") == "description" or attrs.get("property", "") in _OG_TEXT_PROPERTIES
    )

    def repl(m: re.Match[str]) -> str:
        attr = m["name"].lower()
        if attr in _TEXT_ATTRS or (translate_content and attr == "content"):
            return m["head"] + _transliterate_value(m["value"])
        return m.group(0)

    return _ATTR_RE.sub(repl, tag)


def _is_json_ld(tag: str, name: str) -> bool:
    if name != "script":
        return False
    return any(
        m["name"].lower() == "type"
        and _unquote(m["value"]).strip().lower() == "application/ld+json"
        for m in _ATTR_RE.finditer(tag)
    )


def html_to_latin(html: str) -> str:
    """Transliterate text nodes and human-readable attributes of an HTML document.

    Tag and attribute names, href/src and other attributes, <script>, <style>, <textarea>,
    <pre> and <code> content stay unchanged, except <script type="application/ld+json">.
    Entities are preserved as they are.
    """
    out: list[str] = []
    pos = 0
    verbatim_depth = 0
    n = len(html)
    while pos < n:
        lt = html.find("<", pos)
        if lt == -1:
            text = html[pos:]
            out.append(text if verbatim_depth else _to_latin_text(text))
            break
        if lt > pos:
            text = html[pos:lt]
            out.append(text if verbatim_depth else _to_latin_text(text))
        m = _TOKEN_RE.match(html, lt)
        if m is None:
            # A stray "<" that does not open markup: ordinary text.
            out.append("<" if verbatim_depth else "&lt;")
            pos = lt + 1
            continue
        pos = m.end()
        token = m.group(0)
        if m["start"] is not None:
            name = m["start_name"].lower()
            if verbatim_depth:
                out.append(token)
                if name in _VERBATIM_TAGS and not token.rstrip(">").endswith("/"):
                    verbatim_depth += 1
                continue
            out.append(_rewrite_start_tag(token, name))
            if name in _RAW_TEXT_TAGS and not token.endswith("/>"):
                close = re.compile(rf"</{name}[\s>/]", re.IGNORECASE).search(html, pos)
                end = close.start() if close else n
                body = html[pos:end]
                # JSON-LD is data for crawlers: <, > and & are escaped as \u escapes.
                out.append(_json_ld_to_latin(body) if _is_json_ld(token, name) else body)
                pos = end
            elif name in _VERBATIM_TAGS and not token.endswith("/>"):
                verbatim_depth = 1
        else:
            if m["end"] is not None and verbatim_depth and m["end_name"].lower() in _VERBATIM_TAGS:
                verbatim_depth -= 1
            out.append(token)
    return "".join(out)


class LatinScriptMiddleware:
    """Transliterate finished HTML responses when the active language is sr-latn."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        # Only URLs under the /sr-latn/ prefix are transliterated (never /admin/, /health, ...).
        if translation.get_language_from_path(request.path_info) != LATIN_LANGUAGE:
            return response
        if getattr(response, "streaming", False):
            return response
        if not response.get("Content-Type", "").lower().startswith("text/html"):
            return response
        charset = response.charset or "utf-8"
        response.content = html_to_latin(response.content.decode(charset)).encode(charset)
        if response.has_header("Content-Length"):
            response["Content-Length"] = str(len(response.content))
        return response
