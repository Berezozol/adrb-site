"""axe-core: no serious/critical violations on the home page and the five society pages."""

import pytest
from playwright.sync_api import expect

from pages.society_pages import PAGE_SPECS, SitePage

WIDTHS = {"mobile-360": (360, 740), "desktop-1280": (1280, 800)}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("key", list(PAGE_SPECS))
def test_page_has_no_serious_a11y_violations(
    page, society_content, assert_no_serious_a11y_violations, key, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    SitePage(page, key).open(lang)
    assert_no_serious_a11y_violations()


EMPTY_STATE_TESTIDS = {
    "about": "about-empty",
    "telescopes": "telescopes-empty",
    "prices": "prices-empty",
    "schedule": "hours-empty",
    "contact": "hours-empty",
}


@pytest.mark.parametrize("key", list(EMPTY_STATE_TESTIDS))
def test_empty_state_has_no_serious_a11y_violations(page, assert_no_serious_a11y_violations, key):
    """No society data in the database: every page renders its empty state accessibly."""
    page.set_viewport_size({"width": 360, "height": 740})
    SitePage(page, key).open("sr")
    expect(page.get_by_test_id(EMPTY_STATE_TESTIDS[key]).first).to_be_visible()
    if key == "schedule":
        expect(page.get_by_test_id("meetings-empty")).to_be_visible()
    assert_no_serious_a11y_violations()
