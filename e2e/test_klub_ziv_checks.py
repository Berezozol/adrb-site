# ruff: noqa: F811
"""Klub uzivo: accessibility, layout, console and CSP of the new home and fonts everywhere.

AC-8 (admin untouched by the new fonts), AC-26 (axe), AC-29 (no horizontal scroll),
AC-30 (clean console and CSP).
"""

from urllib.parse import urlsplit

import pytest
from conftest import COLLECTOR
from klub_world import klub_home  # noqa: F401  (fixture)
from playwright.sync_api import expect
from test_design_system import PAGE_KEYS, public_paths, site_everything  # noqa: F401

from pages.admin_pages import AdminLoginPage
from pages.klub_ziv import KlubHome, prepare

LANGS = ["sr", "en", "sr-latn"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
SIZES = [MOBILE, DESKTOP]
SIZE_IDS = ["mobile-360", "desktop-1280"]
NEW_FONT_MARKERS = ("unbounded", "alegreya")


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_home_has_no_wcag_violations(
    page, klub_home, assert_no_wcag_violations, lang, scheme, size
):
    """AC-26: WCAG 2.2 AA axe on the home page, 3 languages x 2 themes x 2 widths."""
    page.set_viewport_size(size)
    prepare(page, scheme=scheme)
    home = KlubHome(page).open(lang)
    home.expect_ready_models(wide=size == DESKTOP)
    page.evaluate("document.fonts.ready.then(() => true)")
    assert_no_wcag_violations()


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
@pytest.mark.parametrize("scheme", SCHEMES)
def test_no_page_scrolls_sideways_with_the_new_fonts(page, site_everything, scheme, size):
    """AC-29: the fonts changed on every page; none overflows the viewport."""
    content, dates = site_everything
    page.set_viewport_size(size)
    prepare(page, scheme=scheme)
    paths = {f"sr/{key}": path for key, path in public_paths(content, dates, "sr").items()}
    for lang in ("en", "sr-latn"):
        paths[f"{lang}/home"] = f"/{lang}/"
    assert set(PAGE_KEYS) <= {key.split("/")[1] for key in paths if key.startswith("sr/")}
    wide = []
    for name, path in paths.items():
        page.goto(path)
        page.evaluate("document.fonts.ready.then(() => true)")
        overflow = page.evaluate(
            "document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth"
        )
        if overflow > 0:
            wide.append((name, overflow))
    assert not wide, f"horizontal overflow (page, px): {wide}"


@pytest.mark.parametrize("reduced", [False, True], ids=["motion", "reduced"])
@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_home_has_a_clean_console_and_breaks_no_csp_rule(
    page, base_url, klub_home, lang, scheme, reduced
):
    """AC-30: no console errors, no securitypolicyviolation, every request to our own host."""
    problems: list[str] = []
    hosts: set[str] = set()

    def on_console(message) -> None:
        if message.type == "error":
            problems.append(f"console error: {message.text}")

    page.on("console", on_console)
    page.on("pageerror", lambda error: problems.append(f"pageerror: {error}"))
    page.on("request", lambda request: hosts.add(urlsplit(request.url).netloc))
    page.add_init_script(COLLECTOR)
    page.set_viewport_size(DESKTOP)
    prepare(page, scheme=scheme, reduced=reduced)
    home = KlubHome(page).open(lang)
    home.expect_ready_models(wide=True, reduced=reduced)
    page.wait_for_load_state("networkidle")
    violations = page.evaluate("window.__cspViolations")
    assert violations == [], violations
    assert not problems, problems
    assert hosts <= {urlsplit(base_url).netloc}, hosts


def test_admin_does_not_load_the_new_fonts(page, volunteer):
    """AC-8: neither the login page nor the admin list asks for Unbounded or Alegreya."""
    requested: list[str] = []
    page.on("request", lambda request: requested.append(request.url))
    username, password = volunteer
    AdminLoginPage(page).log_in(username, password)
    page.goto("/admin/events/event/")
    expect(page.locator("body")).to_be_visible()
    page.wait_for_load_state("networkidle")
    found = [url for url in requested if any(mark in url.lower() for mark in NEW_FONT_MARKERS)]
    assert not found, found
