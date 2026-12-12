"""Stage E3 "look and polish" (spec 2026-12-10): the quieter, even interface seen in a browser.

AC-47 the member panel in two columns; AC-50 the measure of the price table; AC-53 the grid of the
Mars photos; AC-54 the compact caption of the home strip; AC-57 the 404 page; AC-58 the pills of
the blog; AC-60 the menu that does not move; AC-61 the outline of the skyline in the dark theme;
AC-65 no spaced em dash in the phrases; AC-67 axe, 360 px, three languages and two themes,
no request to a foreign host. Plus the decisions of the team lead after stages E1/E2: the line
of a night without data has no dashed frame, the date button of the sky page is secondary.

The clock is frozen at Thursday 10 December 2026, 16:00 Belgrade (``T1``), like in
``test_visitor_path.py``: the nearest public observing is Friday 11 December, 20:00.
"""

import re
from urllib.parse import urlsplit

import pytest
from design_checks import JS_VAR_COLORS
from playwright.sync_api import expect

from pages.blog_pages import BlogListPage
from pages.events_pages import EventsListPage
from pages.forecast_pages import ForecastPage, HomeForecastPage
from pages.home_page import HomePage
from pages.mars_pages import HomeMarsPage, MarsPage
from pages.sky_pages import SkyPage
from pages.society_pages import (
    HomeMembershipBlock,
    NotFoundPage,
    PricesPage,
    SitePage,
)

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
TABLET = {"width": 720, "height": 900}
DESKTOP = {"width": 1280, "height": 800}
DARK_HORIZON_LINE = "rgb(144, 125, 120)"  # --horizon-line #907D78 of the dark theme (report A1)
DARK_HORIZON_WIDTH = "1.5px"  # --hz-w

JS_ROOT_FONT = "parseFloat(getComputedStyle(document.documentElement).fontSize)"
JS_MOSAIC = """el => {
  const list = el.getBoundingClientRect();
  return {
    left: list.left, width: list.width, gap: parseFloat(getComputedStyle(el).columnGap) || 0,
    cells: [...el.querySelectorAll(':scope > li')].map(li => {
      const box = li.getBoundingClientRect();
      return {left: box.left, top: Math.round(box.top), width: box.width};
    }),
  };
}"""
JS_PILL = """el => {
  const s = getComputedStyle(el);
  return {
    fontWeight: s.fontWeight, color: s.color, backgroundColor: s.backgroundColor,
    borderWidth: s.borderTopWidth, borderStyle: s.borderTopStyle, borderColor: s.borderTopColor,
  };
}"""
JS_FOLLOWS = """(first, second) =>
  !!(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING)"""
JS_NAV_ITEMS = """el => [...el.querySelectorAll('a')].map(a => {
  const box = a.getBoundingClientRect();
  const s = getComputedStyle(a);
  return {
    testid: a.dataset.testid, x: box.x, width: box.width, weight: s.fontWeight,
    current: a.getAttribute('aria-current') === 'page', shadow: s.boxShadow,
  };
})"""
JS_STROKE = """el => {
  const probe = document.createElement('i');
  probe.style.color = 'var(--horizon-line)';
  document.body.appendChild(probe);
  const token = getComputedStyle(probe).color;
  probe.remove();
  const s = getComputedStyle(el);
  return {stroke: s.stroke, width: s.strokeWidth, display: s.display, token};
}"""
JS_PHRASES = """() => {
  const copy = document.body.cloneNode(true);
  copy.querySelectorAll('td, th, script, style, svg, noscript, .visually-hidden')
    .forEach((node) => node.remove());
  return copy.textContent.replace(/\\s+/g, ' ');
}"""
SPACED_EM_DASH = " — "


def use_scheme(page, size, scheme) -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


# --- AC-47: the member panel -------------------------------------------------------------------


def test_the_member_actions_stand_right_of_the_price_on_a_desktop(page, home_sections):
    page.set_viewport_size(DESKTOP)
    page.goto("/sr/")
    block = HomeMembershipBlock(page)
    expect(block.ask).to_be_visible()
    expect(block.email).to_be_visible()
    expect(block.all_prices).to_be_visible()
    info, actions = block.info.bounding_box(), block.actions.bounding_box()
    assert info is not None and actions is not None
    assert actions["x"] >= info["x"] + info["width"] - 1, (info, actions)
    # Side by side: the two columns overlap vertically.
    assert actions["y"] < info["y"] + info["height"], (info, actions)
    for action in (block.ask, block.email, block.all_prices):
        box = action.bounding_box()
        assert box is not None and box["x"] >= info["x"] + info["width"] - 1, (action, box)


