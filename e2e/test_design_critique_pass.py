"""Design pass after the critique (report ``docs/reports/design-critique-pass.md``, variants A).

The rhythm of the home page (full-bleed bands, the agenda of events), the quiet invitation strip
``invite-strip`` and the ``next-visit`` block, the warm outline of the skyline (A1, the dark
theme is in ``test_look_and_polish.py``), the photo frame of "First time with us?", the price
note, and axe + scrolling for every page the pass touched. The Mars mosaic (AC-53) is in
``test_look_and_polish.py``.

The clock is frozen at Thursday 10 December 2026, 16:00 Belgrade (fixture ``polish_world``).
"""

import io
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from PIL import Image
from playwright.sync_api import expect

from pages.blog_pages import BlogListPage
from pages.design_blocks import FirstVisitBlock, HomeBands, HomeEventAgenda, InviteStrip
from pages.events_pages import EventsListPage
from pages.home_page import HomePage
from pages.sky_pages import SkyPage
from pages.society_pages import NextVisitBlock, PricesPage

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
WIDTHS = [360, 720, 960, 1280]
TAP_TARGET = 44  # px (design/README.md)
BELGRADE = ZoneInfo("Europe/Belgrade")
SHORT_MONTHS = {
    "sr": ["јан", "феб", "мар", "апр", "мај", "јун", "јул", "авг", "сеп", "окт", "нов", "дец"],
    "sr-latn": ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "avg", "sep", "okt", "nov", "dec"],
    "en": ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"],
}
PHOTO_CAPTION_SR = "Фотографија по одобрењу Друштва"

JS_SCROLL_WIDTH = "document.scrollingElement.scrollWidth"
JS_BOX = """el => {
  const s = getComputedStyle(el);
  return {
    background: s.backgroundColor, boxShadow: s.boxShadow, borderRadius: s.borderTopLeftRadius,
    widths: ['Left', 'Right', 'Top', 'Bottom'].map(side => s['border' + side + 'Width']),
    display: s.display,
  };
}"""
JS_LEFT_BAR = """el => {
  const probe = document.createElement('i');
  probe.style.color = 'var(--act-edge)';
  document.body.appendChild(probe);
  const token = getComputedStyle(probe).color;
  probe.remove();
  const s = getComputedStyle(el);
  return {width: s.borderLeftWidth, style: s.borderLeftStyle, color: s.borderLeftColor, token};
}"""
JS_BORDERS = """el => {
  const s = getComputedStyle(el);
  return ['Top', 'Right', 'Bottom', 'Left'].map(side => ({
    side, width: s['border' + side + 'Width'], style: s['border' + side + 'Style'],
  }));
}"""
JS_OUTLINE = """el => {
  const s = getComputedStyle(el);
  return {style: s.outlineStyle, width: s.outlineWidth};
}"""


def size_of(width: int) -> dict[str, int]:
    return {"width": width, "height": 800}


def use_scheme(page, width: int, scheme: str) -> None:
    page.set_viewport_size(size_of(width))
    page.emulate_media(color_scheme=scheme)


def rgb(text: str) -> tuple[int, int, int]:
    channels = re.findall(r"\d+", text)[:3]
    assert len(channels) == 3, text
    return int(channels[0]), int(channels[1]), int(channels[2])


def edge_pixels(page, band) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    """The colours of the first and the last pixel of the window at the middle of the band."""
    spot = band.evaluate(
        """el => {
          const box = el.getBoundingClientRect();
          return {
            width: document.documentElement.clientWidth,
            middle: Math.floor(box.top + window.scrollY + box.height / 2),
          };
        }"""
    )
    png = page.screenshot(
        full_page=True, clip={"x": 0, "y": spot["middle"], "width": spot["width"], "height": 2}
    )
    image = Image.open(io.BytesIO(png)).convert("RGB")
    return image.getpixel((1, 0)), image.getpixel((spot["width"] - 2, 0))  # type: ignore[return-value]


