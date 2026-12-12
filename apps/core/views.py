import logging

from django.conf import settings
from django.db import connection
from django.http import HttpRequest, HttpResponse, HttpResponsePermanentRedirect, JsonResponse
from django.shortcuts import render

from .seo import absolute_url

logger = logging.getLogger(__name__)


def home(request: HttpRequest) -> HttpResponse:
    """Home page; all data comes from context processors."""
    return render(request, "home.html")


def database_is_available() -> bool:
    """Return True if the database answers a trivial query."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check: database is unavailable")
        return False
    return True


def health(request: HttpRequest) -> JsonResponse:
    """Liveness/readiness probe: 200 when the database answers, 503 otherwise."""
    if database_is_available():
        return JsonResponse({"status": "ok", "database": True})
    return JsonResponse({"status": "degraded", "database": False}, status=503)


def favicon(request: HttpRequest) -> HttpResponsePermanentRedirect:
    """Old clients ask for /favicon.ico: send them to the unhashed SVG icon (301)."""
    return HttpResponsePermanentRedirect(settings.STATIC_URL.rstrip("/") + "/img/favicon.svg")


def robots_txt(request: HttpRequest) -> HttpResponse:
    """robots.txt: closed to crawlers until SITE_ALLOW_INDEXING is true (demo copies adrb.org)."""
    if settings.SITE_ALLOW_INDEXING:
        lines = [
            "User-agent: *",
            "Disallow: /admin/",
            f"Sitemap: {absolute_url(request, '/sitemap.xml')}",
        ]
    else:
        lines = ["User-agent: *", "Disallow: /"]
    body = "\n".join(lines) + "\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")
