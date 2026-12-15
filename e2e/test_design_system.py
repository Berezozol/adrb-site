"""Stage D3 "Club" design system: tokens, contrast, fonts, hero card, verdicts, menu, past event."""

import re
from urllib.parse import urlsplit

import pytest
from design_checks import (
    JS_FOCUS_RING,
    JS_FONT_FAMILIES,
    JS_PAIR_RATIOS,
    JS_SELF_RATIO,
    JS_SMALL_TARGETS,
    JS_TEXT_RATIOS,
    JS_TOKENS,
    MIN_TEXT_CONTRAST,
    TEXT_PAIRS,
    TOKENS,
)
from playwright.sync_api import expect

from pages.events_pages import EventDetailPage, EventsListPage
from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.home_page import HomePage

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
TAP_TARGET = 44


def _theme_index(scheme: str) -> int:
    return 0 if scheme == "light" else 1


def _set_manual_theme(page, theme: str) -> None:
    """Choose the theme with the real switch (it stores the choice and sets ``data-theme``)."""
    home = HomePage(page)
    if home.theme() != theme:
        home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", theme)


@pytest.fixture
def site_everything(site_settings, home_sections, events_blog_content, forecast_fresh, mars_fresh):
    """Content for every public page (the Mars previews are answered by ``page.route``)."""
    from scenario_data.sky import make_night, sky_dates

    dates = sky_dates()
    for night in (dates.tonight, dates.next_night, dates.after_next, dates.past):
        make_night(night)
    return events_blog_content, dates


def public_paths(content, dates, lang: str) -> dict[str, str]:
    """Every public page of the site for ``lang`` keyed by a readable name."""
    base = f"/{lang}/"
    return {
        "home": base,
        "about": f"{base}o-drustvu/",
        "telescopes": f"{base}teleskopi/",
        "prices": f"{base}cene/",
        "schedule": f"{base}raspored/",
        "contact": f"{base}kontakt/",
        "events": f"{base}dogadjaji/",
        "archive": f"{base}dogadjaji/arhiva/",
        "event": f"{base}dogadjaji/{content.event_slug}/",
        "event-cancelled": f"{base}dogadjaji/{content.cancelled_slug}/",
        "event-held": f"{base}dogadjaji/{content.past_slug}/",
        "blog": f"{base}blog/",
        "post": f"{base}blog/{content.post_slug}/",
        "tag": f"{base}blog/tag/{content.tag_slug}/",
        "forecast": f"{base}prognoza/",
        "mars": f"{base}mars/",
        "sky": f"{base}nebo/",
        "sky-night": f"{base}nebo/?datum={dates.next_night.isoformat()}",
    }


PAGE_KEYS = [
    "home",
    "about",
    "telescopes",
    "prices",
    "schedule",
    "contact",
    "events",
    "archive",
    "event",
    "event-cancelled",
    "event-held",
    "blog",
    "post",
    "tag",
    "forecast",
    "mars",
    "sky",
    "sky-night",
]


# --- AC-1: tokens ------------------------------------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_tokens_follow_the_system_colour_scheme(page, scheme):
    """AC-1: with no stored choice the theme comes from ``prefers-color-scheme``."""
    page.emulate_media(color_scheme=scheme)
    HomePage(page).open("sr")
    computed = page.evaluate(JS_TOKENS, list(TOKENS))
    expected = {name: pair[_theme_index(scheme)] for name, pair in TOKENS.items()}
    assert computed == expected


@pytest.mark.parametrize("system", SCHEMES)
@pytest.mark.parametrize("chosen", SCHEMES)
def test_tokens_follow_the_manual_theme_switch(page, system, chosen):
    """AC-1: the switch overrides the system scheme, in both directions."""
    page.emulate_media(color_scheme=system)
    HomePage(page).open("sr")
    _set_manual_theme(page, chosen)
    computed = page.evaluate(JS_TOKENS, list(TOKENS))
    assert computed == {name: pair[_theme_index(chosen)] for name, pair in TOKENS.items()}