# --- 1. the home page at four widths: axe, no scrolling, the full-bleed bands --------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", WIDTHS, ids=lambda w: f"{w}px")
def test_the_home_page_is_accessible_and_has_no_horizontal_scroll(
    page, polish_world, assert_no_serious_a11y_violations, width, lang, scheme
):
    use_scheme(page, width, scheme)
    HomePage(page).open(lang)
    assert page.evaluate(JS_SCROLL_WIDTH) <= width
    assert_no_serious_a11y_violations()


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("width", WIDTHS, ids=lambda w: f"{w}px")
def test_the_bands_are_painted_over_the_whole_window_and_the_content_stays_in_the_column(
    page, polish_world, width, scheme
):
    """``home-membership`` (green) and ``mars-strip`` (surface-2): the paint reaches both edges."""
    use_scheme(page, width, scheme)
    HomePage(page).open("sr")
    bands = HomeBands(page)
    for band, name in ((bands.membership, "membership"), (bands.mars, "mars")):
        expect(band).to_be_visible()
        expect(band).to_have_class(re.compile(r"\bband\b"))
        background = band.evaluate(JS_BOX)["background"]
        assert background != "rgba(0, 0, 0, 0)", name
        painted = rgb(background)
        first, last = edge_pixels(page, band)
        assert first == painted, (name, "left edge", first, painted)
        assert last == painted, (name, "right edge", last, painted)
        # The content is not stretched: the section box and its heading sit inside the column.
        client = page.evaluate("document.documentElement.clientWidth")
        box = band.bounding_box()
        heading = band.get_by_role("heading").first.bounding_box()
        assert box is not None and heading is not None
        assert box["x"] > 0 and box["x"] + box["width"] < client, (name, box, client)
        assert heading["x"] >= box["x"] - 1, (name, heading, box)
    assert page.evaluate(JS_SCROLL_WIDTH) <= width


# --- 2. the agenda of the home page ---------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("width", [720, 1280], ids=lambda w: f"{w}px")
def test_each_home_event_shows_its_day_and_short_month_left_of_the_body(
    page, polish_world, width, lang
):
    page.set_viewport_size(size_of(width))
    page.goto(f"/{lang}/")
    agenda = HomeEventAgenda(page)
    expect(agenda.cards.first).to_be_visible()
    cards = agenda.cards.all()
    assert cards
    for card in cards:
        stamp = card.locator("time").get_attribute("datetime")
        assert stamp is not None
        starts = datetime.fromisoformat(stamp).astimezone(BELGRADE)
        date = agenda.date_of(card)
        expect(date).to_be_visible()
        assert date.locator(".event-date-day").text_content() == str(starts.day)
        month = (date.locator(".event-date-month").text_content() or "").strip().rstrip(".")
        assert month.lower() == SHORT_MONTHS[lang][starts.month - 1], (lang, month, stamp)
        date_box, body_box = date.bounding_box(), agenda.body_of(card).bounding_box()
        assert date_box is not None and body_box is not None
        assert date_box["x"] + date_box["width"] <= body_box["x"] + 1, (date_box, body_box)


@pytest.mark.parametrize("width", [360, 1280], ids=lambda w: f"{w}px")
def test_the_event_list_page_hides_the_date_column(page, polish_world, width):
    page.set_viewport_size(size_of(width))
    events = EventsListPage(page).open("sr")
    expect(events.cards.first).to_be_visible()
    for card in events.cards.all():
        date = HomeEventAgenda.date_of(card)
        assert date.count() == 1
        assert date.evaluate("el => getComputedStyle(el).display") == "none"
        expect(date).to_be_hidden()


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_home_event_is_a_row_of_the_agenda_not_a_boxed_card(page, polish_world, scheme):
    use_scheme(page, 1280, scheme)
    HomePage(page).open("sr")
    card = HomeEventAgenda(page).cards.first
    expect(card).to_be_visible()
    box = card.evaluate(JS_BOX)
    assert box["background"] == "rgba(0, 0, 0, 0)", box
    assert box["widths"][:2] == ["0px", "0px"], box  # no frame left and right (only the rule)
    assert box["borderRadius"] == "0px", box
    assert box["boxShadow"] == "none", box


def test_the_keyboard_focus_on_an_event_link_is_visible(page, polish_world):
    page.set_viewport_size(size_of(1280))
    HomePage(page).open("sr")
    card = HomeEventAgenda(page).cards.first
    link = card.get_by_role("link").first
    expect(link).to_be_visible()
    handle = link.element_handle()
    for _ in range(150):  # bounded by the number of focusable elements, not by time
        page.keyboard.press("Tab")
        if page.evaluate("el => el === document.activeElement", handle):
            break
    assert page.evaluate("el => el === document.activeElement", handle), "the link is not reached"
    assert page.evaluate("el => el.matches(':focus-visible')", handle)
    outline = card.evaluate(JS_OUTLINE)
    assert outline["style"] != "none" and float(outline["width"].removesuffix("px")) >= 2, outline


