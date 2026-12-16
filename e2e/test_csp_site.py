"""Stage 9 (AC-4, AC-5): the public site runs under a blocking Content-Security-Policy.

AC-4: every public page is served with ``Content-Security-Policy`` (no ``-Report-Only`` twin) and
breaks no rule; the browser reports a break as a ``securitypolicyviolation`` event, recorded from
the first script of a document, in both themes.
AC-5: the policy does not silence the scripts: the theme button, the hero sky and the Moon month
are driven by JS, and the test reads the values only that JS can produce.
"""

import json
from datetime import date, timedelta

import pytest
from conftest import COLLECTOR, _freeze_default_clock, make_observation_post
from playwright.sync_api import expect
from scenario_data import moon_month as moon_data

from pages.home_page import HomePage
from pages.moon_month_page import MoonMonth

THEME_SETTER = "try { localStorage.setItem('adrb-theme', %s); } catch (e) {}"

POST_SLUG = "csp-site-e2e"
EVENT_SLUG = "predavanje-mars-e2e"

PAGES = {
    "home-sr": "/sr/",
    "home-en": "/en/",
    "home-sr-latn": "/sr-latn/",
    "forecast": "/sr/prognoza/",
    "sky": "/sr/nebo/",
    "mars": "/sr/mars/",
    "events": "/sr/dogadjaji/",
    "event": f"/sr/dogadjaji/{EVENT_SLUG}/",
    "events-archive": "/sr/dogadjaji/arhiva/",
    "blog": "/sr/blog/",
    "post": f"/sr/blog/{POST_SLUG}/",
    "observations": "/sr/blog/posmatranja/",
    "about": "/sr/o-drustvu/",
    "telescopes": "/sr/teleskopi/",
    "prices": "/sr/cene/",
    "schedule": "/sr/raspored/",
    "contact": "/sr/kontakt/",
    "not-found": "/sr/nepostoji/",
}


@pytest.fixture
def csp_world(polish_world):
    """Every page has data to show; one published observation post to open."""
    from scenario_data.forecast_moments import T1

    from apps.blog.models import Post

    make_observation_post(POST_SLUG, date(2026, 11, 14))
    Post.objects.update(published_at=T1 - timedelta(days=1))


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("path", PAGES.values(), ids=PAGES.keys())
def test_page_is_blocking_and_breaks_no_rule(page, csp_world, path, theme):
    page.add_init_script(THEME_SETTER % json.dumps(theme))
    page.add_init_script(COLLECTOR)

    response = page.goto(path)
    assert response is not None
    assert response.status == (404 if "nepostoji" in path else 200), response.status
    assert "content-security-policy" in response.headers, (
        f"{path}: no Content-Security-Policy header; got {sorted(response.headers)}"
    )
    assert "content-security-policy-report-only" not in response.headers, path
    page.wait_for_load_state("networkidle")
    expect(page.locator("html")).to_have_attribute("data-theme", theme)

    violations = page.evaluate("window.__cspViolations")
    assert violations == [], (
        f"{len(violations)} CSP violation(s) on {path} ({theme}):\n"
        + "\n".join(
            f"  {v['violatedDirective']} blocked={v['blockedURI']!r} "
            f"at {v['sourceFile']}:{v['lineNumber']}"
            for v in violations
        )
    )


# --- AC-5: the scripts really run under the policy -------------------------------------------


def test_theme_button_switches_theme_under_blocking_policy(page, polish_world):
    page.add_init_script(THEME_SETTER % json.dumps("light"))
    page.add_init_script(COLLECTOR)
    home = HomePage(page).open("sr")
    expect(home.html).to_have_attribute("data-theme", "light")

    home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", "dark")
    expect(home.theme_toggle).to_have_attribute("aria-pressed", "true")

    home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", "light")
    assert page.evaluate("window.__cspViolations") == []


def test_hero_sky_is_alive_under_blocking_policy(page, polish_world):
    page.add_init_script(COLLECTOR)
    HomePage(page).open("sr")

    states = page.locator("[data-sky-state]")
    expect(states.first).to_be_attached()
    values = {el.get_attribute("data-sky-state") for el in states.all()}
    assert values <= {"running", "static", "paused", "off"}, values
    assert values & {"running", "static", "paused"}, f"no sky drawn: {values}"
    assert page.evaluate("window.__cspViolations") == []


def test_moon_month_becomes_buttons_under_blocking_policy(page, site_settings, request):
    _freeze_default_clock(request)
    moon_data.seed_moon_nights()
    page.add_init_script(COLLECTOR)
    scale = MoonMonth(page).open("sr")

    scale.wait_interactive()
    expect(scale.big).to_have_attribute("data-date", moon_data.START.isoformat())
    assert scale.buttons.count() >= 1

    target = date(2026, 12, 23)
    scale.day(target).click()
    expect(scale.big).to_have_attribute("data-date", target.isoformat())
    expect(scale.big_path).to_have_attribute("d", moon_data.FIRST_QUARTER_PATH)
    assert page.evaluate("window.__cspViolations") == []
