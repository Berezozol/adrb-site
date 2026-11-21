"""360 px layout: no horizontal scrolling on any page; the menu lists eight items."""

import pytest
from playwright.sync_api import expect

from pages.blog_pages import BlogListPage, BlogPostPage, BlogTagPage
from pages.events_pages import (
    FULL_NAV_TESTIDS,
    EventDetailPage,
    EventsArchivePage,
    EventsListPage,
    HomeFeedsPage,
)
from pages.society_pages import NEW_PAGE_KEYS, SitePage

MOBILE = {"width": 360, "height": 740}


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("key", NEW_PAGE_KEYS)
def test_no_horizontal_scroll_at_360(page, society_content, key, lang):
    page.set_viewport_size(MOBILE)
    site_page = SitePage(page, key).open(lang)
    assert site_page.scroll_width() <= 360


def _stage3_pages(page, content):
    return {
        "home": HomeFeedsPage(page),
        "events": EventsListPage(page),
        "archive": EventsArchivePage(page),
        "event": EventDetailPage(page, content.event_slug),
        "event-cancelled": EventDetailPage(page, content.cancelled_slug),
        "blog": BlogListPage(page),
        "post": BlogPostPage(page, content.post_slug),
        "tag": BlogTagPage(page, content.tag_slug),
    }


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize(
    "key", ["home", "events", "archive", "event", "event-cancelled", "blog", "post", "tag"]
)
def test_events_and_blog_pages_do_not_scroll_horizontally_at_360(
    page, events_blog_content, key, lang
):
    page.set_viewport_size(MOBILE)
    site_page = _stage3_pages(page, events_blog_content)[key].open(lang)
    assert site_page.scroll_width() <= 360


def test_mobile_menu_opens_with_eight_items(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventsListPage(page).open("sr")
    site_page.open_menu()
    assert len(FULL_NAV_TESTIDS) == 8
    for testid in FULL_NAV_TESTIDS:
        expect(site_page.header.get_by_test_id(testid)).to_be_visible()
    expect(site_page.header.get_by_test_id("nav-events")).to_have_attribute("aria-current", "page")


def test_event_page_marks_no_menu_item_as_current(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventDetailPage(page, events_blog_content.event_slug).open("sr")
    site_page.open_menu()
    expect(site_page.header.locator("[aria-current='page']")).to_have_count(0)
