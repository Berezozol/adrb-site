"""Stage 9 (AC-28): the public pages break no Content-Security-Policy-Report-Only rule.

The header is report-only, so the browser still renders everything; the violations show up only
as ``securitypolicyviolation`` events. The test records them from the first script of a document
and expects none, in both themes.
"""

import json
from datetime import date

import pytest
from conftest import make_observation_post
from playwright.sync_api import expect

COLLECTOR = """
window.__cspViolations = [];
document.addEventListener('securitypolicyviolation', (e) => {
  window.__cspViolations.push({
    violatedDirective: e.violatedDirective,
    blockedURI: e.blockedURI,
    sourceFile: e.sourceFile,
    lineNumber: e.lineNumber,
    disposition: e.disposition,
  });
});
"""

THEME_SETTER = "try { localStorage.setItem('adrb-theme', %s); } catch (e) {}"

POST_SLUG = "csp-report-only-e2e"

PAGES = {
    "home-sr": "/sr/",
    "home-en": "/en/",
    "home-sr-latn": "/sr-latn/",
    "forecast": "/sr/prognoza/",
    "sky": "/sr/nebo/",
    "mars": "/sr/mars/",
    "post": f"/sr/blog/{POST_SLUG}/",
    "not-found": "/sr/nepostoji/",
}


@pytest.fixture
def csp_world(polish_world):
    """Every page has data to show; one published post to open."""
    from datetime import timedelta

    from scenario_data.forecast_moments import T1

    from apps.blog.models import Post

    make_observation_post(POST_SLUG, date(2026, 11, 14))
    Post.objects.update(published_at=T1 - timedelta(days=1))


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("path", PAGES.values(), ids=PAGES.keys())
def test_page_breaks_no_report_only_rule(page, csp_world, path, theme):
    page.add_init_script(THEME_SETTER % json.dumps(theme))
    page.add_init_script(COLLECTOR)

    response = page.goto(path)
    assert response is not None
    assert response.status == (404 if "nepostoji" in path else 200), response.status
    assert "content-security-policy-report-only" in response.headers, (
        f"{path}: no Content-Security-Policy-Report-Only header; got {sorted(response.headers)}"
    )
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
