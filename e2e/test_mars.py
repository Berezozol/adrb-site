"""Scenarios 7 and 8: the Mars photos on the home page and on "Марс данас".

The rows come from the ORM fixtures ``mars_fresh`` / ``mars_stale`` / ``mars_state`` (the set M1,
spec 6.3.4, without frame 106). Preview files are served by ``page.route`` in the fixtures.
The fixtures freeze the clock at ``DEFAULT_MOMENT``: ``fetched_at`` is counted back from it.
"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect
from scenario_data.mars_set import CURIOSITY, DISPLAYED, HOME_DISPLAYED, NOT_DISPLAYED, PERSEVERANCE

from pages.mars_pages import HomeMarsPage, MarsPage


def assert_page_shows_m1(mars: MarsPage) -> None:
    expect(mars.rovers).to_have_count(2)
    assert mars.rover_photo_ids(PERSEVERANCE, 3) == DISPLAYED[PERSEVERANCE]
    assert mars.rover_photo_ids(CURIOSITY, 5) == DISPLAYED[CURIOSITY]
    for api_id in NOT_DISPLAYED:
        expect(mars.card(api_id).root).to_have_count(0)


# --- scenario 7 -------------------------------------------------------------------------------


def test_home_strip_shows_four_photos_with_credit_and_sol(page, mars_fresh):
    home = HomeMarsPage(page).open("sr")
    expect(home.strip).to_be_visible()
    cards = home.cards(4)
    assert [card.api_id for card in cards] == HOME_DISPLAYED
    for card in cards:
        card.expect_image_loaded()
        expect(card.credit).to_be_visible()
        expect(card.credit).to_contain_text("NASA/JPL-Caltech")
        expect(card.sol).to_be_visible()
        expect(card.nasa_link).to_have_count(0)
    expect(cards[0].sol).to_have_text("Сол 2024")  # 104, the Mast Zoom camera of sol 2024
    expect(home.updated("perseverance")).to_have_attribute("data-state", "fresh")
    expect(home.stale_note).to_have_count(0)


def test_home_link_opens_the_mars_page_with_every_rover(page, mars_fresh):
    home = HomeMarsPage(page).open("sr")
    mars = home.open_mars_page()
    assert urlsplit(page.url).path == "/sr/mars/"
    assert_page_shows_m1(mars)
    first = mars.card(101)
    expect(first.rover).to_have_text("Персеверанс")
    expect(first.sol).to_have_text("Сол 2032")
    # AC-90: the caption names the camera in words of the language (code SKYCAM), not the raw name.
    expect(first.camera).to_have_text("Камера за небо (MEDA)")
    expect(first.camera).not_to_have_text("MEDA Skycam")
    expect(first.date).to_have_attribute("datetime", "2026-11-07T12:12:25+01:00")
    expect(first.date).to_have_text("7. новембар 2026, 12:12")
    expect(first.credit).to_contain_text("NASA/JPL-Caltech/CAB")
    href = first.mars_api_link.get_attribute("href")
    assert href is not None and href.endswith("/photos/101")  # opened by nobody: no external call
    expect(first.nasa_link).to_have_attribute("href", "https://mars.nasa.gov/raw/101")
    expect(mars.card(103).nasa_link).to_have_count(0)  # the one photo without a NASA link
    expect(mars.stale_note).to_have_count(0)
    for card in mars.cards(8):
        card.expect_image_loaded()
        expect(card.credit).to_be_visible()


def test_mars_page_in_english_has_translated_title_and_alt(page, mars_fresh):
    mars = MarsPage(page).open("en")
    expect(mars.heading).to_have_text("Mars today")
    expect(mars.card(101).image).to_have_attribute(
        "alt", "Perseverance rover, sol 2032, Sky camera (MEDA)"
    )
    expect(mars.card(101).camera).to_have_text("Sky camera (MEDA)")
    expect(mars.card(101).root).to_have_attribute("data-camera", "SKYCAM")
    expect(mars.card(101).rover).to_have_text("Perseverance")
    expect(mars.card(101).sol).to_have_text("Sol 2032")
    assert mars.html_lang() == "en"


def test_mars_page_alt_text_in_serbian(page, mars_fresh):
    mars = MarsPage(page).open("sr")
    expect(mars.heading).to_have_text("Марс данас")
    expect(mars.card(101).image).to_have_attribute(
        "alt", "Ровер Персеверанс, сол 2032, Камера за небо (MEDA)"
    )


def test_mars_page_in_latin_serbian_has_no_cyrillic(page, mars_fresh):
    mars = MarsPage(page).open("sr-latn")
    expect(mars.heading).to_have_text("Mars danas")
    visible = mars.visible_text()
    assert not any("Ѐ" <= char <= "ӿ" for char in visible), visible


def test_mars_menu_item_leads_to_the_page_and_is_current(page, mars_fresh):
    home = HomeMarsPage(page).open("sr")
    home.open_menu()
    home.nav_link("nav-mars").click()
    page.wait_for_url(lambda url: url.endswith("/sr/mars/"))
    mars = MarsPage(page)
    expect(mars.root).to_be_visible()
    expect(mars.nav_link("nav-mars")).to_have_attribute("aria-current", "page")


# --- scenario 8, variant A: Mars API is down, the cache is old --------------------------------


@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "page"])
def test_stale_photos_stay_with_a_note_and_without_error_text(page, mars_stale, page_class):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    site_page = page_class(page)
    response = page.goto(site_page.path("sr"))
    assert response is not None and response.status == 200
    expect(site_page.root).to_be_visible()
    if page_class is HomeMarsPage:
        assert site_page.photo_ids(4) == HOME_DISPLAYED
    else:
        assert_page_shows_m1(site_page)
    perseverance = site_page.updated("perseverance")
    expect(perseverance).to_have_attribute("data-state", "stale")
    expect(perseverance).to_contain_text("ажурирано пре")
    expect(perseverance).to_contain_text("12")
    expect(site_page.stale_note.first).to_be_visible()
    expect(site_page.stale_note.first).to_have_class(re.compile(r"\bstale-note\b"))
    expect(site_page.stale_note.first).to_have_text("Снимци се већ неко време нису ажурирали.")
    expect(site_page.stale_icon.first).to_have_count(1)
    expect(perseverance).to_contain_text("(застарело)")
    html = page.content()
    # No bare "503": it collides with canvas width/height attributes.
    for secret in (
        "MarsApiUnavailable: perseverance: Mars API returned HTTP 503 (db_unavailable)",
        "MarsApi",
        "db_unavailable",
        "HTTP 503",
        "503 Service",
    ):
        assert secret not in site_page.visible_text()
        assert secret not in html
    assert errors == []


# --- scenario 8, variant B: nothing cached ----------------------------------------------------


@pytest.mark.parametrize("mars_state", ["empty"], indirect=True)
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "page"])
def test_empty_cache_shows_a_message_without_error(page, mars_state, page_class):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    site_page = page_class(page)
    response = page.goto(site_page.path("sr"))
    assert response is not None and response.status == 200
    expect(site_page.root).to_be_visible()
    expect(site_page.empty).to_be_visible()
    expect(site_page.empty).to_contain_text("Снимци са Марса тренутно нису доступни.")
    expect(site_page.photos).to_have_count(0)
    # AC-21: the empty state offers the sky over Belgrade as the next step.
    expect(site_page.empty_next).to_have_text("Погледајте небо над Београдом вечерас")
    expect(site_page.empty_next).to_have_attribute("href", re.compile(r"/sr/nebo/$"))
    expect(site_page.updated("perseverance")).to_have_attribute("data-state", "missing")
    expect(site_page.updated("curiosity")).to_have_attribute("data-state", "missing")
    assert errors == []


# --- no external requests from the browser ----------------------------------------------------


@pytest.mark.parametrize("mars_state", ["fresh", "empty"], indirect=True)
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "page"])
def test_browser_makes_no_requests_outside_the_live_server(page, base_url, mars_state, page_class):
    """No mars.nasa.gov, no Mars API: previews come from our own ``/media/`` (strict guard)."""
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    site_page = page_class(page).open("sr")
    if mars_state == "fresh":
        for card in site_page.cards(4 if page_class is HomeMarsPage else 8):
            card.expect_image_loaded()
    page.wait_for_load_state("networkidle")
    assert foreign == []
