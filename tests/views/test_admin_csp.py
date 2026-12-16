"""CSP of /admin/ (spec stage 9, AC-18 .. AC-20, AC-22 .. AC-24, AC-26; ADR 0015).

The expected policy is written out on purpose: a change of the policy must be a visible change
of the test. Step B (blocking) is the default (owner decision, question 7); the checks
that do not depend on the mode run in both modes through the `admin_mode` fixture
(it sets the two settings).
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

import pytest
from django.urls import reverse
from django.utils.csp import CSP, build_policy

from tests.views.admin_csp_urls import OVERRIDE_HEADER, PRESET_CSP, PRESET_CSP_REPORT_ONLY

pytestmark = [pytest.mark.views, pytest.mark.django_db]

CSP_HEADER = "Content-Security-Policy"
REPORT_ONLY_HEADER = "Content-Security-Policy-Report-Only"
NONCE_RE = re.compile(r"'nonce-([^']+)'")

ADMIN_POLICY_TEMPLATE = (
    "default-src 'self'; script-src 'self' 'unsafe-eval' 'nonce-{nonce}'; "
    "style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; connect-src 'self'; "
    "frame-src 'self'; frame-ancestors 'self'; form-action 'self'; object-src 'none'; "
    "base-uri 'none'"
)
ADMIN_POLICY_CONFIG = {
    "default-src": [CSP.SELF],
    "script-src": [CSP.SELF, CSP.UNSAFE_EVAL, CSP.NONCE],
    "style-src": [CSP.SELF, CSP.UNSAFE_INLINE],
    "img-src": [CSP.SELF],
    "font-src": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "frame-src": [CSP.SELF],
    "frame-ancestors": [CSP.SELF],
    "form-action": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
}


def _nonce(header: str) -> str:
    match = NONCE_RE.search(header)
    assert match, f"no nonce in {header!r}"
    return match.group(1)


class ImportMaps(HTMLParser):
    """Collect the attributes of every `<script type="importmap">`."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[dict[str, str | None]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        data = dict(attrs)
        if tag == "script" and data.get("type") == "importmap":
            self.found.append(data)


def _importmaps(response) -> list[dict[str, str | None]]:
    parser = ImportMaps()
    parser.feed(response.content.decode())
    return parser.found


@pytest.fixture
def admin_client(client, django_user_model):
    user = django_user_model.objects.create_superuser("root", "root@example.test", "pw-for-tests")
    client.force_login(user)
    return client


@pytest.fixture(params=["report-only", "blocking"])
def admin_mode(request, settings):
    """Both modes of the admin policy, set explicitly; yields the name of the header in use."""
    if request.param == "blocking":
        settings.ADMIN_CSP = dict(ADMIN_POLICY_CONFIG)
        settings.ADMIN_CSP_REPORT_ONLY = {}
        return CSP_HEADER
    settings.ADMIN_CSP = {}
    settings.ADMIN_CSP_REPORT_ONLY = dict(ADMIN_POLICY_CONFIG)
    return REPORT_ONLY_HEADER


@pytest.fixture
def step_b(settings):
    """Step B: the policy is blocking, Report-Only is empty."""
    settings.ADMIN_CSP = dict(ADMIN_POLICY_CONFIG)
    settings.ADMIN_CSP_REPORT_ONLY = {}


# --- AC-18: the default mode is step B (blocking) ------------------------------------------------


def test_admin_default_settings_are_step_b_blocking_with_the_exact_policy(client):
    response = client.get("/admin/login/")

    header = response.headers[CSP_HEADER]
    assert header == ADMIN_POLICY_TEMPLATE.format(nonce=_nonce(header))
    assert REPORT_ONLY_HEADER not in response.headers


def test_admin_default_settings_hold_the_policy_in_the_blocking_setting(settings):
    assert settings.ADMIN_CSP == ADMIN_POLICY_CONFIG
    assert list(settings.ADMIN_CSP) == list(ADMIN_POLICY_CONFIG), "directive order"
    assert settings.ADMIN_CSP_REPORT_ONLY == {}


def test_admin_login_has_the_exact_policy_in_either_mode(client, admin_mode):
    response = client.get("/admin/login/")

    header = response.headers[admin_mode]
    assert header == ADMIN_POLICY_TEMPLATE.format(nonce=_nonce(header))
    other = REPORT_ONLY_HEADER if admin_mode == CSP_HEADER else CSP_HEADER
    assert other not in response.headers


def test_admin_login_header_equals_build_policy_of_the_setting(client, settings, admin_mode):
    header = client.get("/admin/login/").headers[admin_mode]
    config = settings.ADMIN_CSP or settings.ADMIN_CSP_REPORT_ONLY

    assert header == build_policy(config, _nonce(header))


def test_admin_index_redirect_carries_the_policy_too(client, admin_mode):
    response = client.get("/admin/")

    assert response.status_code == 302
    assert admin_mode in response.headers


# --- AC-19: nonce is per response --------------------------------------------------------------


def test_admin_nonce_differs_between_responses_and_is_long_enough(client, admin_mode):
    first = _nonce(client.get("/admin/login/").headers[admin_mode])
    second = _nonce(client.get("/admin/login/").headers[admin_mode])

    assert first != second
    for nonce in (first, second):
        assert len(nonce) >= 22
        assert re.fullmatch(r"[A-Za-z0-9_-]+", nonce), "base64url alphabet"


# --- AC-20: nonce of the editor importmap ------------------------------------------------------