# --- 3. the invitation: the strip and next-visit --------------------------------------------------


@pytest.mark.parametrize("width", [360, 1280], ids=lambda w: f"{w}px")
def test_the_home_page_has_no_invite_strip_the_hero_already_says_it(page, polish_world, width):
    page.set_viewport_size(size_of(width))
    HomePage(page).open("sr")
    expect(page.get_by_test_id("forecast-verdict")).to_be_visible()
    expect(page.get_by_test_id("invite-strip")).to_have_count(0)


@pytest.mark.parametrize("width", [360, 1280], ids=lambda w: f"{w}px")
@pytest.mark.parametrize("page_class", [EventsListPage, BlogListPage], ids=["events", "blog"])
def test_the_invite_strip_is_quiet_has_a_bar_and_a_tall_link(page, polish_world, page_class, width):
    page.set_viewport_size(size_of(width))
    page_class(page).open("sr")
    strip = InviteStrip(page)
    expect(strip.root).to_be_visible()
    expect(strip.filled_buttons).to_have_count(0)
    expect(strip.link).to_be_visible()
    link = strip.link.bounding_box()
    assert link is not None and link["height"] >= TAP_TARGET - 0.5, link
    bar = strip.root.evaluate(JS_LEFT_BAR)
    assert bar["style"] == "solid" and float(bar["width"].removesuffix("px")) >= 3, bar
    assert bar["color"] == bar["token"], bar


@pytest.mark.parametrize("page_class", [EventsListPage, BlogListPage], ids=["events", "blog"])
def test_the_invite_strip_sits_under_the_heading_of_the_list_pages(page, polish_world, page_class):
    page.set_viewport_size(size_of(1280))
    lists = page_class(page).open("sr")
    strip = InviteStrip(page)
    expect(strip.root).to_be_visible()
    heading = lists.root.get_by_role("heading", level=1).bounding_box()
    strip_box = strip.root.bounding_box()
    assert heading is not None and strip_box is not None
    assert strip_box["y"] >= heading["y"] + heading["height"] - 1, (heading, strip_box)
    first_card = lists.cards.first.bounding_box()
    assert first_card is not None and strip_box["y"] < first_card["y"], (strip_box, first_card)


@pytest.mark.parametrize("path", ["prognoza", "nebo", "mars"])
def test_the_forecast_sky_and_mars_pages_have_no_strip_and_end_with_next_visit(
    page, polish_world, path
):
    page.set_viewport_size(size_of(1280))
    page.goto(f"/sr/{path}/")
    visit = NextVisitBlock(page)
    expect(visit.root).to_be_visible()
    expect(page.get_by_test_id("invite-strip")).to_have_count(0)
    assert visit.last_section_testid() == "next-visit"
    for border in visit.root.locator(".card").evaluate(JS_BORDERS):
        if border["side"] == "Left":
            assert border["style"] == "solid" and float(border["width"].removesuffix("px")) >= 3
        else:
            assert border["style"] == "none" or border["width"] == "0px", border
    for border in visit.root.evaluate(JS_BORDERS):
        assert border["style"] == "none" or border["width"] == "0px", border


@pytest.mark.parametrize("path", ["nebo", "mars"])
def test_the_sky_and_mars_pages_have_exactly_one_filled_button_in_main(page, polish_world, path):
    page.set_viewport_size(size_of(1280))
    page.goto(f"/sr/{path}/")
    filled = page.locator("main .btn:not(.secondary)")
    expect(filled).to_have_count(1)
    expect(filled).to_have_attribute("data-testid", "next-visit-directions")


# --- 4. the skyline in the light theme (the dark theme: test_look_and_polish.py) -----------------


def test_the_skyline_outline_in_the_light_theme_follows_the_tokens(page, home_sections):
    """The report: light keeps no outline (hidden); the code decides, the test pins it down."""
    page.emulate_media(color_scheme="light")
    HomePage(page).open("sr")
    edge = page.locator("svg.skyline path.skyline-edge").first
    assert edge.evaluate("el => getComputedStyle(el).display") == "none"
    width = page.evaluate(
        "getComputedStyle(document.documentElement).getPropertyValue('--hz-w').trim()"
    )
    assert width == "1px", width  # light: --horizon-line is --border at 1px (unused while hidden)


