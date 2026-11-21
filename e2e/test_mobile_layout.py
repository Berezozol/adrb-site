"""360 px layout: no horizontal scrolling on the society pages; the menu lists six items."""

import pytest
from playwright.sync_api import expect

from pages.society_pages import NAV_TESTIDS, NEW_PAGE_KEYS, SitePage

MOBILE = {"width": 360, "height": 740}


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("key", NEW_PAGE_KEYS)
def test_no_horizontal_scroll_at_360(page, society_content, key, lang):
    page.set_viewport_size(MOBILE)
    site_page = SitePage(page, key).open(lang)
    assert site_page.scroll_width() <= 360


def test_mobile_menu_opens_with_six_items(page, society_content):
    page.set_viewport_size(MOBILE)
    site_page = SitePage(page, "telescopes").open("sr")
    site_page.open_menu()
    assert len(NAV_TESTIDS) == 6
    for testid in NAV_TESTIDS:
        expect(site_page.header.get_by_test_id(testid)).to_be_visible()
    expect(site_page.header.get_by_test_id("nav-telescopes")).to_have_attribute(
        "aria-current", "page"
    )