# --- AC-2: contrast ----------------------------------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_token_text_pairs_have_enough_contrast(page, scheme):
    """AC-2: every text pair of the design table is at least 5.8:1 in the computed colours."""
    page.emulate_media(color_scheme=scheme)
    HomePage(page).open("sr")
    rows = page.evaluate(JS_PAIR_RATIOS, [list(pair) for pair in TEXT_PAIRS])
    assert len(rows) == len(TEXT_PAIRS)
    weak = [(fg, bg, round(value, 2)) for fg, bg, value in rows if value < MIN_TEXT_CONTRAST]
    assert not weak, weak


def _assert_text_contrast(page, locator, what: str) -> None:
    rows = locator.first.evaluate(JS_TEXT_RATIOS)
    assert rows, f"{what}: no text found"
    weak = [row for row in rows if row[1] < MIN_TEXT_CONTRAST]
    assert not weak, f"{what}: {weak}"


@pytest.fixture
def home_with_everything(site_settings, society_content, lecture_event, forecast_fresh):
    return None


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_real_elements_keep_the_contrast(page, home_with_everything, scheme, size):
    """AC-2 on the page: the answer card, verdict badges, the footer on ``--hero``, ``.btn``."""
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)
    home = HomePage(page).open("sr")
    _assert_text_contrast(page, page.get_by_test_id("visit-answer"), "answer card")
    _assert_text_contrast(page, page.get_by_test_id("forecast-verdict"), "forecast block")
    _assert_text_contrast(page, page.get_by_test_id("site-footer"), "footer")
    _assert_text_contrast(page, page.get_by_test_id("visit-nearest"), "nearest link")
    _assert_text_contrast(page, home.hero.locator("h1"), "hero heading")

    badges = page.get_by_test_id("verdict-badge")
    assert badges.count() >= 2
    for index in range(badges.count()):
        badge = badges.nth(index)
        ratio, fg, _bg = badge.evaluate(JS_SELF_RATIO)
        # A badge is transparent: its text sits on the card, so measure against the card.
        _assert_text_contrast(page, badge, f"badge {index} ({fg})")

    # The footer's own background is --hero and its text is --on-hero / --hero-muted.
    footer_bg = page.get_by_test_id("site-footer").evaluate(
        "el => getComputedStyle(el).backgroundColor"
    )
    hero = page.evaluate(JS_TOKENS, ["--hero"])["--hero"]
    assert _hex_of(page, footer_bg) == hero

    # Stage E2: two buttons; the call is the primary one (--on-act on --act), the way is secondary.
    button = page.get_by_test_id("visit-call")
    ratio, fg, bg = button.evaluate(JS_SELF_RATIO)
    tokens = page.evaluate(JS_TOKENS, ["--on-act", "--act"])
    assert (fg, bg) == (tokens["--on-act"], tokens["--act"])
    assert ratio >= MIN_TEXT_CONTRAST, ratio
    # The secondary button is transparent: its text sits on the card, so measure against that.
    secondary = page.get_by_test_id("visit-directions")
    assert secondary.evaluate("el => getComputedStyle(el).backgroundColor") != (
        button.evaluate("el => getComputedStyle(el).backgroundColor")
    )
    _assert_text_contrast(page, secondary, "secondary button")


def _hex_of(page, css_color: str) -> str:
    return page.evaluate(
        """(value) => {
          const ctx = document.createElement('canvas').getContext('2d');
          ctx.fillStyle = value; ctx.fillRect(0, 0, 1, 1);
          const d = ctx.getImageData(0, 0, 1, 1).data;
          const part = (c) => c.toString(16).padStart(2, '0');
          return ('#' + part(d[0]) + part(d[1]) + part(d[2])).toUpperCase();
        }""",
        css_color,
    )


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
def test_verdict_badges_on_day_cards_keep_the_contrast(page, forecast_fresh, page_class, scheme):
    page.emulate_media(color_scheme=scheme)
    forecast = page_class(page).open("sr")
    cards = 2 if page_class is HomeForecastPage else 3  # the home block: observatory evenings
    expect(forecast.day_cards).to_have_count(cards)
    for index in range(cards):
        _assert_text_contrast(page, forecast.day_cards.nth(index), f"day card {index}")


