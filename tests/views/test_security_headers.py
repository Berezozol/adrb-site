"""Security headers of the public site (spec stage 9, AC-22 .. AC-27; values in section 6.3).

The expected strings are written out here on purpose: a change of a header must be a visible
change of the test, not only of the settings.
"""

from __future__ import annotations

from html.parser import HTMLParser

import pytest

from tests.views.security_urls import PRESET_CSP, PRESET_PERMISSIONS_POLICY

pytestmark = [pytest.mark.views, pytest.mark.django_db]

PERMISSIONS_POLICY_HEADER = (
    "accelerometer=(), browsing-topics=(), camera=(), display-capture=(), geolocation=(), "
    "gyroscope=(), hid=(), magnetometer=(), microphone=(), midi=(), payment=(), "
    "screen-wake-lock=(), serial=(), usb=(), xr-spatial-tracking=()"
)
CSP_HEADER = (
    "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
    "frame-ancestors 'none'"
)
MEDIA_CSP_HEADER = "default-src 'none'; sandbox"

PUBLIC_PAGES = ["/sr/", "/en/", "/sr-latn/", "/sr/mars/", "/sr/nepostoji/"]
PUBLIC_PAGE_IDS = ["home-sr", "home-en", "home-sr-latn", "mars", "not-found"]


# --- AC-22: Permissions-Policy -----------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [*PUBLIC_PAGES, "/health", "/robots.txt", "/admin/login/"],
    ids=[*PUBLIC_PAGE_IDS, "health", "robots", "admin-login"],
)
def test_permissions_policy_every_response_carries_the_full_deny_list(client, path):
    response = client.get(path)

    assert response.headers["Permissions-Policy"] == PERMISSIONS_POLICY_HEADER


def test_permissions_policy_header_is_a_single_comma_separated_list_in_alphabetical_order(client):
    value = client.get("/sr/").headers["Permissions-Policy"]

    features = [part.split("=", 1)[0] for part in value.split(", ")]
    assert features == sorted(features)
    assert all(part.endswith("=()") for part in value.split(", "))


# --- stage 9 rest, AC-1: blocking Content-Security-Policy on the public site -------------------


@pytest.mark.parametrize("path", PUBLIC_PAGES, ids=PUBLIC_PAGE_IDS)
def test_csp_public_page_is_blocking_with_the_exact_policy_and_no_report_only(client, path):
    response = client.get(path)

    assert response.headers["Content-Security-Policy"] == CSP_HEADER
    assert "Content-Security-Policy-Report-Only" not in response.headers


def test_csp_policy_has_no_report_uri(client):
    value = client.get("/sr/").headers["Content-Security-Policy"]

    assert "report-uri" not in value
    assert "report-to" not in value


# The exact admin policy lives in test_admin_csp.py; here only that the site policy does not leak.


# --- AC-25: /media/ sandbox --------------------------------------------------------------------


def test_media_path_gets_the_sandbox_policy_and_no_report_only_policy(client):
    response = client.get("/media/blog/nepostoji.jpg")

    assert response.status_code == 404
    assert response.headers["Content-Security-Policy"] == MEDIA_CSP_HEADER
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "Content-Security-Policy-Report-Only" not in response.headers


# --- AC-26: headers set by a view are not overwritten ------------------------------------------


@pytest.mark.urls("tests.views.security_urls")
def test_preset_headers_of_a_view_are_kept_as_they_are(client):
    response = client.get("/test-preset-headers/")

    assert response.headers["Permissions-Policy"] == PRESET_PERMISSIONS_POLICY
    assert response.headers["Content-Security-Policy"] == PRESET_CSP
    assert "Content-Security-Policy-Report-Only" not in response.headers


@pytest.mark.urls("tests.views.security_urls")
def test_plain_view_in_the_same_urlconf_still_gets_the_default_headers(client):
    response = client.get("/test-plain/")

    assert response.headers["Permissions-Policy"] == PERMISSIONS_POLICY_HEADER
    assert response.headers["Content-Security-Policy"] == CSP_HEADER


# --- headers of Django that must stay as they are ----------------------------------------------


def test_other_security_headers_are_unchanged(client):
    headers = client.get("/sr/").headers

    assert headers["Referrer-Policy"] == "same-origin"
    assert headers["Cross-Origin-Opener-Policy"] == "same-origin"
    assert headers["X-Content-Type-Options"] == "nosniff"


# --- AC-27: the page works under script-src 'self' ---------------------------------------------


class HeadScan(HTMLParser):
    """Collect the scripts, stylesheets and meta tags in document order."""

    def __init__(self) -> None:
        super().__init__()
        self.scripts: list[dict[str, str | None]] = []
        self.stylesheets: list[int] = []
        self.metas: list[dict[str, str | None]] = []
        self.position = 0
        self.script_positions: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.position += 1
        data = dict(attrs)
        if tag == "script":
            self.scripts.append(data)
            self.script_positions.append(self.position)
        elif tag == "link" and data.get("rel") == "stylesheet":
            self.stylesheets.append(self.position)
        elif tag == "meta":
            self.metas.append(data)


@pytest.fixture(params=["/sr/", "/sr-latn/"])
def scan(request, client) -> HeadScan:
    parser = HeadScan()
    parser.feed(client.get(request.param).content.decode())
    return parser


def test_html_every_inline_script_is_json_ld_data(scan):
    inline = [script for script in scan.scripts if not script.get("src")]

    assert inline, "the page has JSON-LD"
    assert all(script.get("type") == "application/ld+json" for script in inline)


def test_html_theme_script_is_an_external_blocking_file_before_the_stylesheet(scan):
    theme = [
        (position, script)
        for position, script in zip(scan.script_positions, scan.scripts, strict=True)
        if script.get("src") == "/static/js/theme-init.js"
    ]

    assert len(theme) == 1
    position, script = theme[0]
    assert "defer" not in script
    assert "async" not in script
    assert position < min(scan.stylesheets)


def test_html_htmx_is_not_loaded_on_pages_that_do_not_use_it(scan):
    """AC-A10 (was: the htmx meta forbids eval): no htmx script and no config meta at all.

    The hardening of htmx (no inline styles, no eval, no script tags) lives in
    `templates/components/_htmx.html` and applies to the first page that includes it.
    """
    assert [m for m in scan.metas if m.get("name") == "htmx-config"] == []
    assert [s for s in scan.scripts if "htmx" in (s.get("src") or "")] == []


# --- stage 9 rest, AC-2: the admin keeps its own policy, not the site one ----------------------


@pytest.mark.parametrize("path", ["/admin/login/", "/admin/"], ids=["login", "index"])
def test_csp_admin_gets_the_admin_policy_with_nonce_not_the_site_policy(client, admin_client, path):
    # The login page is read anonymously (no redirect), the index as a logged-in superuser.
    response = (client if path.endswith("login/") else admin_client).get(path)
    assert response.status_code == 200

    header = response.headers["Content-Security-Policy"]
    assert header != CSP_HEADER
    assert header.count("default-src") == 1  # one policy, not a merged pair
    assert "'unsafe-eval'" in header
    assert "'nonce-" in header
    assert "Content-Security-Policy-Report-Only" not in response.headers
