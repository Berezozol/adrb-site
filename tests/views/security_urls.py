"""URL configuration for the header tests: the real routes plus two views that set the headers."""

from django.http import HttpRequest, HttpResponse
from django.urls import path

from config.urls import urlpatterns as site_urlpatterns

PRESET_PERMISSIONS_POLICY = "camera=(self)"
PRESET_CSP_REPORT_ONLY = "default-src 'none'"


def preset_headers(request: HttpRequest) -> HttpResponse:
    response = HttpResponse("preset")
    response["Permissions-Policy"] = PRESET_PERMISSIONS_POLICY
    response["Content-Security-Policy-Report-Only"] = PRESET_CSP_REPORT_ONLY
    return response


def plain(request: HttpRequest) -> HttpResponse:
    return HttpResponse("plain")


urlpatterns = [
    path("test-preset-headers/", preset_headers),
    path("test-plain/", plain),
    *site_urlpatterns,
]