# --- AC-3: fonts -------------------------------------------------------------------------------


def test_fonts_are_loaded_and_applied_from_our_own_host(page, base_url, society_content):
    """AC-3: headings in Unbounded, body in Alegreya Sans, files from the live server."""
    own_host = urlsplit(base_url).netloc
    font_requests: list[tuple[str, int]] = []

    def record(response) -> None:
        if re.search(r"\.woff2?(\?|$)", response.url):
            font_requests.append((response.url, response.status))

    page.on("response", record)
    HomePage(page).open("sr")
    families = page.evaluate(JS_FONT_FAMILIES)
    assert "Unbounded" in families, families
    assert "Alegreya Sans" in families, families

    heading_font = page.locator("h1").first.evaluate("el => getComputedStyle(el).fontFamily")
    body_font = page.locator("body").evaluate("el => getComputedStyle(el).fontFamily")
    assert heading_font.replace('"', "").startswith("Unbounded"), heading_font
    assert body_font.replace('"', "").startswith("Alegreya Sans"), body_font

    assert font_requests, "no font file was requested"
    assert all(urlsplit(url).netloc == own_host for url, _status in font_requests), font_requests
    assert all(status == 200 for _url, status in font_requests), font_requests


@pytest.mark.parametrize("lang", LANGS)
def test_no_request_leaves_the_live_server_on_any_public_page(
    page, base_url, site_everything, lang
):
    """AC-3: not a single request (fonts, scripts, images, tiles) goes to another host."""
    content, dates = site_everything
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    for name, path in public_paths(content, dates, lang).items():
        response = page.goto(path)
        assert response is not None and response.status == 200, (name, response)
        page.wait_for_load_state("networkidle")
    assert foreign == []


# --- AC-5: the answer card on the first screen of a phone --------------------------------------


@pytest.fixture
def visit_content(site_settings, society_content, lecture_event, forecast_fresh):
    return lecture_event


@pytest.mark.parametrize("lang", LANGS)
def test_answer_card_fits_the_first_screen_at_360(page, visit_content, lang):
    """AC-5 as changed by AC-39 (2026-12-14): at 360 x 800 the heading, the answer and the call
    button are on the first screen; the card as a whole is taller than that now."""
    page.set_viewport_size({"width": MOBILE["width"], "height": 800})
    page.goto(f"/{lang}/")
    answer = page.get_by_test_id("visit-answer")
    expect(answer).to_be_visible()
    for testid in ("visit-today", "visit-verdict", "visit-facts"):
        expect(page.get_by_test_id(testid)).to_be_visible()
    expect(page.get_by_test_id("visit-call")).to_be_in_viewport(ratio=1)
    expect(page.get_by_test_id("visit-directions")).to_be_visible()
    box = answer.bounding_box()
    assert box is not None
    assert box["y"] >= 0
    expect(page.get_by_role("heading", level=1)).to_be_in_viewport()
    assert page.evaluate("document.scrollingElement.scrollTop") == 0


@pytest.fixture
def visit_content_thursday(site_settings, society_content, lecture_event, frozen_forecast):
    """The same content on the frozen Thursday 10 December 2026, 16:00 (a closed day)."""
    from scenario_data.forecast_moments import T1

    frozen_forecast(T1)
    return lecture_event


def test_answer_card_content_in_serbian(page, visit_content_thursday):
    """The card answers the visitor: tonight / next evening, the verdict, hours and prices.

    The clock is frozen on a Thursday: the observatory is closed, so the card speaks about the
    next observing evening ("посматрања") and does not depend on the day the suite runs.
    """
    page.goto("/sr/")
    expect(page.get_by_test_id("visit-today")).to_contain_text("посматрања")
    expect(page.get_by_test_id("visit-verdict").get_by_test_id("verdict-badge")).to_be_visible()
    facts = page.get_by_test_id("visit-facts")
    expect(facts).to_contain_text("Опсерваторија")
    expect(facts).to_contain_text("100 дин.")
    expect(facts).to_contain_text("Планетаријум")
    # Stage E2: the sub line is plain text, the phone and the way are two buttons.
    expect(page.get_by_test_id("visit-answer").locator("p.sub")).to_have_text(
        "Време и цене проверите телефоном пре доласка"
    )
    expect(page.get_by_test_id("visit-call")).to_have_text("Позовите: 011 303-2133")
    expect(page.get_by_test_id("visit-directions")).to_have_text("Адреса и контакт")
    expect(page.get_by_test_id("visit-nearest")).to_contain_text("Предавање: Марс")