# --- 5. the photo frame of "First time with us?" ------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("width", [960, 1280], ids=lambda w: f"{w}px")
def test_the_photo_frame_is_dashed_as_tall_as_the_steps_and_has_its_caption(
    page, polish_world, width, scheme
):
    use_scheme(page, width, scheme)
    HomePage(page).open("sr")
    block = FirstVisitBlock(page)
    expect(block.slot).to_be_visible()
    borders = block.slot.evaluate(JS_BORDERS)
    assert all(b["style"] == "dashed" and b["width"] == "2px" for b in borders), borders
    slot, steps = block.slot.bounding_box(), block.steps.bounding_box()
    assert slot is not None and steps is not None
    assert abs(slot["height"] - steps["height"]) <= 8, (slot, steps)
    expect(block.caption).to_be_visible()
    expect(block.caption).to_have_text(PHOTO_CAPTION_SR)


def test_the_photo_frame_is_hidden_on_a_phone(page, polish_world):
    page.set_viewport_size(size_of(360))
    HomePage(page).open("sr")
    expect(FirstVisitBlock(page).root).to_be_visible()
    expect(FirstVisitBlock(page).slot).to_be_hidden()


# --- 7. the price note ---------------------------------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_common_price_note_is_a_note_with_a_bar_not_a_dashed_empty_state(
    page, polish_world, scheme
):
    use_scheme(page, 1280, scheme)
    prices = PricesPage(page).open("sr")
    note = prices.common_note
    expect(note).to_be_visible()
    borders = note.evaluate(JS_BORDERS)
    assert all(b["style"] != "dashed" for b in borders), borders
    left = next(b for b in borders if b["side"] == "Left")
    assert left["style"] == "solid" and float(left["width"].removesuffix("px")) >= 3, left
    for border in borders:
        if border["side"] != "Left":
            assert border["style"] == "none" or border["width"] == "0px", border
    icon = note.locator("svg").first
    expect(icon).to_have_attribute("aria-hidden", "true")


# --- review round: posts in equal columns, the membership band, markers, tap targets --------------

JS_LIST_SPACE = """el => {
  const list = el.getBoundingClientRect();
  const cells = [...el.querySelectorAll(':scope > li')].map(li => li.getBoundingClientRect());
  const section = el.closest('section');
  const next = el.nextElementSibling;
  const below = next ? next.getBoundingClientRect().top : section.getBoundingClientRect().bottom;
  return {
    cells: cells.map(c => ({left: c.left, top: c.top, width: c.width, bottom: c.bottom})),
    inside: list.bottom - Math.max(...cells.map(c => c.bottom)),
    below: below - list.bottom,
  };
}"""
JS_PADDING = """el => {
  const s = getComputedStyle(el);
  return {top: parseFloat(s.paddingTop), bottom: parseFloat(s.paddingBottom)};
}"""
JS_MARKER = """el => {
  const s = getComputedStyle(el, '::after');
  return {
    content: s.content, width: parseFloat(s.width), height: parseFloat(s.height),
    border: s.borderRightWidth, transform: s.transform,
  };
}"""


@pytest.fixture
def three_posts(polish_world) -> None:
    """The home page gets three published posts (the fixture world has one)."""
    from apps.blog.models import Post

    for number in (2, 3):
        Post.objects.create(
            title_sr=f"Вест {number}",
            title_en=f"News {number}",
            slug=f"vest-{number}-e2e",
            kind="news",
            status="published",
            excerpt_sr="Кратак опис.",
            excerpt_en="A short summary.",
            body_sr="<p>Текст.</p>",
            body_en="<p>Text.</p>",
        )


@pytest.mark.parametrize("width", [960, 1280], ids=lambda w: f"{w}px")
def test_the_home_posts_are_three_equal_columns_without_a_lead(page, three_posts, width):
    page.set_viewport_size(size_of(width))
    HomePage(page).open("sr")
    posts = page.get_by_test_id("home-posts").locator("ul.post-list")
    expect(posts).to_be_visible()
    space = posts.evaluate(JS_LIST_SPACE)
    cells = space["cells"]
    assert len(cells) == 3, cells
    assert max(c["width"] for c in cells) - min(c["width"] for c in cells) <= 2, cells
    assert max(c["top"] for c in cells) - min(c["top"] for c in cells) <= 2, cells
    assert len({round(c["left"]) for c in cells}) == 3, cells
    assert space["inside"] <= 48 and space["below"] <= 48 + 1, space


