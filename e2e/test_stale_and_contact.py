"""Re-critique N1 and N2 (spec 2026-12-10-critique-fixes, section 12): AC-69, AC-71, AC-72, AC-73.

N1: the "out of date" note stands next to the verdict it qualifies (forecast block, answer card,
event of an observing evening). N2: the contact page starts with "where we are", and every "how
to get there" button lands on ``/kontakt/#directions``.

The clock is frozen at Thursday 10 December 2026, 16:00 Belgrade (``T1``); 7Timer is 10 hours old
and its last fetch failed, so the verdicts rest on out-of-date data.
"""

import re
from datetime import UTC, datetime

import pytest
from design_checks import JS_TEXT_RATIOS, MIN_TEXT_CONTRAST
from playwright.sync_api import expect
from scenario_data.forecast_moments import T1

from pages.events_pages import EventDetailPage
from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.society_pages import ContactPage, HomeVisitPage

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
SIZES = {"mobile-360": (360, 780), "desktop-1280": (1280, 800)}
TAP_TARGET = 44
STALE_EVENT_SLUG = "javno-posmatranje-stale-e2e"


def use_viewport(page, size: tuple[int, int], scheme: str = "light") -> None:
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)


def assert_no_horizontal_scroll(page, width: int) -> None:
    assert page.evaluate("document.scrollingElement.scrollWidth") <= width


@pytest.fixture
def stale_home(society_content, frozen_forecast) -> None:
    """T1, hours H, the answer card has a verdict computed from a stale 7Timer."""
    frozen_forecast(T1, seventimer_age_hours=10, seventimer_failed=True)


@pytest.fixture
def stale_event(stale_home) -> str:
    """An observing event on Friday 11 December, 20:00 Belgrade, in the stale forecast."""
    from apps.events.models import Event

    Event.objects.create(
        title_sr="Јавно посматрање",
        title_en="Public observing",
        slug=STALE_EVENT_SLUG,
        kind="observation",
        status="published",
        starts_at=datetime(2026, 12, 11, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 11, 21, 0, tzinfo=UTC),
        location_sr="Опсерваторија, Калемегдан",
        location_en="Observatory, Kalemegdan",
    )
    return STALE_EVENT_SLUG


@pytest.fixture
def contact_world(society_content) -> None:
    """Every section of the contact page has content: coordinates, e-mail, legal numbers."""
    from decimal import Decimal

    from apps.core.models import SiteSettings

    SiteSettings.objects.filter(pk=1).update(
        observatory_lat=Decimal("44.8225"),
        observatory_lon=Decimal("20.4500"),
        pib="100000001",
        registration_number="07000001",
        bank_account="160-000000000000-00",
    )


# --- AC-69: the note stands above the day cards, once, and not among the sources ------------


@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
@pytest.mark.parametrize("forecast_state", ["session_stale"], indirect=True)
def test_the_stale_note_stands_above_the_day_cards_not_among_the_sources(
    page, forecast_state, page_class, size
):
    """AC-69: ``forecast-stale`` is one, above ``forecast-days`` and outside the sources."""
    use_viewport(page, size)
    forecast = page_class(page).open("sr")
    expect(forecast.stale_note).to_have_count(1)
    expect(forecast.stale_note).to_be_visible()
    days = page.get_by_test_id("forecast-days")
    expect(days).to_be_visible()
    note_box, days_box = forecast.stale_note.bounding_box(), days.bounding_box()
    assert note_box is not None and days_box is not None
    assert note_box["y"] + note_box["height"] <= days_box["y"] + 1, (note_box, days_box)
    expect(forecast.sources.get_by_test_id("forecast-stale")).to_have_count(0)
    # The words "(застарело)" stay on the line of the source itself.
    expect(forecast.updated("7timer")).to_contain_text("(застарело)")
    assert_no_horizontal_scroll(page, size[0])


