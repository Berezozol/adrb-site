import logging

from django.db import connection
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render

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
