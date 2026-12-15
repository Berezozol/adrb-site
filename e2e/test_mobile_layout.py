"""360 px layout: no horizontal scrolling on any page; the menu lists eleven items."""

import re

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
from pages.sky_pages import SKY_NAV_TESTIDS, HomeSkyPage, SkyPage
from pages.society_pages import NEW_PAGE_KEYS, SitePage

LANGS = ["sr", "sr-latn", "en"]
MOBILE = {"width": 360, "height": 740}


@pytest.mark.parametrize("lang", LANGS)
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
        "event-held": EventDetailPage(page, content.past_slug),
        "blog": BlogListPage(page),
        "post": BlogPostPage(page, content.post_slug),
        "tag": BlogTagPage(page, content.tag_slug),
    }


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    "key",
    ["home", "events", "archive", "event", "event-cancelled", "event-held", "blog", "post", "tag"],
)
def test_events_and_blog_pages_do_not_scroll_horizontally_at_360(
    page, events_blog_content, key, lang
):
    page.set_viewport_size(MOBILE)
    site_page = _stage3_pages(page, events_blog_content)[key].open(lang)
    assert site_page.scroll_width() <= 360


def test_mobile_menu_opens_with_eleven_items(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventsListPage(page).open("sr")
    site_page.open_menu()
    assert len(SKY_NAV_TESTIDS) == 11
    for testid in SKY_NAV_TESTIDS:
        expect(site_page.nav_link(testid)).to_be_visible()
    expect(site_page.nav_link("nav-events")).to_have_attribute("aria-current", "page")


def test_event_page_marks_no_menu_item_as_current(page, events_blog_content):
    page.set_viewport_size(MOBILE)
    site_page = EventDetailPage(page, events_blog_content.event_slug).open("sr")
    site_page.open_menu()
    expect(site_page.nav_mobile.locator("[aria-current='page']")).to_have_count(0)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_forecast_pages_do_not_scroll_horizontally_at_360(page, forecast_fresh, page_class, lang):
    page.set_viewport_size(MOBILE)
    site_page = page_class(page).open(lang)
    # The home block shows the two observatory evenings; the page shows three nights.
    expect(site_page.day_cards).to_have_count(2 if page_class is HomeForecastPage else 3)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= 360


@pytest.mark.parametrize("lang", LANGS)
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
    for testid in SKY_NAV_TESTIDS:
        expect(forecast.nav_link(testid)).to_be_visible()
    expect(forecast.nav_mobile.locator("[aria-current='page']")).to_have_count(1)
    expect(forecast.nav_link("nav-forecast")).to_have_attribute("aria-current", "page")


@pytest.mark.parametrize("lang", LANGS)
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
    for testid in SKY_NAV_TESTIDS:
        expect(mars.nav_link(testid)).to_be_visible()
    expect(mars.nav_mobile.locator("[aria-current='page']")).to_have_count(1)
    expect(mars.nav_link("nav-mars")).to_have_attribute("aria-current", "page")


TAP_TARGET = 44  # px, CSS pixels (WCAG 2.5.5, design/README.md)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("state", ["tonight", "past", "empty", "invalid"])
def test_sky_page_does_not_scroll_horizontally_at_360(page, sky_nights, state, lang):
    page.set_viewport_size(MOBILE)
    sky = SkyPage(page)
    if state == "tonight":
        sky.open(lang)
        expect(sky.planets.first).to_be_visible()
    else:
        raw = {
            "past": sky_nights.past,
            "empty": sky_nights.empty,
            "invalid": "garbage",
        }[state]
        sky.open_night(lang, raw)
    assert sky.scroll_width() <= 360
    assert page.evaluate("document.scrollingElement.scrollWidth") <= 360


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("sky_state", ["night", "empty"], indirect=True)
def test_home_with_the_sky_block_does_not_scroll_horizontally_at_360(page, sky_state, lang):
    page.set_viewport_size(MOBILE)
    home = HomeSkyPage(page).open(lang)
    expect(home.block).to_be_visible()
    assert home.scroll_width() <= 360


@pytest.mark.parametrize("lang", LANGS)
def test_sky_form_and_night_links_are_big_enough_to_tap_at_360(page, sky_nights, lang):
    """The date field, the button and the neighbouring-night links are at least 44 px high."""
    page.set_viewport_size(MOBILE)
    sky = SkyPage(page).open_night(lang, sky_nights.next_night)
    targets = {
        "date input": sky.date_input,
        "submit": sky.date_submit,
        "previous night": sky.prev_link,
        "next night": sky.next_link,
        "tonight": sky.tonight_link,
    }
    for name, locator in targets.items():
        box = locator.bounding_box()
        assert box is not None, name
        assert box["height"] >= TAP_TARGET, (name, box)
        assert box["width"] >= TAP_TARGET, (name, box)
    # The home link to the sky page is a tap target too.
    home = HomeSkyPage(page).open(lang)
    box = home.link.bounding_box()
    assert box is not None and box["height"] >= TAP_TARGET, box


def test_sky_page_scales_the_planet_rows_to_one_column_at_360(page, sky_nights):
    page.set_viewport_size(MOBILE)
    sky = SkyPage(page).open("sr")
    rows = sky.visible_planets
    expect(rows).to_have_count(3)
    lefts = {round(box["x"]) for box in (rows.nth(i).bounding_box() for i in range(3)) if box}
    assert len(lefts) == 1, lefts


def test_mobile_menu_on_the_sky_page_marks_only_the_sky(page, sky_nights):
    page.set_viewport_size(MOBILE)
    sky = SkyPage(page).open("sr")
    sky.open_menu()
    for testid in SKY_NAV_TESTIDS:
        expect(sky.nav_link(testid)).to_be_visible()
    expect(sky.nav_mobile.locator("[aria-current='page']")).to_have_count(1)
    expect(sky.nav_link("nav-sky")).to_have_attribute("aria-current", "page")


# --- stage E2 (spec 2026-12-10): the header from 720 px, the breadcrumbs on a phone --------------

TABLET = {"width": 720, "height": 800}
BRAND_WIDTHS = [720, 1000, 1280]
# A piece of the society name that survives the transliteration to Latin.
SOCIETY_NAME_PART = {"sr": "Руђер Бошковић", "sr-latn": "Ruđer Bošković", "en": "Ruđer Bošković"}
EVENTS_CRUMB = {"sr": "Догађаји", "sr-latn": "Događaji", "en": "Events"}


def _brand_link(site_page):
    """The link around ``brand-name`` (the logo, "АДРБ" and the full name of the society)."""
    return site_page.header.get_by_test_id("brand-name").locator("xpath=ancestor::a[1]")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", BRAND_WIDTHS)
def test_the_header_shows_the_society_name_from_720_px(page, society_content, width, lang):
    """AC-38: the full name stands next to "АДРБ"; the tools stay in the row of the brand."""
    page.set_viewport_size({"width": width, "height": 800})
    site_page = SitePage(page, "home").open(lang)
    name = site_page.header.get_by_test_id("brand-name")
    expect(name).to_be_visible()
    expect(name).to_contain_text(SOCIETY_NAME_PART[lang])
    box = name.bounding_box()
    assert box is not None and box["width"] > 20 and box["height"] > 8, box
    expect(_brand_link(site_page)).to_have_accessible_name(re.compile(SOCIETY_NAME_PART[lang]))

    assert site_page.scroll_width() <= width
    brand = _brand_link(site_page).bounding_box()
    assert brand is not None
    for testid in ("language-switcher", "theme-toggle"):
        tool = site_page.header.get_by_test_id(testid).bounding_box()
        assert tool is not None, testid
        assert tool["y"] < brand["y"] + brand["height"], (testid, tool, brand)


@pytest.mark.parametrize("lang", LANGS)
def test_the_header_hides_the_society_name_visually_at_360_but_names_the_link(
    page, society_content, lang
):
    page.set_viewport_size(MOBILE)
    site_page = SitePage(page, "home").open(lang)
    box = site_page.header.get_by_test_id("brand-name").bounding_box()
    assert box is not None and box["width"] <= 1 and box["height"] <= 1, box  # visually hidden
    expect(_brand_link(site_page)).to_have_accessible_name(re.compile(SOCIETY_NAME_PART[lang]))
    assert site_page.scroll_width() <= 360


@pytest.mark.parametrize("lang", LANGS)
def test_the_header_of_720_px_does_not_scroll_on_the_events_pages(page, events_blog_content, lang):
    page.set_viewport_size(TABLET)
    pages = (EventsListPage(page), EventDetailPage(page, events_blog_content.event_slug))
    for site_page in pages:
        assert site_page.open(lang).scroll_width() <= TABLET["width"], site_page.path(lang)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", ["event", "archive"])
def test_the_breadcrumbs_keep_only_the_link_on_a_phone(page, events_blog_content, key, lang):
    """AC-39: at 360 the current page (it repeats the title) is hidden, the way back stays."""
    page.set_viewport_size(MOBILE)
    site_page = _stage3_pages(page, events_blog_content)[key].open(lang)
    expect(site_page.current_crumb).to_have_count(1)
    expect(site_page.current_crumb).to_be_hidden()
    expect(site_page.breadcrumbs.get_by_role("link", name=EVENTS_CRUMB[lang])).to_be_visible()


@pytest.mark.parametrize("width", [720, 1280])
@pytest.mark.parametrize("key", ["event", "archive"])
def test_the_breadcrumbs_show_both_items_from_720_px(page, events_blog_content, key, width):
    page.set_viewport_size({"width": width, "height": 800})
    site_page = _stage3_pages(page, events_blog_content)[key].open("sr")
    expect(site_page.current_crumb).to_be_visible()
    expect(site_page.breadcrumbs.get_by_role("link", name=EVENTS_CRUMB["sr"])).to_be_visible()