@pytest.mark.parametrize("forecast_state", ["session_stale"], indirect=True)
def test_the_stale_note_of_the_home_block_is_inside_the_verdict_section(page, forecast_state):
    """AC-69: on the home page the note lives in ``section[data-testid=forecast-verdict]``."""
    home = HomeForecastPage(page).open("sr")
    section = page.locator('section[data-testid="forecast-verdict"]')
    expect(section.get_by_test_id("forecast-stale")).to_have_count(1)
    expect(section.get_by_test_id("forecast-days")).to_have_count(1)
    expect(home.stale_note).to_have_count(1)


@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_fresh_data_has_no_stale_note_and_no_stale_mark(page, forecast_fresh, page_class):
    """AC-69/AC-71: without out-of-date data neither the note nor the mark exists."""
    forecast = page_class(page).open("sr")
    expect(forecast.stale_note).to_have_count(0)
    expect(page.get_by_test_id("verdict-stale")).to_have_count(0)


# --- AC-71: the mark beside the verdict badge ---------------------------------------------------


def _assert_mark_beside_badge(mark, badge) -> None:
    expect(mark).to_have_count(1)
    expect(mark).to_be_visible()
    expect(badge).to_have_count(1)
    assert mark.evaluate(
        "(el, badge) => !!(badge.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)",
        badge.element_handle(),
    ), "verdict-stale must follow the badge"
    mark_box, badge_box = mark.bounding_box(), badge.bounding_box()
    assert mark_box is not None and badge_box is not None
    gap = mark_box["y"] - (badge_box["y"] + badge_box["height"])
    assert gap <= 48, (mark_box, badge_box)  # on the same line or the line right below


def test_the_answer_card_marks_the_verdict_as_based_on_stale_data(page, stale_home):
    """AC-71: ``verdict-stale`` follows the badge inside ``visit-verdict`` of the answer card."""
    home = HomeVisitPage(page).open("sr")
    verdict = home.answer.get_by_test_id("visit-verdict")
    expect(verdict).to_be_visible()
    mark = verdict.get_by_test_id("verdict-stale")
    _assert_mark_beside_badge(mark, verdict.get_by_test_id("verdict-badge"))
    expect(mark).not_to_have_text("")


def test_the_event_of_an_observing_evening_marks_its_forecast(page, stale_event):
    """AC-71: ``verdict-stale`` follows the badge inside ``event-forecast``."""
    event = EventDetailPage(page, stale_event).open("sr")
    expect(event.forecast).to_be_visible()
    mark = event.forecast.get_by_test_id("verdict-stale")
    _assert_mark_beside_badge(mark, event.forecast.get_by_test_id("verdict-badge"))


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
@pytest.mark.parametrize("where", ["home", "event"])
def test_the_stale_mark_keeps_the_contrast_and_fits_the_screen(
    page, stale_event, where, size, scheme
):
    """AC-71: the text of the mark is at least 5.8:1 against its backdrop; no sideways scroll."""
    use_viewport(page, size, scheme)
    if where == "home":
        HomeVisitPage(page).open("sr")
    else:
        EventDetailPage(page, stale_event).open("sr")
    # On the home page the day cards of the forecast carry a mark too (AC-30): take the card's.
    scope = page.get_by_test_id("visit-answer") if where == "home" else page
    mark = scope.get_by_test_id("verdict-stale")
    expect(mark).to_have_count(1)
    expect(mark).to_be_visible()
    rows = mark.evaluate(JS_TEXT_RATIOS)
    assert rows, "the mark has no text of its own"
    weak = [row for row in rows if row[1] < MIN_TEXT_CONTRAST]
    assert not weak, weak
    assert_no_horizontal_scroll(page, size[0])


@pytest.mark.parametrize("lang", ["sr-latn", "en"])
def test_the_stale_mark_is_shown_in_every_language(page, stale_home, lang):
    """AC-71: the mark is there in the other languages too (the text is not asserted)."""
    HomeVisitPage(page).open(lang)
    expect(page.get_by_test_id("visit-answer").get_by_test_id("verdict-stale")).to_be_visible()


