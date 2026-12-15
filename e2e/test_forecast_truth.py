"""Stage E1 "the truth of the forecast" (spec 2026-12-10): how the forecast pages look and read.

AC-3 the card of an observatory evening against the card of a closed night; AC-16 the "out of
date" note and the freshness lists without frames and without CSS symbols; AC-18 the invalid-date
notice of the sky page; AC-22 the measure of the card text; AC-23 no spaced em dash in the text;
AC-26 the states of the forecast without horizontal scroll; AC-27 no request leaves the server.

The clock is frozen (``time-machine``) at the moments of ``scenario_data/forecast_moments.py``:
Thursday 10 December 2026, 16:00 Belgrade. The nights are the 10th (closed), 11th and 12th
(observatory evenings, hours H: Friday and Saturday from 20:00).
"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect
from scenario_data.forecast_moments import FRIDAY, SATURDAY, THURSDAY

from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.mars_pages import MarsPage
from pages.sky_pages import SkyPage

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
SIZES = [MOBILE, DESKTOP]
SIZE_IDS = ["mobile-360", "desktop-1280"]

# Verdict -> the colour token of the card frame of an observatory evening.
VERDICT_TOKEN = {"go": "--ok", "maybe": "--maybe", "no_go": "--no"}

JS_BORDER = """(el, token) => {
  const probe = document.createElement('i');
  probe.style.border = `1px solid var(${token})`;
  document.body.appendChild(probe);
  const expected = getComputedStyle(probe).borderTopColor;
  probe.remove();
  const style = getComputedStyle(el);
  return {width: style.borderTopWidth, color: style.borderTopColor, expected};
}"""
JS_BEFORE_CONTENT = "el => getComputedStyle(el, '::before').content"
JS_TEXT_OUTSIDE_CELLS = """el => {
  const copy = el.cloneNode(true);
  copy.querySelectorAll('td, th, script, style, svg').forEach((node) => node.remove());
  return copy.textContent.replace(/\\s+/g, ' ');
}"""
SPACED_EM_DASH = " — "


def use_scheme(page, size, scheme) -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


# --- AC-3: the card of an observatory evening against the card of a closed night ----------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", ["session"], indirect=True)
def test_observatory_evening_has_a_verdict_frame_and_a_closed_night_has_a_plain_one(
    page, forecast_state, page_class, scheme
):
    """AC-3: a 2 px frame in the verdict colour (dome first) against a 1 px ``--border`` one."""
    use_scheme(page, DESKTOP, scheme)
    forecast = page_class(page).open("sr")
    on_home = page_class is HomeForecastPage
    # The home block shows the two observatory evenings only (the closed Thursday is one line).
    days = forecast.days_by_position(expected=2 if on_home else 3)
    expected_dates = [FRIDAY, SATURDAY] if on_home else [THURSDAY, FRIDAY, SATURDAY]
    assert [day.date for day in days.values()] == expected_dates

    if on_home:
        expect(forecast.day_cards.and_(page.locator("[data-session=false]"))).to_have_count(0)
        expect(forecast.other_nights).to_have_count(1)
        evenings = (0, 1)
    else:
        closed = days[0]
        assert not closed.is_session
        expect(closed.closed).to_be_visible()
        expect(closed.session).to_have_count(0)
        frame = closed.root.evaluate(JS_BORDER, "--border")
        assert frame["width"] == "1px", frame
        assert frame["color"] == frame["expected"], frame
        expect(closed.closed.locator("svg[aria-hidden='true'] use[href='#i-dash']")).to_have_count(
            1
        )
        evenings = (1, 2)

    for position in evenings:
        evening = days[position]
        assert evening.is_session
        expect(evening.session).to_be_visible()
        expect(evening.closed).to_have_count(0)
        frame = evening.root.evaluate(JS_BORDER, VERDICT_TOKEN[evening.verdict or ""])
        assert frame["width"] == "2px", (evening.verdict, frame)
        assert frame["color"] == frame["expected"], (evening.verdict, frame)
        expect(
            evening.session.locator("svg[aria-hidden='true'] use[href='#i-dome']")
        ).to_have_count(1)
        # The line is the first element after the head of the card.
        assert (
            evening.head.evaluate("el => el.nextElementSibling.dataset.testid")
            == "forecast-session"
        )


@pytest.mark.parametrize("forecast_state", ["session"], indirect=True)
def test_the_two_kinds_of_evening_say_what_they_are_in_every_language(page, forecast_state):
    """AC-1/AC-2 seen by a visitor: the title of the days and the closed-night line."""
    expected = {
        "sr": ("Наредне три ноћи", "Опсерваторија је ове вечери затворена за јавност"),
        "en": ("The next three nights", "The observatory is closed to the public this evening"),
    }
    for lang, (title, closed_text) in expected.items():
        forecast = ForecastPage(page).open(lang)
        expect(forecast.days_title).to_have_text(title)
        expect(forecast.day_cards.nth(0).get_by_test_id("forecast-closed")).to_contain_text(
            closed_text
        )
        expect(forecast.day_cards.nth(1).get_by_test_id("forecast-closed")).to_have_count(0)


# --- AC-16: "out of date" without frames and without CSS symbols --------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", ["session_stale"], indirect=True)
def test_a_stale_forecast_is_a_framed_free_line_with_svg_icons(
    page, forecast_state, page_class, size, scheme
):
    use_scheme(page, size, scheme)
    forecast = page_class(page).open("sr")
    expect(forecast.stale_note).to_be_visible()
    expect(forecast.stale_note).to_have_class(re.compile(r"\bstale-note\b"))
    assert forecast.stale_note.evaluate("el => getComputedStyle(el).borderTopWidth") == "0px"
    expect(forecast.stale_icon).to_have_count(1)
    items = forecast.source_items
    expect(items).to_have_count(2)
    for item in items.all():
        assert item.evaluate(JS_BEFORE_CONTENT) == "none"
        expect(item.locator("svg")).to_have_count(1)
    stale = forecast.updated("7timer")
    expect(stale).to_have_attribute("data-state", "stale")
    expect(stale.locator("svg use[href='#i-clock']")).to_have_count(1)


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_a_stale_mars_cache_is_a_frame_free_line_with_svg_icons(page, mars_stale, size, scheme):
    use_scheme(page, size, scheme)
    mars = MarsPage(page).open("sr")
    expect(mars.stale_note).to_be_visible()
    expect(mars.stale_note).to_have_class(re.compile(r"\bstale-note\b"))
    assert mars.stale_note.evaluate("el => getComputedStyle(el).borderTopWidth") == "0px"
    expect(mars.stale_icon).to_have_count(1)
    expect(mars.update_items.first).to_be_visible()
    for item in mars.update_items.all():
        assert item.evaluate(JS_BEFORE_CONTENT) == "none"
        expect(item.locator("svg")).to_have_count(1)
    expect(mars.updated("perseverance").locator("svg use[href='#i-clock']")).to_have_count(1)


# --- AC-18: the notice of the sky page ----------------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_the_invalid_date_notice_has_an_svg_icon_and_no_css_symbol(page, sky_nights, size, scheme):
    use_scheme(page, size, scheme)
    sky = SkyPage(page).open_night("sr", "1999-01-01")
    expect(sky.invalid).to_be_visible()
    expect(sky.invalid_icon).to_have_count(1)
    assert sky.invalid.evaluate(JS_BEFORE_CONTENT) == "none"


# --- AC-22: the card text is not wider than the lead --------------------------------------------


def test_the_card_text_keeps_the_measure_of_the_lead(page, session_with_moon):
    page.set_viewport_size(DESKTOP)
    forecast = ForecastPage(page).open("sr")
    expect(forecast.lead).to_be_visible()
    lead_box = forecast.lead.bounding_box()
    assert lead_box is not None
    limit = lead_box["width"] + 1
    days = forecast.days_by_position()
    measured = 0
    for day in days.values():
        parts = [day.reasons_list, day.sky, day.session, day.closed, day.window]
        for part in parts:
            for element in part.all():
                box = element.bounding_box()
                assert box is not None
                measured += 1
                assert box["width"] <= limit, (describe(element), box["width"], lead_box["width"])
    assert measured >= 10, measured  # every card has reasons, a window and a session/closed line
    expect(forecast.page.locator(".forecast-sky").first).to_be_visible()


def describe(element) -> str:
    return element.evaluate("el => el.dataset.testid || el.className")


# --- AC-23: no spaced em dash in the phrases of the forecast ------------------------------------


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("forecast_state", ["session", "no_days", "not_yet"], indirect=True)
def test_the_forecast_text_has_no_spaced_em_dash(page, forecast_state, lang):
    """Text outside table cells: the page of the forecast and the block of the home page."""
    forecast = ForecastPage(page).open(lang)
    page_text = forecast.root.evaluate(JS_TEXT_OUTSIDE_CELLS)
    assert len(page_text) > 100, page_text
    assert SPACED_EM_DASH not in page_text, page_text

    home = HomeForecastPage(page).open(lang)
    expect(home.widget).to_be_visible()
    widget_text = home.widget.evaluate(JS_TEXT_OUTSIDE_CELLS)
    assert len(widget_text) > 50, widget_text
    assert SPACED_EM_DASH not in widget_text, widget_text


# --- AC-26: the new states are accessible and fit a phone ---------------------------------------


STATE_CARDS = {"session": 3, "no_days": 0, "not_yet": 2, "session_stale": 3}
# The home block shows the observatory evenings only (the 11th and 12th), never the closed nights.
HOME_STATE_CARDS = {"session": 2, "no_days": 0, "not_yet": 2, "session_stale": 2}


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", list(STATE_CARDS), indirect=True)
def test_states_of_the_forecast_fit_a_phone_without_horizontal_scroll(
    page, forecast_state, page_class, lang, scheme
):
    use_scheme(page, MOBILE, scheme)
    forecast = page_class(page).open(lang)
    on_home = page_class is HomeForecastPage
    expect(forecast.day_cards).to_have_count(
        (HOME_STATE_CARDS if on_home else STATE_CARDS)[forecast_state]
    )
    if forecast_state == "not_yet" and on_home:
        expect(forecast.other_nights).to_be_visible()  # Sunday is one of the "other nights"
    elif forecast_state not in ("session", "session_stale"):
        expect(forecast.no_data.first).to_be_visible()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]


# --- AC-27: no request leaves the live server ---------------------------------------------------

PAGES_WITHOUT_EXTERNAL_REQUESTS = ["/sr/prognoza/", "/sr/", "/sr/mars/", "/sr/nebo/"]


@pytest.mark.parametrize("path", PAGES_WITHOUT_EXTERNAL_REQUESTS)
@pytest.mark.parametrize("forecast_state", ["fresh", "empty"], indirect=True)
def test_forecast_mars_and_sky_pages_never_call_a_foreign_host(
    page, base_url, forecast_state, mars_fresh, sky_nights, path
):
    """No 7timer.info, open-meteo.com, mars.nasa.gov: the pages only read the database."""
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    response = page.goto(path)
    assert response is not None and response.status == 200
    page.wait_for_load_state("networkidle")
    assert foreign == []


@pytest.mark.parametrize("path", ["/sr/prognoza/", "/sr/"])
@pytest.mark.parametrize("forecast_state", ["session", "no_days", "not_yet"], indirect=True)
def test_the_new_forecast_states_never_call_a_foreign_host(page, base_url, forecast_state, path):
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    response = page.goto(path)
    assert response is not None and response.status == 200
    page.wait_for_load_state("networkidle")
    assert foreign == []
