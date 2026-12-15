"""Stage E2 "the visitor's path" (spec 2026-12-10): from the answer card to the observatory door.

AC-34 the two buttons of the answer card on a phone; AC-37 the price of a fact never breaks in
the middle; AC-40 the headings of the event lists (axe ``heading-order``); AC-41/AC-42 the
invitation ``next-visit`` and the event of an observing evening seen in a browser (axe, 360 px,
three languages, two themes, tap targets). AC-38/AC-39 (header, breadcrumbs) are in
``test_mobile_layout.py``; AC-43 (the "Управа" fills in the directions) in
``test_directions_admin.py``.

The clock is frozen at Thursday 10 December 2026, 16:00 Belgrade (``T1``): the nearest public
observing is Friday 11 December, 20:00 (hours H: Friday and Saturday from 20:00).
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest
from playwright.sync_api import expect
from scenario_data.forecast_moments import FRIDAY, T1, T4

from pages.events_pages import EventDetailPage, EventsArchivePage, EventsListPage
from pages.forecast_pages import ForecastPage
from pages.mars_pages import MarsPage
from pages.sky_pages import SkyPage
from pages.society_pages import HomeVisitPage, NextVisitBlock

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
TAP_TARGET = 44  # px (design/README.md)
PRICE_NOTE_SR = "Цена није потврђена. Проверите телефоном."
PRICE_NOTE_EN = "The price is not confirmed. Check by phone."

JS_CONTENT_WIDTH = """el => {
  const card = el.closest('[data-testid="visit-answer"]');
  const s = getComputedStyle(card);
  const sides = ['paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth'];
  const taken = sides.reduce((sum, key) => sum + parseFloat(s[key]), 0);
  const inner = card.getBoundingClientRect().width - taken;
  return {inner, width: el.getBoundingClientRect().width};
}"""
JS_MIN_HEIGHTS = "el => [el, ...el.querySelectorAll('*')].map(n => getComputedStyle(n).minHeight)"
JS_ONE_LINE = """el => {
  const style = getComputedStyle(el);
  return {
    lines: el.getClientRects().length,
    height: el.getBoundingClientRect().height,
    lineHeight: parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.5,
    right: el.getBoundingClientRect().right,
  };
}"""
JS_FOLLOWS = """(first, second) =>
  !!(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING)"""


@dataclass(frozen=True)
class EveningContent:
    event_slug: str
    cancelled_slug: str


@pytest.fixture
def observing_evening(frozen_forecast) -> EveningContent:
    """Thursday 16:00, hours H, data covering the three nights, an unconfirmed entrance price.

    An observing event on Friday without its own price (the entrance comes from the price
    list), and a cancelled one on Saturday.
    """
    from apps.events.models import Event
    from apps.society.models import PriceItem

    frozen_forecast(T1)
    PriceItem.objects.create(
        category="observatory",
        name_sr="Улаз",
        name_en="Entrance",
        price_rsd=400,
        unit_sr="по особи",
        unit_en="per person",
        note_sr=PRICE_NOTE_SR,
        note_en=PRICE_NOTE_EN,
    )
    Event.objects.create(
        title_sr="Јавно посматрање",
        title_en="Public observing",
        slug="javno-posmatranje-e2e",
        kind="observation",
        status="published",
        starts_at=datetime(2026, 12, 11, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 11, 21, 0, tzinfo=UTC),
        location_sr="Опсерваторија, Калемегдан",
        location_en="Observatory, Kalemegdan",
    )
    Event.objects.create(
        title_sr="Отказано посматрање",
        title_en="Cancelled observing",
        slug="otkazano-posmatranje-e2e",
        kind="observation",
        status="cancelled",
        starts_at=datetime(2026, 12, 12, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 12, 21, 0, tzinfo=UTC),
    )
    return EveningContent("javno-posmatranje-e2e", "otkazano-posmatranje-e2e")


@pytest.fixture
def visitor_world(observing_evening, mars_fresh, sky_nights) -> EveningContent:
    """``observing_evening`` plus Mars photos and sky nights (all read on the frozen clock)."""
    return observing_evening


# --- AC-34, AC-37: the answer card on a phone ----------------------------------------------------


@pytest.fixture
def home_with_400(society_content, frozen_forecast):
    """The home page at T1 with the price of the observatory at 400."""
    from apps.society.models import PriceItem

    frozen_forecast(T1)
    PriceItem.objects.filter(category="observatory").update(price_rsd=400)


@pytest.mark.parametrize(
    ("lang", "call_text"), [("sr", "Позовите: 011 303-2133"), ("en", "Call us: 011 303-2133")]
)
def test_the_answer_card_has_two_full_width_buttons_and_a_plain_sub_line(
    page, home_with_400, lang, call_text
):
    """AC-34: ``visit-call`` and ``visit-directions`` fill the card, >= 44 px, no tap box in sub."""
    page.set_viewport_size(MOBILE)
    home = HomeVisitPage(page).open(lang)
    expect(home.call).to_have_text(call_text)
    expect(home.call).to_have_attribute("href", "tel:+381113032133")
    expect(home.directions).to_have_attribute("href", re.compile(rf"/{lang}/kontakt/#directions$"))
    expect(home.sub.get_by_role("link")).to_have_count(0)
    for button in (home.call, home.directions):
        expect(button).to_be_visible()
        measured = button.evaluate(JS_CONTENT_WIDTH)
        assert abs(measured["inner"] - measured["width"]) <= 1, measured
        box = button.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET, box
    # The two buttons stand one under the other on a phone.
    call_box, directions_box = home.call.bounding_box(), home.directions.bounding_box()
    assert call_box is not None and directions_box is not None
    assert directions_box["y"] >= call_box["y"] + call_box["height"] - 1, (call_box, directions_box)
    assert TAP_TARGET not in {
        round(float(value[:-2]))
        for value in home.sub.evaluate(JS_MIN_HEIGHTS)
        if value.endswith("px")
    }


def test_the_secondary_button_is_not_the_primary_one(page, home_with_400):
    """AC-33 seen by the eye: the call is the primary button, the directions the secondary one."""
    home = HomeVisitPage(page).open("sr")
    call_color = home.call.evaluate("el => getComputedStyle(el).backgroundColor")
    directions_color = home.directions.evaluate("el => getComputedStyle(el).backgroundColor")
    assert call_color != directions_color, (call_color, directions_color)


def test_the_price_of_a_fact_stays_on_one_line_at_360(page, home_with_400):
    """AC-37: ``span.fact-price`` starts with a no-break space and never wraps inside."""
    page.set_viewport_size(MOBILE)
    home = HomeVisitPage(page).open("sr")
    price = home.fact_price("observatory")
    expect(price).to_have_count(1)
    text = price.text_content() or ""
    assert text.startswith(" · "), repr(text)
    assert "400 дин." in text.replace(" ", " "), repr(text)
    measured = price.evaluate(JS_ONE_LINE)
    assert measured["lines"] == 1, measured
    assert measured["height"] < measured["lineHeight"] * 1.5, measured
    assert measured["right"] <= MOBILE["width"], measured


# --- AC-40: the headings before the lists of events ----------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_the_lists_of_events_have_a_heading_before_the_list(page, events_blog_content, lang):
    upcoming = EventsListPage(page).open(lang)
    expected = {
        "sr": "Предстојећи догађаји",
        "sr-latn": "Predstojeći događaji",
        "en": "Upcoming events",
    }
    expect(upcoming.list_heading).to_have_text(expected[lang])
    expect(upcoming.list_heading).to_be_visible()
    handle = upcoming.event_list.first.element_handle()
    assert upcoming.list_heading.evaluate(JS_FOLLOWS, handle)

    archive = EventsArchivePage(page).open(lang)
    expected = {"sr": "Списак догађаја", "sr-latn": "Spisak događaja", "en": "List of events"}
    expect(archive.list_heading).to_have_text(expected[lang])
    expect(archive.list_heading).to_have_class(re.compile(r"\bvisually-hidden\b"))
    handle = archive.event_list.first.element_handle()
    assert archive.list_heading.evaluate(JS_FOLLOWS, handle)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    "page_class", [EventsListPage, EventsArchivePage], ids=["upcoming", "archive"]
)
def test_the_lists_of_events_keep_the_heading_order(
    page, events_blog_content, run_axe, page_class, lang
):
    """AC-40: axe ``heading-order`` (a moderate rule, so not part of the serious/critical gate)."""
    page.set_viewport_size(MOBILE)
    page_class(page).open(lang)
    assert run_axe(rules=["heading-order"]) == []


# --- AC-41, AC-42: the invitation at the end of the forecast, sky and Mars pages -----------------

INVITATION_PAGES = {"forecast": ForecastPage, "sky": SkyPage, "mars": MarsPage}
WHEN = {
    "sr": "Следеће јавно посматрање: петак, 11. децембар, од 20:00",
    "en": "Next public observing: Friday, 11 December, from 20:00",
}


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("key", list(INVITATION_PAGES))
def test_the_invitation_closes_the_page_and_names_the_next_evening(page, visitor_world, key, lang):
    INVITATION_PAGES[key](page).open(lang)
    block = NextVisitBlock(page)
    expect(block.root).to_be_visible()
    if key == "forecast":
        # N10 (AC-86): the sources come after the invitation, and the Friday card above it
        # already carries the verdict, so the invitation does not repeat it.
        assert block.last_section_testid() != "next-visit"
        expect(block.verdict).to_have_count(0)
    else:
        assert block.last_section_testid() == "next-visit"
        expect(block.verdict.get_by_test_id("verdict-badge")).to_have_count(1)
        expect(block.verdict).to_contain_text("за петак" if lang == "sr" else "for Friday")
    expect(block.heading).to_have_text("Дођите на посматрање" if lang == "sr" else "Come observing")
    expect(block.when).to_have_text(WHEN[lang])
    expect(block.directions).to_have_text(
        "Адреса и контакт" if lang == "sr" else "Address and contact"
    )
    expect(block.directions).to_have_attribute("href", re.compile(rf"/{lang}/kontakt/#directions$"))
    if key == "forecast":
        expect(block.forecast_link).to_have_count(0)
    else:
        expect(block.forecast_link).to_have_attribute("href", re.compile(rf"/{lang}/prognoza/$"))


def test_the_invitation_says_tonight_on_an_observing_evening(page, frozen_forecast):
    """AC-41: on Friday (a public evening) the line is "Вечерас посматрамо од 20:00"."""
    frozen_forecast(T4)
    ForecastPage(page).open("sr")
    expect(NextVisitBlock(page).when).to_have_text("Вечерас посматрамо од 20:00")


def test_the_home_page_has_no_invitation_block(page, observing_evening):
    """Owner's decision of 2026-12-15 (F2) replaces AC-7 of 2026-12-14: the answer is on the
    first screen, so the home page ends with the membership band, not with ``next-visit``."""
    HomeVisitPage(page).open("sr")
    expect(NextVisitBlock(page).root).to_have_count(0)
    expect(page.get_by_test_id("visit-answer")).to_be_visible()


def test_the_invitation_needs_the_hours_of_the_observatory(page, site_settings):
    """No hours of the observatory: the page ends without the block."""
    ForecastPage(page).open("sr")
    expect(NextVisitBlock(page).root).to_have_count(0)


# --- AC-28...AC-32 in a browser: the event of an observing evening ------------------------------


def test_the_observing_event_shows_price_phone_way_and_the_forecast_of_its_evening(
    page, observing_evening
):
    event = EventDetailPage(page, observing_evening.event_slug).open("sr")
    expect(event.price).to_have_attribute("data-source", "price-list")
    expect(event.price).to_contain_text("400 дин.")
    expect(event.price).to_contain_text(PRICE_NOTE_SR)
    expect(event.phone).to_have_text("011 303-2133")
    expect(event.phone).to_have_attribute("href", "tel:+381113032133")
    expect(event.directions).to_have_text("Адреса и контакт")
    expect(event.directions).to_have_attribute("href", re.compile(r"/sr/kontakt/#directions$"))

    expect(event.forecast).to_be_visible()
    expect(event.forecast.get_by_role("heading", level=2)).to_have_text("Прогноза за ово вече")
    expect(event.forecast.get_by_test_id("forecast-window")).to_be_visible()
    badge = event.forecast.get_by_test_id("verdict-badge")
    expect(badge).to_have_count(1)
    verdict_text = (badge.text_content() or "").strip()
    expect(event.forecast_link).to_have_text("Детаљна прогноза")
    event.forecast_link.click()
    forecast = ForecastPage(page)
    expect(forecast.root).to_be_visible()
    card = forecast.day_cards.and_(page.locator(f'[data-date="{FRIDAY.isoformat()}"]'))
    expect(card.get_by_test_id("verdict-badge")).to_have_text(re.compile(re.escape(verdict_text)))


def test_the_observing_event_in_english(page, observing_evening):
    event = EventDetailPage(page, observing_evening.event_slug).open("en")
    expect(event.price).to_contain_text("400 RSD")
    expect(event.price).to_contain_text(PRICE_NOTE_EN)
    expect(event.directions).to_have_text("Address and contact")
    expect(event.forecast.get_by_role("heading", level=2)).to_have_text("Forecast for this evening")


def test_a_cancelled_observing_has_a_state_block_and_no_phone_or_forecast(page, observing_evening):
    event = EventDetailPage(page, observing_evening.cancelled_slug).open("sr")
    expect(event.cancelled_state).to_be_visible()
    expect(event.cancelled_state).to_contain_text("Отказано. Овај догађај је отказан.")
    expect(event.cancelled_state.locator("svg use[href='#i-no']")).to_have_count(1)
    expect(event.cancelled_state.get_by_role("link")).to_have_attribute(
        "href", re.compile(r"/sr/dogadjaji/$")
    )
    for locator in (
        event.phone,
        event.directions,
        event.forecast,
        event.google_link,
        event.ics_link,
    ):
        expect(locator).to_have_count(0)


# --- AC-42: accessible, fits a phone, 3 languages x 2 themes -------------------------------------

SCENES = {
    "home": lambda page, content: HomeVisitPage(page),
    "event": lambda page, content: EventDetailPage(page, content.event_slug),
    "event-cancelled": lambda page, content: EventDetailPage(page, content.cancelled_slug),
    "forecast": lambda page, content: ForecastPage(page),
    "sky": lambda page, content: SkyPage(page),
    "mars": lambda page, content: MarsPage(page),
}
# Buttons (``.btn``) of each scene that must be tap targets.
BUTTONS = {
    "home": ("visit-call", "visit-directions"),
    "event": ("event-google-link", "event-ics-link", "event-phone"),
    "forecast": ("next-visit-directions",),
    "sky": ("next-visit-directions",),
    "mars": ("next-visit-directions",),
}


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", list(SCENES))
def test_the_visitor_path_is_accessible_and_fits_a_phone(
    page, visitor_world, assert_no_serious_a11y_violations, key, lang, scheme
):
    page.set_viewport_size(MOBILE)
    page.emulate_media(color_scheme=scheme)
    SCENES[key](page, visitor_world).open(lang)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    for testid in BUTTONS.get(key, ()):
        button = page.get_by_test_id(testid)
        expect(button).to_be_visible()
        box = button.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET, (testid, box)
    assert_no_serious_a11y_violations()