# --- AC-10: the verdict is an icon plus a word -------------------------------------------------

VERDICT_ICON = {"go": "#i-ok", "maybe": "#i-maybe", "no_go": "#i-no"}
VERDICT_TEXT = {"go": "Посматрамо", "no_go": "Не посматрамо"}


def _assert_badge_has_icon_and_text(badge) -> str:
    icon = badge.locator("svg")
    expect(icon).to_have_count(1)
    expect(icon).to_have_attribute("aria-hidden", "true")
    href = icon.locator("use").get_attribute("href")
    text = badge.inner_text().strip()
    assert text, "the verdict badge has no text"
    assert href and href.startswith("#i-"), href
    return href


@pytest.mark.parametrize("forecast_state", ["not_yet"], indirect=True)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "forecast"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_every_day_verdict_is_an_icon_and_a_word(page, forecast_state, page_class, lang):
    """AC-10: day cards on the home widget and on /prognoza/ (go and no_go).

    Thursday 23:30: the evenings of Friday (clear) and Saturday (overcast) have a forecast; both
    the home block and the page show exactly these two cards.
    """
    forecast = page_class(page).open(lang)
    days = forecast.days_by_position(expected=2)
    seen = {}
    for day in days.values():
        href = _assert_badge_has_icon_and_text(day.badge)
        seen[day.verdict] = (href, day.badge.inner_text().strip())
    assert seen["go"][0] == VERDICT_ICON["go"]
    assert seen["no_go"][0] == VERDICT_ICON["no_go"]
    assert seen["go"][1] != seen["no_go"][1]
    if lang == "sr":
        assert seen["go"][1] == VERDICT_TEXT["go"]
        assert seen["no_go"][1] == VERDICT_TEXT["no_go"]


def test_the_hero_verdict_is_an_icon_and_a_word(page, visit_content):
    page.goto("/sr/")
    badge = page.get_by_test_id("visit-verdict").get_by_test_id("verdict-badge")
    expect(badge).to_have_count(1)
    href = _assert_badge_has_icon_and_text(badge)
    assert href in (VERDICT_ICON["go"], VERDICT_ICON["no_go"], VERDICT_ICON["maybe"])
    assert badge.inner_text().strip() in (*VERDICT_TEXT.values(), "Под знаком питања")


# --- AC-11: a held event -----------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_a_held_event_says_so_and_offers_no_calendar_buttons(page, events_blog_content, lang):
    """AC-11: the "held" block, links to upcoming events and the calendar, no add-to-calendar."""
    event = EventDetailPage(page, events_blog_content.past_slug).open(lang)
    held = page.get_by_test_id("event-held")
    expect(held).to_be_visible()
    expect(held.locator("svg")).to_have_count(1)
    expect(held.get_by_role("link")).to_have_count(2)
    upcoming, calendar = held.get_by_role("link").all()
    assert urlsplit(upcoming.get_attribute("href") or "").path == f"/{lang}/dogadjaji/"
    calendar_target = urlsplit(calendar.get_attribute("href") or "")
    assert calendar_target.path == f"/{lang}/dogadjaji/"
    assert calendar_target.fragment == "calendar"
    if lang == "sr":
        expect(held).to_contain_text("Одржано")
    if lang == "en":
        expect(held).to_contain_text("Held")

    expect(event.google_link).to_have_count(0)
    expect(event.ics_link).to_have_count(0)
    expect(page.get_by_test_id("event-registration")).to_have_count(0)
    expect(page.locator("main a[href*='calendar.google.com']")).to_have_count(0)
    expect(page.locator("main a[href$='.ics']")).to_have_count(0)
    expect(page.locator("main a[href^='webcal:']")).to_have_count(0)


