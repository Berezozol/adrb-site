"""axe-core, WCAG A/AA of any impact: no violations on the public pages."""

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
from pages.sky_pages import HomeSkyPage, SkyPage
from pages.society_pages import PAGE_SPECS, SitePage

LANGS = ["sr", "sr-latn", "en"]
WIDTHS = {"mobile-360": (360, 740), "desktop-1280": (1280, 800)}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", list(PAGE_SPECS))
def test_page_has_no_wcag_violations(
    page, society_content, assert_no_wcag_violations, key, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    SitePage(page, key).open(lang)
    assert_no_wcag_violations()


EMPTY_STATE_TESTIDS = {
    "about": "about-empty",
    "telescopes": "telescopes-empty",
    "prices": "prices-empty",
    "schedule": "hours-empty",
    "contact": "hours-empty",
}


@pytest.mark.parametrize("key", list(EMPTY_STATE_TESTIDS))
def test_empty_state_has_no_wcag_violations(page, assert_no_wcag_violations, key):
    """No society data in the database: every page renders its empty state accessibly."""
    page.set_viewport_size({"width": 360, "height": 740})
    SitePage(page, key).open("sr")
    expect(page.get_by_test_id(EMPTY_STATE_TESTIDS[key]).first).to_be_visible()
    if key == "schedule":
        expect(page.get_by_test_id("meetings-empty")).to_be_visible()
    assert_no_wcag_violations()


def _stage3_page(page, key, content):
    return {
        "home": lambda: HomeFeedsPage(page),
        "events": lambda: EventsListPage(page),
        "archive": lambda: EventsArchivePage(page),
        "event": lambda: EventDetailPage(page, content.event_slug),
        "event-cancelled": lambda: EventDetailPage(page, content.cancelled_slug),
        "event-held": lambda: EventDetailPage(page, content.past_slug),
        "blog": lambda: BlogListPage(page),
        "post": lambda: BlogPostPage(page, content.post_slug),
        "tag": lambda: BlogTagPage(page, content.tag_slug),
    }[key]()


STAGE3_KEYS = [
    "home",
    "events",
    "archive",
    "event",
    "event-cancelled",
    "event-held",
    "blog",
    "post",
    "tag",
]


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", STAGE3_KEYS)
def test_events_and_blog_pages_have_no_wcag_violations(
    page, events_blog_content, assert_no_wcag_violations, key, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    _stage3_page(page, key, events_blog_content).open(lang)
    assert_no_wcag_violations()


STAGE3_EMPTY = {
    "events": (EventsListPage, "empty"),
    "archive": (EventsArchivePage, "empty"),
    "blog": (BlogListPage, "empty"),
    "home": (HomeFeedsPage, "events_empty"),
}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("key", STAGE3_EMPTY)
def test_events_and_blog_empty_states_have_no_wcag_violations(
    page, assert_no_wcag_violations, key, size, scheme
):
    """No events or posts in the database: the empty states render accessibly."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    page_class, empty_attribute = STAGE3_EMPTY[key]
    site_page = page_class(page).open("sr")
    expect(getattr(site_page, empty_attribute)).to_be_visible()
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
@pytest.mark.parametrize(
    "forecast_state",
    ["fresh", "stale", "empty", "session", "no_days", "not_yet", "session_stale"],
    indirect=True,
)
def test_forecast_pages_have_no_wcag_violations(
    page, forecast_state, assert_no_wcag_violations, page_class, lang, size, scheme
):
    """Forecast page and home widget in every state of the cache (AC-26).

    ``session``: observatory evenings and a closed night; ``no_days``: one "not available" line
    with the phone; ``not_yet``: two cards and a "forecast arrives two days earlier" line;
    ``session_stale``: the "out of date" note. Time is frozen for the last four.
    """
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    site_page = page_class(page).open(lang)
    on_home = page_class is HomeForecastPage  # the home block: the observatory evenings only
    if forecast_state == "empty":
        expect(site_page.empty).to_be_visible()
    elif forecast_state == "no_days":
        expect(site_page.no_data).to_be_visible()
        expect(site_page.phone_check).to_be_visible()
    elif forecast_state == "not_yet":
        expect(site_page.day_cards).to_have_count(2)
        if on_home:
            expect(site_page.other_nights).to_be_visible()
        else:
            expect(site_page.no_data).to_be_visible()
    else:
        expect(site_page.day_cards).to_have_count(2 if on_home else 3)
        if forecast_state == "session_stale":
            expect(site_page.stale_note).to_be_visible()
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "mars"])
@pytest.mark.parametrize("mars_state", ["fresh", "stale", "empty"], indirect=True)
def test_mars_pages_have_no_wcag_violations(
    page, mars_state, assert_no_wcag_violations, page_class, lang, size, scheme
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
    assert_no_wcag_violations()


SKY_STATES = ["tonight", "chosen", "past", "empty"]


def _open_sky_state(page, dates, lang, state):
    """The sky page for tonight, a past night, or a night without a row."""
    sky = SkyPage(page)
    if state == "tonight":
        return sky.open(lang)
    night = {"chosen": dates.next_night, "past": dates.past, "empty": dates.empty}[state]
    sky.open_night(lang, night)
    if state == "empty":
        expect(sky.empty).to_be_visible()
    elif state == "past":
        expect(sky.past_note).to_be_visible()
    else:
        expect(sky.date_label).to_have_count(1)
    return sky


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("state", SKY_STATES)
def test_sky_page_has_no_wcag_violations(
    page, sky_nights, assert_no_wcag_violations, state, lang, size, scheme
):
    """/nebo/ tonight (with planets), a past night with its note, an empty night."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    _open_sky_state(page, sky_nights, lang, state)
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
def test_sky_page_with_an_invalid_date_has_no_wcag_violations(
    page, sky_nights, assert_no_wcag_violations, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    sky = SkyPage(page).open_night(lang, "garbage")
    expect(sky.invalid).to_be_visible()
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("sky_state", ["night", "empty"], indirect=True)
def test_home_sky_block_has_no_wcag_violations(
    page, sky_state, assert_no_wcag_violations, lang, size, scheme
):
    """The home page with the sky block: with a night, and with nothing calculated yet."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    home = HomeSkyPage(page).open(lang)
    expect(home.moon if sky_state == "night" else home.empty).to_be_visible()
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_forecast_with_the_moon_note_has_no_wcag_violations(
    page, forecast_with_moon, assert_no_wcag_violations, page_class, size, scheme
):
    """The Moon note and the darkness line (a tinted slab) keep their contrast in both themes."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    forecast = page_class(page).open("sr")
    expect(forecast.day_cards).to_have_count(2 if page_class is HomeForecastPage else 3)
    expect(page.get_by_test_id("forecast-darkness").first).to_be_visible()
    if page_class is ForecastPage:  # the home evenings are not "go": no Moon note there
        expect(page.get_by_test_id("verdict-moon").first).to_be_visible()
    assert_no_wcag_violations()


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_forecast_without_day_data_has_no_wcag_violations(
    page, forecast_no_days, assert_no_wcag_violations, page_class, lang, size, scheme
):
    """AC-15: the single "no forecast yet" line (dashed frame) is accessible in both themes."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    site_page = page_class(page).open(lang)
    if page_class is HomeForecastPage:
        # Monday: owner's decision of 2026-12-15 (F3): no verdict for either evening, so the home
        # block is one "forecast arrives" line instead of two state cards.
        expect(site_page.day_cards).to_have_count(0)
        expect(page.get_by_test_id("forecast-pending")).to_be_visible()
    else:
        expect(page.get_by_test_id("forecast-no-data")).to_be_visible()
    assert_no_wcag_violations()