def test_the_home_posts_are_one_column_on_a_phone(page, three_posts):
    page.set_viewport_size(size_of(720))
    HomePage(page).open("sr")
    posts = page.get_by_test_id("home-posts").locator("ul.post-list")
    expect(posts).to_be_visible()
    space = posts.evaluate(JS_LIST_SPACE)
    cells = space["cells"]
    assert len(cells) == 3, cells
    assert len({round(c["left"]) for c in cells}) == 1, cells
    assert len({round(c["width"]) for c in cells}) == 1, cells
    assert space["inside"] <= 48 and space["below"] <= 48 + 1, space


@pytest.mark.parametrize("width", [360, 1280], ids=lambda w: f"{w}px")
def test_the_membership_band_has_even_padding_and_a_heading_above_the_price(
    page, polish_world, width
):
    page.set_viewport_size(size_of(width))
    HomePage(page).open("sr")
    band = HomeBands(page).membership
    expect(band).to_be_visible()
    padding = band.evaluate(JS_PADDING)
    assert abs(padding["top"] - padding["bottom"]) <= 2, padding
    sizes = band.evaluate(
        """el => ({
          h2: parseFloat(getComputedStyle(el.querySelector('h2')).fontSize),
          h3: parseFloat(getComputedStyle(el.querySelector('h3')).fontSize),
        })"""
    )
    assert sizes["h2"] > sizes["h3"], sizes


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_collapsible_blocks_have_a_visible_marker_that_turns_when_opened(
    page, polish_world, scheme
):
    use_scheme(page, 360, scheme)
    sky = SkyPage(page).open("sr")
    twilight = sky.twilight_details
    expect(twilight).to_be_visible()
    check_marker(page, twilight)
    page.goto("/sr/o-drustvu/")
    bios = page.get_by_test_id("person-bio-details")
    expect(bios.first).to_be_visible()
    check_marker(page, bios.first)


def check_marker(page, details) -> None:
    summary = details.locator("summary").first
    box = summary.bounding_box()
    assert box is not None and box["height"] >= TAP_TARGET - 0.5, box
    closed = summary.evaluate(JS_MARKER)
    assert closed["content"] not in ("none", "normal"), closed
    assert closed["width"] > 0 and closed["height"] > 0, closed
    assert closed["border"] != "0px", closed
    summary.click()
    expect(details).to_have_attribute("open", "")
    # The marker may be mid-transition right after the click: wait for the state to settle.
    page.wait_for_function(
        "([el, before]) => getComputedStyle(el, '::after').transform !== before",
        arg=[summary.element_handle(), closed["transform"]],
    )


TAP_TARGETS = [
    ("first-visit-step-link", "/sr/", '[data-testid="first-visit-step"] a'),
    ("full-schedule", "/sr/kontakt/", "a.tap-link"),
    ("event-title", "/sr/dogadjaji/", ".event-card h3 a"),
    ("post-title", "/sr/blog/", ".post-card h3 a"),
]


@pytest.mark.parametrize("width", [360, 1280], ids=lambda w: f"{w}px")
@pytest.mark.parametrize(("name", "path", "selector"), TAP_TARGETS, ids=[t[0] for t in TAP_TARGETS])
def test_the_small_links_are_44_px_tall(page, polish_world, width, name, path, selector):
    page.set_viewport_size(size_of(width))
    page.goto(path)
    link = page.locator(selector).first
    expect(link).to_be_visible()
    box = link.bounding_box()
    assert box is not None and box["height"] >= TAP_TARGET - 0.5, (name, box)


def test_the_mars_frame_has_one_line_on_the_home_strip_and_an_outline_on_the_page(
    page, polish_world
):
    page.set_viewport_size(size_of(1280))
    HomePage(page).open("sr")
    strip = page.get_by_test_id("mars-strip").locator(".mars-photo-img").first
    expect(strip).to_be_visible()
    outline = strip.evaluate(JS_OUTLINE)
    assert outline["style"] == "none" or outline["width"] == "0px", outline
    assert strip.evaluate("el => getComputedStyle(el).borderTopWidth") == "1px"
    page.goto("/sr/mars/")
    frame = page.locator(".mars-rover .mars-photo-img").first
    expect(frame).to_be_visible()
    outline = frame.evaluate(JS_OUTLINE)
    assert outline["style"] != "none" and outline["width"] != "0px", outline