def test_the_held_block_links_lead_to_the_upcoming_events_and_the_calendar(
    page, events_blog_content
):
    EventDetailPage(page, events_blog_content.past_slug).open("sr")
    held = page.get_by_test_id("event-held")
    held.get_by_role("link").first.click()
    page.wait_for_url(re.compile(r"/sr/dogadjaji/$"))
    listing = EventsListPage(page)
    expect(listing.cards.filter(has_text="Предавање: Марс")).to_have_count(1)

    page.go_back()
    page.get_by_test_id("event-held").get_by_role("link").nth(1).click()
    page.wait_for_url(re.compile(r"/sr/dogadjaji/#calendar$"))
    expect(listing.subscribe).to_be_in_viewport()


def test_upcoming_and_cancelled_events_are_not_marked_as_held(page, events_blog_content):
    upcoming = EventDetailPage(page, events_blog_content.event_slug).open("sr")
    expect(page.get_by_test_id("event-held")).to_have_count(0)
    expect(upcoming.google_link).to_be_visible()
    expect(upcoming.ics_link).to_be_visible()
    EventDetailPage(page, events_blog_content.cancelled_slug).open("sr")
    expect(page.get_by_test_id("event-held")).to_have_count(0)
    expect(page.get_by_test_id("event-cancelled")).to_be_visible()


# --- AC-12: the menu ---------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [1000, 1280])
def test_desktop_width_shows_the_nav_and_hides_the_details_menu(page, society_content, width, lang):
    page.set_viewport_size({"width": width, "height": 800})
    HomePage(page).open(lang)
    desktop = page.get_by_test_id("nav-desktop")
    expect(desktop).to_be_visible()
    expect(page.get_by_test_id("nav-mobile")).to_be_hidden()
    expect(desktop.locator("a")).to_have_count(11)
    for link in desktop.locator("a").all():
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET - 0.5, box
    assert page.evaluate("document.scrollingElement.scrollWidth") <= width


@pytest.mark.parametrize("width", [360, 720, 999])
def test_narrow_width_shows_the_details_menu_and_hides_the_nav(page, society_content, width):
    page.set_viewport_size({"width": width, "height": 800})
    HomePage(page).open("sr")
    expect(page.get_by_test_id("nav-mobile")).to_be_visible()
    expect(page.get_by_test_id("nav-desktop")).to_be_hidden()
    summary = page.get_by_test_id("nav-mobile").locator("summary")
    box = summary.bounding_box()
    assert box is not None and box["height"] >= TAP_TARGET - 0.5, box
    assert page.evaluate("document.scrollingElement.scrollWidth") <= width


def test_the_menu_opens_and_closes_without_javascript(browser, base_url, society_content):
    context = browser.new_context(
        base_url=base_url, java_script_enabled=False, viewport={"width": 360, "height": 740}
    )
    try:
        page = context.new_page()
        page.goto("/sr/")
        menu = page.get_by_test_id("nav-mobile")
        expect(menu).to_be_visible()
        assert menu.get_attribute("open") is None
        expect(page.get_by_test_id("nav-mobile-about")).to_be_hidden()
        menu.locator("summary").click()
        expect(menu).to_have_attribute("open", "")
        expect(page.get_by_test_id("nav-mobile-about")).to_be_visible()
        expect(menu.locator("a")).to_have_count(11)
        with page.expect_navigation():
            page.get_by_test_id("nav-mobile-about").click()
        assert urlsplit(page.url).path == "/sr/o-drustvu/"
        # The page the visitor landed on is marked as the current item.
        page.get_by_test_id("nav-mobile").locator("summary").click()
        expect(page.get_by_test_id("nav-mobile-about")).to_have_attribute("aria-current", "page")
    finally:
        context.close()