def test_the_member_panel_is_one_column_with_a_full_width_button_at_360(page, home_sections):
    page.set_viewport_size(MOBILE)
    page.goto("/sr/")
    block = HomeMembershipBlock(page)
    info, actions = block.info.bounding_box(), block.actions.bounding_box()
    assert info is not None and actions is not None
    assert actions["y"] >= info["y"] + info["height"] - 1, (info, actions)
    ask = block.ask.bounding_box()
    assert ask is not None
    assert abs(ask["width"] - actions["width"]) <= 1, (ask, actions)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]


# --- AC-50: the price table keeps a readable measure --------------------------------------------


def test_the_price_table_is_not_wider_than_46_rem(page, society_content):
    page.set_viewport_size(DESKTOP)
    prices = PricesPage(page).open("sr")
    root_font = page.evaluate(JS_ROOT_FONT)
    expect(prices.tables.first).to_be_visible()
    wrap = prices.tables.first.locator("xpath=..").bounding_box()
    assert wrap is not None
    for table in prices.tables.all():
        box = table.bounding_box()
        assert box is not None
        assert box["width"] <= 46 * root_font + 0.5, (box["width"], root_font)
    # The cap is real: the wrapper is wider than the table.
    first = prices.tables.first.bounding_box()
    assert first is not None and wrap["width"] > first["width"] + 1, (wrap, first)


# --- AC-53, AC-54: the Mars photos ---------------------------------------------------------------


# The mosaic of the design pass (report 5a): frames per row, from the top row down.
MOSAIC_ROWS = {
    1: [1],
    2: [2],
    3: [3],
    4: [2, 2],
    5: [3, 2],
    6: [3, 3],
    7: [3, 2, 2],
    8: [3, 3, 2],
    9: [3, 3, 3],
}


@pytest.mark.parametrize("size", [DESKTOP, TABLET], ids=["1280", "720"])
@pytest.mark.parametrize("count", sorted(MOSAIC_ROWS), ids=lambda v: f"{v}-frames")
def test_the_mars_photos_fill_every_row_to_the_full_width(page, seed_rover, count, size):
    """AC-53 (mosaic): every row spans the list (frames + gaps), no hole; credit under each."""
    seed_rover("perseverance", count)
    page.set_viewport_size(size)
    mars = MarsPage(page).open("sr")
    photos = mars.photo_list("perseverance")
    expect(photos).to_have_attribute("data-count", str(count))
    cards = mars.cards(count)
    for card in cards:
        card.expect_image_loaded()
        expect(card.credit).to_be_visible()
    mosaic = photos.evaluate(JS_MOSAIC)
    cells = mosaic["cells"]
    assert len(cells) == count
    rows: dict[int, list[dict]] = {}
    for cell in cells:
        rows.setdefault(cell["top"], []).append(cell)
    ordered = [sorted(row, key=lambda cell: cell["left"]) for _, row in sorted(rows.items())]
    assert [len(row) for row in ordered] == MOSAIC_ROWS[count], cells
    for row in ordered:
        spent = sum(cell["width"] for cell in row) + mosaic["gap"] * (len(row) - 1)
        assert abs(spent - mosaic["width"]) <= 2, (spent, mosaic, row)
        assert abs(row[0]["left"] - mosaic["left"]) <= 1, (mosaic, row)
    if count == 1:
        root_font = page.evaluate(JS_ROOT_FONT)
        assert cells[0]["width"] <= 48 * root_font + 1, cells


@pytest.mark.parametrize(("size", "camera_shown"), [(MOBILE, False), (TABLET, True)])
def test_the_compact_caption_drops_the_camera_on_a_phone(page, mars_fresh, size, camera_shown):
    """AC-54: rover, sol, date and credit stay; the camera shows from 720 px."""
    page.set_viewport_size(size)
    home = HomeMarsPage(page).open("sr")
    expect(home.strip).to_be_visible()
    cards = home.cards(4)
    for card in cards:
        expect(card.rover).to_be_visible()
        expect(card.sol).to_be_visible()
        expect(card.date).to_be_visible()
        expect(card.credit).to_be_visible()
        if camera_shown:
            expect(card.camera).to_be_visible()
        else:
            expect(card.camera).to_be_hidden()


# --- decision 1: the line of a night without data has no dashed frame ---------------------------


@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", ["not_yet"], indirect=True)
def test_the_line_of_one_night_without_data_has_no_dashed_frame(page, forecast_state, page_class):
    """An ordinary night (Sunday) without a forecast stays a grey line; an observatory night
    without one is a state card (N10, the next test)."""
    forecast = page_class(page).open("sr")
    lines = forecast.no_data.and_(page.locator("[data-date]"))
    expect(lines.first).to_be_visible()
    assert lines.count() >= 1
    for line in lines.all():
        assert "empty" not in (line.get_attribute("class") or "").split()
        assert line.evaluate("el => getComputedStyle(el).borderTopStyle") != "dashed"
        # The forecast page has no rule; the bulletin of the home page has a hairline (report 1).
        assert line.evaluate("el => getComputedStyle(el).borderTopWidth") in ("0px", "1px")