# --- AC-72: the order and the size of the contact page ------------------------------------------


@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
def test_the_contact_page_lists_where_hours_details_legal_in_that_order(page, contact_world, size):
    """AC-72: top to bottom: where, hours, details, legal."""
    use_viewport(page, size)
    contact = ContactPage(page).open("sr")
    for locator in (contact.where, contact.hours, contact.details, contact.legal):
        expect(locator).to_be_visible()
    names, tops = zip(*contact.section_tops(), strict=True)
    assert list(tops) == sorted(tops), contact.section_tops()
    assert names == ("contact-where", "contact-hours", "contact-details", "contact-legal")
    assert_no_horizontal_scroll(page, size[0])


def test_the_where_section_holds_the_address_and_the_map_and_is_the_anchor(page, contact_world):
    """AC-72: ``section#directions`` is ``contact-where``; the map button is inside it."""
    contact = ContactPage(page).open("sr")
    expect(page.locator("section#directions")).to_have_attribute("data-testid", "contact-where")
    expect(contact.where.get_by_role("heading", level=2)).to_be_visible()
    expect(contact.where.locator("address")).to_contain_text("Горњи град 16")
    expect(contact.where.get_by_test_id("map-link")).to_be_visible()
    expect(contact.legal.get_by_role("heading", level=2)).to_be_visible()


def test_the_where_section_has_no_invented_route_text(page, contact_world):
    """AC-72: without a route text there is no "how to get there" part, only address and map."""
    contact = ContactPage(page).open("sr")
    expect(contact.where).to_be_visible()
    expect(contact.directions).to_have_count(0)
    expect(contact.where.get_by_role("heading", level=3)).to_have_count(0)


@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
def test_phone_email_and_map_links_are_44_px_tall(page, contact_world, size):
    """AC-72: touch targets of the phone, the e-mail and the map button."""
    use_viewport(page, size)
    contact = ContactPage(page).open("sr")
    for name, link in (
        ("phone", contact.phone_link),
        ("email", contact.email_link),
        ("map", contact.map_link),
    ):
        expect(link).to_have_count(1)
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET - 0.5, (name, box)


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
def test_the_contact_page_has_no_serious_a11y_violations(
    page, contact_world, assert_no_serious_a11y_violations, size, scheme
):
    """AC-72: axe, two themes, phone and desktop, with every section filled in."""
    use_viewport(page, size, scheme)
    ContactPage(page).open("sr")
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("lang", LANGS)
def test_the_contact_page_fits_a_phone_in_every_language(page, contact_world, lang):
    """AC-72: ``sr``, ``sr-latn`` and ``en`` render the page without sideways scroll."""
    use_viewport(page, SIZES["mobile-360"])
    contact = ContactPage(page).open(lang)
    assert contact.html_lang() == lang
    expect(contact.legal).to_be_visible()
    assert_no_horizontal_scroll(page, 360)


# --- AC-73: "how to get there" lands on the section, not under the header -----------------------


@pytest.mark.parametrize("size", SIZES.values(), ids=SIZES.keys())
def test_the_directions_button_leads_to_the_where_section_in_view(
    page, contact_world, frozen_forecast, size
):
    """AC-73: click ``visit-directions`` -> ``/kontakt/#directions``; the section is in view."""
    frozen_forecast(T1)
    use_viewport(page, size)
    home = HomeVisitPage(page).open("sr")
    expect(home.directions).to_have_attribute("href", re.compile(r"/sr/kontakt/#directions$"))
    home.directions.click()
    page.wait_for_url(re.compile(r"/sr/kontakt/#directions$"))
    contact = ContactPage(page)
    expect(contact.directions_anchor).to_be_in_viewport()
    header = contact.header.bounding_box()
    section = contact.directions_anchor.bounding_box()
    assert header is not None and section is not None
    assert section["y"] >= header["y"] + header["height"] - 1, (header, section)
    assert section["y"] + section["height"] > 0, section