@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_theme_toggle_is_a_real_button_of_at_least_44_px(page, size):
    page.set_viewport_size(size)
    home = HomePage(page).open("sr")
    expect(home.theme_toggle).to_have_role("button")
    box = home.theme_toggle.bounding_box()
    assert box is not None
    assert box["width"] >= TAP_TARGET - 0.5 and box["height"] >= TAP_TARGET - 0.5, box


# --- AC-14: touch targets on every public page -------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("name", PAGE_KEYS)
def test_touch_targets_are_at_least_44_px_at_360(page, site_everything, name, lang):
    content, dates = site_everything
    page.set_viewport_size(MOBILE)
    response = page.goto(public_paths(content, dates, lang)[name])
    assert response is not None and response.status == 200
    page.wait_for_load_state("networkidle")
    page.get_by_test_id("nav-mobile").locator("summary").click()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert page.evaluate(JS_SMALL_TARGETS, TAP_TARGET) == []


# --- AC-15 and E1: nights without a forecast ---------------------------------------------------


@pytest.mark.parametrize("forecast_state", ["no_days"], indirect=True)
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_home_without_any_day_forecast_shows_one_line_and_no_empty_cards(
    page, forecast_state, lang
):
    """Snapshots exist but no night has points (Thursday): one framed block, the phone inside,
    no cards. (On a Monday the evenings are two "arrives two days earlier" cards: see below.)"""
    page.goto(f"/{lang}/")
    widget = page.get_by_test_id("forecast-verdict")
    expect(widget).to_be_visible()
    expect(widget.get_by_test_id("forecast-no-data")).to_have_count(1)
    expect(widget.get_by_test_id("forecast-no-data")).to_be_visible()
    expect(widget.get_by_test_id("forecast-no-data")).to_have_attribute(
        "data-reason", "unavailable"
    )
    expect(widget.get_by_test_id("forecast-day")).to_have_count(0)
    expect(widget.get_by_test_id("verdict-badge")).to_have_count(0)
    expect(widget.get_by_test_id("phone-check")).to_be_visible()
    expect(widget.get_by_test_id("forecast-sources")).to_be_visible()  # the links stay
    if lang == "sr":
        # the real clock decides whether an observatory evening is named before the sentence
        expect(widget.get_by_test_id("forecast-no-data")).to_contain_text(
            re.compile("прогноза тренутно није доступна", re.IGNORECASE)
        )
    expect(widget.get_by_test_id("forecast-no-data").get_by_test_id("phone-check")).to_have_count(1)


def test_home_on_monday_shows_one_line_for_the_evenings_that_wait_for_their_forecast(
    page, forecast_no_days
):
    """Monday, the data ends before Friday: owner's decision of 2026-12-15 (F3) replaces the two
    state cards with one ``forecast-pending`` line, and a link for the closed nights stays."""
    home = HomeForecastPage(page).open("sr")
    expect(home.day_cards).to_have_count(0)
    expect(home.no_data).to_have_count(0)
    pending = page.get_by_test_id("forecast-pending")
    expect(pending).to_be_visible()
    expect(pending).to_have_text(re.compile(r"Прогноза за петак стиже у среду,\s9\.\sдецембра\."))
    expect(home.widget.get_by_test_id("verdict-badge")).to_have_count(0)
    expect(home.other_nights).to_have_count(1)
    expect(home.other_nights.get_by_role("link")).to_have_attribute("href", "/sr/prognoza/")


def test_forecast_page_without_any_day_forecast_has_no_empty_cards(page, forecast_no_days):
    forecast = ForecastPage(page).open("sr")
    expect(page.get_by_test_id("forecast-no-data")).to_have_count(1)
    expect(forecast.day_cards).to_have_count(0)
    expect(forecast.sources).to_be_visible()


