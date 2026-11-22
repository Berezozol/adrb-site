"""360 px layout: no horizontal scrolling on any page; the menu lists ten items."""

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
from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.mars_pages import HomeMarsPage, MarsPage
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


def test_mobile_menu_opens_with_ten_items(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventsListPage(page).open("sr")
    site_page.open_menu()
    assert len(FULL_NAV_TESTIDS) == 10
    for testid in FULL_NAV_TESTIDS:
        expect(site_page.header.get_by_test_id(testid)).to_be_visible()
    expect(site_page.header.get_by_test_id("nav-events")).to_have_attribute("aria-current", "page")


def test_event_page_marks_no_menu_item_as_current(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventDetailPage(page, events_blog_content.event_slug).open("sr")
    site_page.open_menu()
    expect(site_page.header.locator("[aria-current='page']")).to_have_count(0)


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_forecast_pages_do_not_scroll_horizontally_at_360(page, forecast_fresh, page_class, lang):
    page.set_viewport_size(MOBILE)
    site_page = page_class(page).open(lang)
    expect(site_page.day_cards).to_have_count(2)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= 360


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_forecast_tables_scroll_inside_their_wrapper_at_360(page, forecast_fresh, lang):
    page.set_viewport_size(MOBILE)
    forecast = ForecastPage(page).open(lang)
    expect(forecast.tables).not_to_have_count(0)
    # Every table sits in a ``.table-wrap`` (own horizontal scroll), none sticks out of the page.
    assert forecast.wrapped_tables.count() == forecast.tables.count()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= 360


def test_mobile_menu_on_the_forecast_page_marks_only_the_forecast(page, forecast_fresh):
    page.set_viewport_size(MOBILE)
    forecast = ForecastPage(page).open("sr")
    forecast.open_menu()
    for testid in FULL_NAV_TESTIDS:
        expect(forecast.header.get_by_test_id(testid)).to_be_visible()
    expect(forecast.header.locator("[aria-current='page']")).to_have_count(1)
    expect(forecast.header.get_by_test_id("nav-forecast")).to_have_attribute("aria-current", "page")


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "mars"])
def test_mars_pages_do_not_scroll_horizontally_at_360(page, mars_fresh, page_class, lang):
    page.set_viewport_size(MOBILE)
    site_page = page_class(page).open(lang)
    for card in site_page.cards(4 if page_class is HomeMarsPage else 8):
        card.expect_image_loaded()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= 360


def test_mobile_menu_on_the_mars_page_marks_only_mars(page, mars_fresh):
    page.set_viewport_size(MOBILE)
    mars = MarsPage(page).open("sr")
    mars.open_menu()
    for testid in FULL_NAV_TESTIDS:
        expect(mars.header.get_by_test_id(testid)).to_be_visible()
    expect(mars.header.locator("[aria-current='page']")).to_have_count(1)
    expect(mars.header.get_by_test_id("nav-mars")).to_have_attribute("aria-current", "page")