@pytest.mark.parametrize("url_name", ["admin:events_event_add", "admin:blog_post_add"])
def test_admin_editor_form_importmap_carries_the_nonce_of_the_header(
    admin_client, admin_mode, url_name
):
    response = admin_client.get(reverse(url_name))

    assert response.status_code == 200
    maps = _importmaps(response)
    assert len(maps) == 1
    assert maps[0].get("nonce") == _nonce(response.headers[admin_mode])


def test_admin_form_without_editor_has_no_importmap_but_has_the_header(admin_client, admin_mode):
    response = admin_client.get(reverse("admin:society_person_add"))

    assert response.status_code == 200
    assert _importmaps(response) == []
    assert admin_mode in response.headers


def test_admin_editor_form_nonce_is_fresh_on_every_request(admin_client, admin_mode):
    url = reverse("admin:events_event_add")

    nonces = [_importmaps(admin_client.get(url))[0].get("nonce") for _ in range(2)]

    assert None not in nonces
    assert nonces[0] != nonces[1]


# --- AC-22: the public site and /media/ do not change ------------------------------------------


def test_public_page_policy_has_no_eval_no_nonce_and_forbids_framing(client):
    response = client.get("/sr/")
    header = response.headers[CSP_HEADER]

    assert REPORT_ONLY_HEADER not in response.headers
    assert "frame-ancestors 'none'" in header
    assert "'unsafe-eval'" not in header
    assert "nonce-" not in header


def test_media_path_keeps_the_sandbox_policy(client):
    response = client.get("/media/blog/nepostoji.jpg")

    assert response.headers[CSP_HEADER] == "default-src 'none'; sandbox"
    assert REPORT_ONLY_HEADER not in response.headers


# --- AC-23: X-Frame-Options is unchanged -------------------------------------------------------


def test_x_frame_options_editor_form_is_sameorigin_for_related_modals(admin_client):
    response = admin_client.get(reverse("admin:events_event_add"))

    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"


def test_x_frame_options_login_page_is_deny(client):
    assert client.get("/admin/login/").headers["X-Frame-Options"] == "DENY"


# --- AC-24: headers set by a view are not overwritten ------------------------------------------


@pytest.mark.urls("tests.views.admin_csp_urls")
@pytest.mark.parametrize("blocking_setting", [False, True], ids=["step-a", "step-b"])
def test_admin_view_with_preset_headers_keeps_them(client, settings, blocking_setting):
    if blocking_setting:
        settings.ADMIN_CSP = dict(ADMIN_POLICY_CONFIG)
        settings.ADMIN_CSP_REPORT_ONLY = {}

    response = client.get("/admin/test-preset-csp/")

    assert response.status_code == 200
    assert response.headers[CSP_HEADER] == PRESET_CSP
    assert response.headers[REPORT_ONLY_HEADER] == PRESET_CSP_REPORT_ONLY


# --- decorators csp_override / csp_report_only_override under /admin/ ---------------------------


@pytest.fixture(params=["step-a", "step-b"])
def admin_step(request, settings):
    if request.param == "step-b":
        settings.ADMIN_CSP = dict(ADMIN_POLICY_CONFIG)
        settings.ADMIN_CSP_REPORT_ONLY = {}
    else:
        settings.ADMIN_CSP = {}
        settings.ADMIN_CSP_REPORT_ONLY = dict(ADMIN_POLICY_CONFIG)


@pytest.mark.urls("tests.views.admin_csp_urls")
def test_csp_override_on_admin_view_sets_the_passed_policy(client, admin_step):
    response = client.get("/admin/test-override/")

    assert response.headers[CSP_HEADER] == OVERRIDE_HEADER


@pytest.mark.urls("tests.views.admin_csp_urls")
def test_csp_override_with_empty_dict_leaves_no_blocking_header(client, admin_step):
    response = client.get("/admin/test-override-off/")

    assert response.status_code == 200
    assert CSP_HEADER not in response.headers


@pytest.mark.urls("tests.views.admin_csp_urls")
def test_csp_report_only_override_on_admin_view_sets_the_passed_policy(client, admin_step):
    response = client.get("/admin/test-ro-override/")

    assert response.headers[REPORT_ONLY_HEADER] == OVERRIDE_HEADER


@pytest.mark.urls("tests.views.admin_csp_urls")
def test_csp_report_only_override_with_empty_dict_leaves_no_report_only_header(client, admin_step):
    response = client.get("/admin/test-ro-override-off/")

    assert response.status_code == 200
    assert REPORT_ONLY_HEADER not in response.headers


# --- AC-26: step B -----------------------------------------------------------------------------


def test_admin_login_step_b_is_blocking_with_the_same_directives(client, step_b):
    response = client.get("/admin/login/")

    header = response.headers[CSP_HEADER]
    assert header == ADMIN_POLICY_TEMPLATE.format(nonce=_nonce(header))
    assert REPORT_ONLY_HEADER not in response.headers


def test_admin_editor_form_step_b_importmap_nonce_matches_the_blocking_header(admin_client, step_b):
    response = admin_client.get(reverse("admin:blog_post_add"))

    maps = _importmaps(response)
    assert len(maps) == 1
    assert maps[0].get("nonce") == _nonce(response.headers[CSP_HEADER])


def test_public_page_is_unaffected_by_step_b(client, step_b):
    response = client.get("/sr/")

    assert "nonce-" not in response.headers[CSP_HEADER]
    assert "frame-ancestors 'none'" in response.headers[CSP_HEADER]
    assert REPORT_ONLY_HEADER not in response.headers


def test_admin_with_both_settings_empty_has_no_csp_header(client, settings):
    settings.ADMIN_CSP = {}
    settings.ADMIN_CSP_REPORT_ONLY = {}

    response = client.get("/admin/login/")

    assert CSP_HEADER not in response.headers
    assert REPORT_ONLY_HEADER not in response.headers