@pytest.mark.parametrize("forecast_state", ["first_only"], indirect=True)
def test_one_night_with_data_keeps_its_verdict_and_the_others_say_there_is_none(
    page, forecast_state
):
    """The first night has points; the other two are observatory evenings (frozen Thursday) within
    two days: state cards without a verdict badge (N10, AC-84), each saying it is not available.

    Before N10 these were grey lines and the test ran on the real clock; whether a night without
    data is a card or a line now depends on the weekday, so the clock is frozen.
    """
    # The page shows three nights: Thursday (with data, closed) and the two evenings without.
    forecast = ForecastPage(page).open("sr")
    expect(forecast.day_cards).to_have_count(3)
    expect(forecast.day_cards.first).to_have_attribute("data-verdict", "go")
    states = forecast.day_cards.and_(page.locator(".forecast-day--no-data"))
    expect(states).to_have_count(2)
    for state in states.all():
        expect(state.get_by_test_id("forecast-no-data")).to_have_attribute(
            "data-reason", "unavailable"
        )
        expect(state.get_by_test_id("verdict-badge")).to_have_count(0)
    expect(forecast.day_cards.first.get_by_test_id("verdict-badge")).to_have_count(1)

    # The home block shows the two evenings only, and neither has data: one "not available"
    # block (no cards, no badge) with the phone, and Thursday is the "other nights" line.
    home = HomeForecastPage(page).open("sr")
    expect(home.day_cards).to_have_count(0)
    expect(home.no_data).to_have_count(1)
    expect(home.no_data).to_have_attribute("data-reason", "unavailable")
    expect(home.widget.get_by_test_id("verdict-badge")).to_have_count(0)
    expect(home.phone_check).to_have_count(1)
    expect(home.other_nights).to_have_count(1)


# --- AC-5 (nearest event) ----------------------------------------------------------------------


def test_nearest_event_line_is_in_three_parts_at_360(page, visit_content):
    """AC-10 (2026-12-14): "Најближе · date, time", the title and the place, each on its own
    line. The line is no longer promised to be above the fold at 360 px (only the call button is,
    AC-39); it is one scroll away."""
    page.set_viewport_size({"width": MOBILE["width"], "height": 800})
    page.goto("/sr/")
    nearest = page.get_by_test_id("visit-nearest")
    expect(nearest).to_be_visible()
    expect(nearest.locator(".nearest-when")).to_contain_text("Најближе · ")
    expect(nearest.locator(".nearest-title")).to_have_text("Предавање: Марс")
    expect(nearest.locator(".nearest-place")).to_have_text("Опсерваторија, Калемегдан")
    tops = [
        nearest.locator(selector).bounding_box()
        for selector in (".nearest-when", ".nearest-title", ".nearest-place")
    ]
    assert all(box is not None for box in tops)
    ys = [box["y"] for box in tops if box is not None]
    assert ys == sorted(set(ys)), f"the three parts do not stand on three lines: {ys}"


def test_nearest_event_skips_a_cancelled_one(page, visit_content):
    from apps.events.models import Event
    from pages.events_pages import belgrade_window

    start, end = belgrade_window(2)
    Event.objects.create(
        title_sr="Отказано посматрање",
        title_en="Cancelled observing",
        slug="otkazano-e2e",
        kind="observation",
        status="cancelled",
        starts_at=start,
        ends_at=end,
    )
    page.goto("/sr/")
    nearest = page.get_by_test_id("visit-nearest")
    expect(nearest).to_contain_text("Предавање: Марс")
    expect(nearest).not_to_contain_text("Отказано")


# --- the focus ring of the current language ----------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_keyboard_focus_on_the_current_language_is_visible(page, society_content, scheme, size):
    """The current language is a filled pill: its ring differs from the fill by at least 3:1."""
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)
    page.goto("/sr/")
    current = page.get_by_test_id("lang-sr")
    expect(current).to_have_attribute("aria-current", "true")
    for _ in range(20):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement?.dataset.testid") == "lang-sr":
            break
    else:
        pytest.fail("Tab never reached the current language link")
    expect(current).to_be_focused()
    ratio, ring, fill, style, width = current.evaluate(JS_FOCUS_RING)
    assert style != "none" and width > 0, (style, width)
    tokens = page.evaluate(JS_TOKENS, ["--bg", "--pri"])
    assert fill == tokens["--pri"], fill  # the pill is filled with --pri
    assert ring == tokens["--bg"], ring  # and the ring is --bg, not the fill colour
    assert ratio >= 3, (ratio, ring, fill)