@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", ["first_only"], indirect=True)
def test_an_observatory_night_without_data_is_a_dashed_state_card(page, forecast_state, page_class):
    """N10 (AC-84): Friday and Saturday are open evenings without a forecast: two state cards,
    a dashed 2 px frame in ``--muted`` (the "no data" frame), no verdict badge."""
    forecast = page_class(page).open("sr")
    states = forecast.day_cards.and_(page.locator(".forecast-day--no-data"))
    expect(states).to_have_count(2)
    muted = page.evaluate(JS_VAR_COLORS, ["--muted"])["--muted"]
    for card in states.all():
        expect(card).to_have_attribute("data-session", "true")
        expect(card).to_have_attribute("data-reason", "unavailable")
        expect(card.get_by_test_id("verdict-badge")).to_have_count(0)
        frame = card.evaluate(
            "el => { const s = getComputedStyle(el); return [s.borderTopStyle, s.borderTopWidth,"
            " s.borderTopColor]; }"
        )
        assert frame == ["dashed", "2px", muted], frame
    # They are cards, so no ordinary grey line is left for those nights.
    loose = page.locator(
        "xpath=//*[@data-testid='forecast-no-data'][not(ancestor::*[@data-testid='forecast-day'])]"
    )
    expect(loose).to_have_count(0)


@pytest.mark.parametrize("page_class", [ForecastPage, HomeForecastPage], ids=["forecast", "home"])
@pytest.mark.parametrize("forecast_state", ["empty"], indirect=True)
def test_the_empty_forecast_block_keeps_its_dashed_frame(page, forecast_state, page_class):
    forecast = page_class(page).open("sr")
    expect(forecast.empty).to_be_visible()
    assert forecast.empty.evaluate("el => getComputedStyle(el).borderTopStyle") == "dashed"


# --- decision 2: one filled button on the sky page ---------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_the_sky_page_has_one_filled_button_and_the_date_button_is_secondary(
    page, thursday, sky_nights, lang
):
    sky = SkyPage(page).open(lang)
    expect(sky.date_submit).to_have_class(re.compile(r"\bbtn\b"))
    expect(sky.date_submit).to_have_class(re.compile(r"\bsecondary\b"))
    filled = page.locator("main .btn:not(.secondary)")
    expect(filled).to_have_count(1)
    expect(filled).to_have_attribute("data-testid", "next-visit-directions")
    submit_bg = sky.date_submit.evaluate("el => getComputedStyle(el).backgroundColor")
    directions_bg = filled.evaluate("el => getComputedStyle(el).backgroundColor")
    assert submit_bg != directions_bg, (submit_bg, directions_bg)


# --- AC-58: the pills of the blog ---------------------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_tags_and_the_filter_are_the_same_pill(page, events_blog_content, scheme):
    use_scheme(page, DESKTOP, scheme)
    blog = BlogListPage(page).open("sr")
    expect(blog.tag_links.first).to_be_visible()
    tag = blog.tag_links.first.evaluate(JS_PILL)
    other = blog.filter_observations
    expect(other).not_to_have_attribute("aria-current", "page")
    assert other.evaluate(JS_PILL) == tag
    assert tag["borderWidth"] == "1px" and tag["borderStyle"] == "solid", tag


def test_the_rss_link_comes_after_the_list_and_the_pagination(page, events_blog_content):
    blog = BlogListPage(page).open("sr")
    expect(blog.rss).to_be_visible()
    rss = blog.rss.element_handle()
    assert blog.post_list.first.evaluate(JS_FOLLOWS, rss)  # the link follows the list
    if blog.pagination.count():
        assert blog.pagination.evaluate(JS_FOLLOWS, rss)  # and the pagination


# --- AC-60: the menu does not move --------------------------------------------------------------


