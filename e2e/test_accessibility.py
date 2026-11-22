"""axe-core: no serious/critical violations on the home page, society pages, events and blog."""

import pytest
from playwright.sync_api import expect

from pages.blog_pages import BlogListPage, BlogPostPage, BlogTagPage
from pages.events_pages import (
    EventDetailPage,
    EventsArchivePage,
    EventsListPage,
    HomeFeedsPage,
)
from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.mars_pages import HomeMarsPage, MarsPage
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


def _stage3_page(page, key, content):
    return {
        "home": lambda: HomeFeedsPage(page),
        "events": lambda: EventsListPage(page),
        "archive": lambda: EventsArchivePage(page),
        "event": lambda: EventDetailPage(page, content.event_slug),
        "event-cancelled": lambda: EventDetailPage(page, content.cancelled_slug),
        "blog": lambda: BlogListPage(page),
        "post": lambda: BlogPostPage(page, content.post_slug),
        "tag": lambda: BlogTagPage(page, content.tag_slug),
    }[key]()


STAGE3_KEYS = ["home", "events", "archive", "event", "event-cancelled", "blog", "post", "tag"]


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("key", STAGE3_KEYS)
def test_events_and_blog_pages_have_no_serious_a11y_violations(
    page, events_blog_content, assert_no_serious_a11y_violations, key, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    _stage3_page(page, key, events_blog_content).open(lang)
    assert_no_serious_a11y_violations()


STAGE3_EMPTY = {
    "events": (EventsListPage, "empty"),
    "archive": (EventsArchivePage, "empty"),
    "blog": (BlogListPage, "empty"),
    "home": (HomeFeedsPage, "events_empty"),
}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("key", STAGE3_EMPTY)
def test_events_and_blog_empty_states_have_no_serious_a11y_violations(
    page, assert_no_serious_a11y_violations, key, size, scheme
):
    """No events or posts in the database: the empty states render accessibly."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    page_class, empty_attribute = STAGE3_EMPTY[key]
    site_page = page_class(page).open("sr")
    expect(getattr(site_page, empty_attribute)).to_be_visible()
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
@pytest.mark.parametrize("forecast_state", ["fresh", "stale", "empty"], indirect=True)
def test_forecast_pages_have_no_serious_a11y_violations(
    page, forecast_state, assert_no_serious_a11y_violations, page_class, lang, size, scheme
):
    """Forecast page and home widget: with data, with a stale source, with an empty cache."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    site_page = page_class(page).open(lang)
    if forecast_state == "empty":
        expect(site_page.empty).to_be_visible()
    else:
        expect(site_page.day_cards).to_have_count(2)
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "mars"])
@pytest.mark.parametrize("mars_state", ["fresh", "stale", "empty"], indirect=True)
def test_mars_pages_have_no_serious_a11y_violations(
    page, mars_state, assert_no_serious_a11y_violations, page_class, lang, size, scheme
):
    """Mars page and home strip: with photos, with an old cache, with nothing cached."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    site_page = page_class(page).open(lang)
    if mars_state == "empty":
        expect(site_page.empty).to_be_visible()
    else:
        for card in site_page.cards(4 if page_class is HomeMarsPage else 8):
            card.expect_image_loaded()
    assert_no_serious_a11y_violations()
