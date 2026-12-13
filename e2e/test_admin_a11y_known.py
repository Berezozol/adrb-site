"""AC-12: full axe on the admin; only the known Unfold findings are tolerated.

The admin theme (Unfold) and its libraries cannot be fixed without own templates (ADR 0008), so
the set of rule ids found on the checked pages must stay inside ``KNOWN_ADMIN_AXE_RULES``. A new
rule fails the test with its id and the offending targets, which makes a regression after a
theme update visible. The check runs the whole rule set (no ``runOnly``), in both themes, in ``sr``.
"""

import pytest
from conftest import format_violations
from playwright.sync_api import expect

from pages.admin_pages import AdminLoginPage, expect_admin_theme, use_admin_theme

# The rules of the one-off full axe run on the Event and Person forms (docs/PLAN.md, stage 9,
# the accessibility item, 2026-11-21). Every one comes from the theme or a library.
KNOWN_ADMIN_AXE_RULES = {
    # Unfold + modeltranslation: the language tabs are ``li[role=tab] > a`` (jQuery UI tabs).
    "nested-interactive",
    # Unfold: the date and time inputs of the split date/time widget have only a ``title``.
    "label-title-only",
    # Unfold: the page layout has content outside landmarks.
    "region",
    # Unfold: the page layout has no single ``main`` landmark.
    "landmark-one-main",
    # django-prose-editor: the ProseMirror field has no accessible name (unstable between runs).
    "aria-input-field-name",
}

THEMES = ["light", "dark"]

# Pages after sign-in: (id, reverse name). The login page is checked signed out below.
SIGNED_IN_PAGES = {
    "index": "admin:index",
    "event-list": "admin:events_event_changelist",
    "event-add": "admin:events_event_add",
    "person-list": "admin:society_person_changelist",
    "person-add": "admin:society_person_add",
}


@pytest.fixture
def run_full_axe(page):
    """Returns ``run()``: every axe rule on the current page, violations only."""
    from axe_playwright_python.sync_playwright import Axe

    def run() -> list[dict]:
        return Axe().run(page, options={"resultTypes": ["violations"]}).response["violations"]

    return run


def _assert_only_known(violations: list[dict], where: str) -> None:
    unknown = [v for v in violations if v["id"] not in KNOWN_ADMIN_AXE_RULES]
    assert not unknown, (
        f"{len(unknown)} axe rule(s) outside KNOWN_ADMIN_AXE_RULES on {where}:\n"
        + format_violations(unknown)
    )


def _wait_until_rendered(page, name: str) -> None:
    """Wait for the screen itself, not for time: the form's save button or the list's search."""
    if name.endswith("-add"):
        expect(page.locator("[name='_save']")).to_be_visible()
    elif name == "index":
        expect(page.get_by_role("heading", level=1)).to_be_visible()
    else:
        expect(page.locator("a[href$='/add/']").first).to_be_visible()


@pytest.mark.parametrize("theme", THEMES)
def test_admin_login_has_only_known_axe_findings(page, admin_language, run_full_axe, theme):
    use_admin_theme(page, theme)
    AdminLoginPage(page).open()
    expect_admin_theme(page, theme)
    _assert_only_known(run_full_axe(), f"/admin/login/ ({theme})")


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("name", SIGNED_IN_PAGES)
def test_admin_page_has_only_known_axe_findings(page, volunteer, run_full_axe, name, theme):
    from django.urls import reverse

    use_admin_theme(page, theme)
    AdminLoginPage(page).log_in(*volunteer)
    page.goto(reverse(SIGNED_IN_PAGES[name]))
    _wait_until_rendered(page, name)
    expect_admin_theme(page, theme)
    _assert_only_known(run_full_axe(), f"{page.url} ({theme})")