def test_the_current_menu_item_changes_neither_weight_nor_place(page, forecast_fresh):
    page.set_viewport_size(DESKTOP)
    items = {}
    for key, path in (("home", "/sr/"), ("forecast", "/sr/prognoza/")):
        page.goto(path)
        nav = page.get_by_test_id("nav-desktop")
        expect(nav).to_be_visible()
        items[key] = nav.evaluate(JS_NAV_ITEMS)
    assert len(items["home"]) == len(items["forecast"]) >= 9
    for first, second in zip(items["home"], items["forecast"], strict=True):
        assert first["testid"] == second["testid"]
        assert abs(first["x"] - second["x"]) <= 0.5, (first, second)
        assert abs(first["width"] - second["width"]) <= 0.5, (first, second)
    for key, rows in items.items():
        current = [row for row in rows if row["current"]]
        assert len(current) == 1, (key, current)
        weights = {row["weight"] for row in rows}
        assert len(weights) == 1, (key, weights)
        assert re.search(r"0px -3px 0px(?: 0px)? inset", current[0]["shadow"]), current[0]


# --- AC-61: the outline of the skyline in the dark theme ----------------------------------------


def test_the_skyline_has_a_warm_grey_outline_in_the_dark_theme(page, home_sections):
    """Report A1: ``--horizon-line`` #907D78, 1.5 px (4.37:1 to the page background)."""
    page.emulate_media(color_scheme="dark")
    HomePage(page).open("sr")
    edge = page.locator("svg.skyline path.skyline-edge").first
    expect(edge).to_be_visible()
    measured = edge.evaluate(JS_STROKE)
    assert measured["stroke"] == measured["token"] == DARK_HORIZON_LINE, measured
    assert measured["width"] == DARK_HORIZON_WIDTH, measured


def test_the_skyline_outline_is_hidden_in_the_light_theme(page, home_sections):
    page.emulate_media(color_scheme="light")
    HomePage(page).open("sr")
    edge = page.locator("svg.skyline path.skyline-edge").first
    assert edge.evaluate("el => getComputedStyle(el).display") == "none"


# --- AC-65: no spaced em dash in the phrases ----------------------------------------------------


@pytest.mark.parametrize("path", ["/sr/", "/en/", "/sr/prognoza/"])
def test_the_phrases_have_no_spaced_em_dash(page, polish_world, path):
    """Outside the table cells and the hidden helper text; the data of the fixtures has none."""
    page.goto(path)
    expect(page.locator("main")).to_be_visible()
    text = page.evaluate(JS_PHRASES)
    assert len(text) > 300, text
    assert SPACED_EM_DASH not in text, text[max(0, text.index(SPACED_EM_DASH) - 60) :][:140]


# --- AC-57, AC-67: accessible, fits a phone, three languages x two themes ------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_404_page_is_accessible_and_fits_a_phone(
    page, society_content, assert_no_serious_a11y_violations, lang, scheme
):
    use_scheme(page, MOBILE, scheme)
    missing = NotFoundPage(page).open(lang)
    expect(missing.heading).to_be_visible()
    for link in (missing.home, missing.events, missing.forecast):
        box = link.bounding_box()
        assert box is not None and box["height"] >= 44 - 0.5, (link, box)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert_no_serious_a11y_violations()


PAGES = {
    "home": lambda page: HomePage(page),
    "events": lambda page: EventsListPage(page),
    "blog": lambda page: BlogListPage(page),
    "prices": lambda page: PricesPage(page),
    "mars": lambda page: MarsPage(page),
    "forecast": lambda page: ForecastPage(page),
    "sky": lambda page: SkyPage(page),
    "about": lambda page: SitePage(page, "about"),
}


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", list(PAGES))
def test_the_pages_of_stage_e3_are_accessible_and_fit_a_phone(
    page, polish_world, assert_no_serious_a11y_violations, key, lang, scheme
):
    use_scheme(page, MOBILE, scheme)
    PAGES[key](page).open(lang)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_opened_twilight_details_and_the_biography_are_accessible(
    page, polish_world, assert_no_serious_a11y_violations, scheme
):
    """The collapsed parts (``details``) are checked open as well: axe skips hidden content."""
    use_scheme(page, MOBILE, scheme)
    sky = SkyPage(page).open("sr")
    sky.open_twilight()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert_no_serious_a11y_violations()

    SitePage(page, "about").open("sr")
    summaries = page.get_by_test_id("person-bio-details").locator("summary")
    expect(summaries.first).to_be_visible()
    for summary in summaries.all():
        summary.click()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("path", ["/sr/", "/sr/cene/", "/sr/o-drustvu/", "/sr/nebo/", "/sr/blog/"])
def test_the_pages_of_stage_e3_never_call_a_foreign_host(page, base_url, polish_world, path):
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


def test_the_404_page_never_calls_a_foreign_host(page, base_url, society_content):
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []
    page.on(
        "request",
        lambda request: (
            foreign.append(request.url)
            if urlsplit(request.url).scheme in ("http", "https")
            and urlsplit(request.url).netloc != own_host
            else None
        ),
    )
    NotFoundPage(page).open("sr")
    page.wait_for_load_state("networkidle")
    assert foreign == []
