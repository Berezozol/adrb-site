"""URL configuration for the admin CSP tests: a view under the admin prefix that presets headers."""

from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.utils.csp import CSP
from django.views.decorators.csp import csp_override, csp_report_only_override

from config.urls import urlpatterns as site_urlpatterns

PRESET_CSP = "default-src 'none'; script-src 'none'"
PRESET_CSP_REPORT_ONLY = "default-src 'none'; img-src 'none'"


def preset_admin_headers(request: HttpRequest) -> HttpResponse:
    response = HttpResponse("preset")
    response["Content-Security-Policy"] = PRESET_CSP
    response["Content-Security-Policy-Report-Only"] = PRESET_CSP_REPORT_ONLY
    return response


OVERRIDE_CONFIG = {"default-src": [CSP.NONE], "img-src": [CSP.SELF]}
OVERRIDE_HEADER = "default-src 'none'; img-src 'self'"


@csp_override(OVERRIDE_CONFIG)
def override_enforced(request: HttpRequest) -> HttpResponse:
    return HttpResponse("override")


@csp_override({})
def override_enforced_off(request: HttpRequest) -> HttpResponse:
    return HttpResponse("no enforced policy")


@csp_report_only_override(OVERRIDE_CONFIG)
def override_report_only(request: HttpRequest) -> HttpResponse:
    return HttpResponse("override report-only")


@csp_report_only_override({})
def override_report_only_off(request: HttpRequest) -> HttpResponse:
    return HttpResponse("no report-only policy")


urlpatterns = [
    path("admin/test-preset-csp/", preset_admin_headers),
    path("admin/test-override/", override_enforced),
    path("admin/test-override-off/", override_enforced_off),
    path("admin/test-ro-override/", override_report_only),
    path("admin/test-ro-override-off/", override_report_only_off),
    *site_urlpatterns,
]
