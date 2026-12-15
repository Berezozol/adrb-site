"""Second design critique, N7-N11 (spec ``docs/proposals/2026-12-11-critique-n7-n11.md``).

N7 the presidents as a roll (AC-77); N8 the poster of events, the editorial list of posts and the
planets as rows (AC-78..80); N9 no side stripes, one form of the invitation (AC-81..83); the order
of the forecast page (AC-86); wrapping of headings and of the Mars credit (AC-88, AC-91); touch
targets on every public page (AC-92). The views layer (classes, order, texts) is in ``tests/``;
here the browser decides what the visitor sees: computed styles, boxes, scrolling.

The clock is frozen at Thursday 10 December 2026, 16:00 Belgrade (fixture ``polish_world``).
"""

import itertools
import re
from pathlib import Path

import pytest
from conftest import make_observation_post, png_bytes
from design_checks import (
    JS_BOX_AND_CHILDREN,
    JS_BOX_STYLE,
    JS_TOUCH_TARGET_WALK,
    JS_VAR_COLORS,
    JS_VAR_LENGTH,
    JS_WORD_BREAKS,
)
from playwright.sync_api import expect

from pages.blog_pages import (
    BlogListPage,
    BlogObservationsPage,
    BlogPostPage,
    BlogTagPage,
)
from pages.events_pages import EventsArchivePage, EventsListPage, belgrade_window
from pages.forecast_pages import ForecastPage
from pages.mars_pages import HomeMarsPage, MarsPage
from pages.sky_pages import SkyPage
from pages.society_pages import AboutPage, NextVisitBlock, PricesPage, SchedulePage

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
TABLET = {"width": 720, "height": 900}
DESKTOP = {"width": 1280, "height": 800}
TAP_TARGET = 44
TRANSPARENT = "rgba(0, 0, 0, 0)"
MEASURE_REM = 46
COVER_MAX_REM = 12
STYLESHEET = Path(__file__).resolve().parents[1] / "static" / "css" / "main.css"

JS_ROOT_FONT = "parseFloat(getComputedStyle(document.documentElement).fontSize)"
JS_COLOR = "el => getComputedStyle(el).color"
JS_FOLLOWS = """(first, second) =>
  !!(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING)"""
JS_PSEUDO = """(el, pseudo) => {
  const s = getComputedStyle(el, pseudo);
  return {content: s.content, color: s.color};
}"""


def use_scheme(page, size: dict[str, int], scheme: str = "light") -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


def token_colors(page, *names: str) -> dict[str, str]:
    return page.evaluate(JS_VAR_COLORS, list(names))


def token_length(page, prop: str, name: str) -> str:
    return page.evaluate(JS_VAR_LENGTH, [prop, name])


def assert_plain_row(box: dict, what: str) -> None:
    """No card: no fill, no shadow, square corners, nothing on the left, right or bottom."""
    assert box["background"] == TRANSPARENT, (what, box)
    assert box["shadow"] == "none", (what, box)
    assert set(box["radii"]) == {"0px"}, (what, box)
    assert box["borders"]["Left"]["width"] == "0px", (what, box)
    assert box["borders"]["Right"]["width"] == "0px", (what, box)


def assert_rule_on_top(box: dict, width: str, color: str, what: str) -> None:
    top = box["borders"]["Top"]
    assert (top["width"], top["style"], top["color"]) == (width, "solid", color), (what, top)


def assert_one_column(items, what: str) -> None:
    lefts = {round(box["x"]) for box in (item.bounding_box() for item in items.all()) if box}
    assert len(lefts) == 1, (what, lefts)


@pytest.fixture
def presidents(site_settings) -> None:
    """The 12 demo presidents and the founders of ``content/founders.json``, as on the site."""
    from django.core.management import call_command

    call_command("load_content", "founders", verbosity=0)


# --- AC-77: the presidents are a roll, not twelve cards ----------------------------------------

PRESIDENTS_MAX_HEIGHT = 1150  # px at 360: at most 2/3 of the 1762 px the cards took (spec §11)


@pytest.mark.parametrize("lang", LANGS)
def test_the_presidents_roll_is_short_at_360_and_the_summaries_are_tappable(page, presidents, lang):
    page.set_viewport_size(MOBILE)
    about = AboutPage(page).open(lang)
    expect(about.presidents).to_be_visible()
    expect(about.president_rows).to_have_count(12)
    box = about.presidents.bounding_box()
    assert box is not None
    assert box["height"] <= PRESIDENTS_MAX_HEIGHT, box
    assert about.scroll_width() <= MOBILE["width"]
    summaries = about.president_summaries
    assert summaries.count() > 0, "no president has a biography in the demo data"
    for summary in summaries.all():
        summary_box = summary.bounding_box()
        assert summary_box is not None and summary_box["height"] >= TAP_TARGET - 0.5, summary_box


# --- AC-78: the events are a poster, not a grid of cards ---------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["360px", "1280px"])
@pytest.mark.parametrize("page_class", [EventsListPage, EventsArchivePage], ids=["list", "archive"])
def test_events_are_poster_rows_with_a_date_column_and_no_card_paint(
    page, polish_world, page_class, size, scheme
):
    use_scheme(page, size, scheme)
    events = page_class(page).open("sr")
    expect(events.poster).to_have_class(re.compile(r"\bevent-list--poster\b"))
    expect(events.cards.first).to_be_visible()
    colors = token_colors(page, "--border")
    for card in events.cards.all():
        box = card.evaluate(JS_BOX_STYLE)
        assert_plain_row(box, "event-card")
        assert_rule_on_top(box, "1px", colors["--border"], "event-card")
        date = card.get_by_test_id("event-date")
        expect(date).to_be_visible()
        date_box, body_box = date.bounding_box(), card.locator(".body").bounding_box()
        assert date_box is not None and body_box is not None
        assert date_box["x"] + date_box["width"] <= body_box["x"] + 1, (date_box, body_box)
    assert_one_column(events.cards, "event-card")
    assert events.scroll_width() <= size["width"]
    if size is DESKTOP:
        list_box = events.poster.bounding_box()
        measure = MEASURE_REM * page.evaluate(JS_ROOT_FONT)
        assert list_box is not None and list_box["width"] <= measure + 1, (list_box, measure)


@pytest.mark.parametrize("scheme", SCHEMES)
def test_upcoming_dates_are_dated_cancelled_ones_are_struck_through(page, polish_world, scheme):
    use_scheme(page, DESKTOP, scheme)
    events = EventsListPage(page).open("sr")
    colors = token_colors(page, "--date", "--muted")
    scheduled = events.cards.and_(page.locator('[data-status="published"]'))
    expect(scheduled.first).to_be_visible()
    for card in scheduled.all():
        assert card.get_by_test_id("event-date").evaluate(JS_COLOR) == colors["--date"]
    cancelled = events.cards.and_(page.locator('[data-status="cancelled"]'))
    expect(cancelled).not_to_have_count(0)
    for card in cancelled.all():
        date = card.get_by_test_id("event-date")
        assert date.evaluate(JS_COLOR) == colors["--muted"]
        decoration = date.locator(".event-date-day").evaluate(
            "el => getComputedStyle(el).textDecorationLine"
        )
        assert "line-through" in decoration, decoration
        expect(card.get_by_test_id("event-cancelled")).to_be_visible()  # the badge stays too


@pytest.mark.parametrize("scheme", SCHEMES)
def test_past_events_in_the_archive_have_a_muted_date(page, polish_world, scheme):
    use_scheme(page, DESKTOP, scheme)
    archive = EventsArchivePage(page).open("sr")
    expect(archive.poster).to_have_class(re.compile(r"\bevent-list--archive\b"))
    expect(archive.cards.first).to_be_visible()
    muted = token_colors(page, "--muted")["--muted"]
    for card in archive.cards.all():
        assert card.get_by_test_id("event-date").evaluate(JS_COLOR) == muted
        assert card.locator(".when").evaluate(JS_COLOR) == muted


# --- AC-79: the posts are an editorial list ----------------------------------------------------


@pytest.fixture
def observed_post(polish_world):
    """A post about an observing night, so that ``/blog/posmatranja/`` has a row.

    All posts are dated before the frozen clock: the tag page hides posts "from the future",
    and the fixtures stamp them with the real now.
    """
    from datetime import date, timedelta

    from scenario_data.forecast_moments import T1

    from apps.blog.models import Post

    post = make_observation_post("posmatranje-n7-e2e", date(2026, 11, 14))
    Post.objects.update(published_at=T1 - timedelta(days=1))
    return post


@pytest.fixture
def cover_post(polish_world, page):
    """A post with a cover image (the file is answered by ``page.route``, storage is in memory)."""
    from django.core.files.base import ContentFile

    from apps.blog.models import Post

    body = png_bytes((640, 360))
    page.route(
        "**/media/blog/**",
        lambda route: route.fulfill(status=200, content_type="image/png", body=body),
    )
    post = Post.objects.create(
        title_sr="Запис са сликом",
        title_en="A post with a cover",
        slug="zapis-sa-slikom-e2e",
        kind="news",
        status="published",
        excerpt_sr="Кратак опис.",
        excerpt_en="A short summary.",
        body_sr="<p>Текст.</p>",
        body_en="<p>Text.</p>",
    )
    post.cover.save("cover.png", ContentFile(body), save=True)
    return post


def _post_pages(page, content):
    return {
        "blog": BlogListPage(page),
        "observations": BlogObservationsPage(page),
        "tag": BlogTagPage(page, content.tag_slug),
    }


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["360px", "1280px"])
@pytest.mark.parametrize("key", ["blog", "observations", "tag"])
def test_posts_are_ruled_rows_not_boxes(
    page, events_blog_content, observed_post, key, size, scheme
):
    use_scheme(page, size, scheme)
    posts = _post_pages(page, events_blog_content)[key].open("sr")
    expect(posts.post_list).to_have_class(re.compile(r"\bpost-list--editorial\b"))
    expect(posts.cards.first).to_be_visible()
    text = token_colors(page, "--text")["--text"]
    for card in posts.cards.all():
        box = card.evaluate(JS_BOX_STYLE)
        assert_plain_row(box, "post-card")
        assert_rule_on_top(box, "2px", text, "post-card")
    assert_one_column(posts.cards, "post-card")
    assert posts.scroll_width() <= size["width"]
    if size is DESKTOP:
        list_box = posts.post_list.bounding_box()
        measure = MEASURE_REM * page.evaluate(JS_ROOT_FONT)
        assert list_box is not None and list_box["width"] <= measure + 1, (list_box, measure)


def test_a_cover_sits_above_the_text_on_a_phone(page, cover_post):
    page.set_viewport_size(MOBILE)
    posts = BlogListPage(page).open("sr")
    card = posts.cards.filter(has=page.locator("img.cover"))
    expect(card).to_have_count(1)
    cover, body = card.locator(".cover").bounding_box(), card.locator(".body").bounding_box()
    assert cover is not None and body is not None
    assert cover["y"] + cover["height"] <= body["y"] + 1, (cover, body)
    assert posts.scroll_width() <= MOBILE["width"]


@pytest.mark.parametrize("size", [TABLET, DESKTOP], ids=["720px", "1280px"])
def test_a_cover_stands_right_of_the_text_from_720_px_and_is_at_most_12_rem(page, cover_post, size):
    page.set_viewport_size(size)
    posts = BlogListPage(page).open("sr")
    card = posts.cards.filter(has=page.locator("img.cover"))
    expect(card).to_have_count(1)
    cover, body = card.locator(".cover").bounding_box(), card.locator(".body").bounding_box()
    assert cover is not None and body is not None
    assert cover["x"] >= body["x"] + body["width"] - 1, (cover, body)
    assert cover["width"] <= COVER_MAX_REM * page.evaluate(JS_ROOT_FONT) + 1, cover


# --- AC-80: the planets are rows, the invisible ones a plain pill ------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, TABLET], ids=["360px", "720px"])
def test_visible_planets_are_ruled_rows_not_cards(page, sky_nights, size, scheme):
    use_scheme(page, size, scheme)
    sky = SkyPage(page).open("sr")
    expect(sky.planet_list).to_be_visible()
    expect(sky.visible_planets).to_have_count(3)
    for planet in sky.visible_planets.all():
        assert "card" not in (planet.get_attribute("class") or "").split()
        assert_plain_row(planet.evaluate(JS_BOX_STYLE), "planet row")
    assert_one_column(sky.visible_planets, "planet row")
    assert sky.scroll_width() <= size["width"]


def test_a_planet_row_at_360_is_a_name_with_a_period_and_three_pairs_below(page, sky_nights):
    page.set_viewport_size(MOBILE)
    sky = SkyPage(page).open("sr")
    expect(sky.planet_labels).to_be_hidden()  # the label row is a wide-screen device
    for planet in sky.visible_planets.all():
        name = planet.locator("h3").bounding_box()
        period = planet.locator(".badge").bounding_box()
        assert name is not None and period is not None
        assert abs((name["y"] + name["height"] / 2) - (period["y"] + period["height"] / 2)) <= 20
        values = [
            planet.get_by_test_id(testid).bounding_box()
            for testid in ("planet-when", "planet-altitude", "planet-direction")
        ]
        assert all(value is not None for value in values)
        tops = [value["y"] for value in values if value]
        assert tops == sorted(tops) and len(set(tops)) == 3, tops
        assert tops[0] >= name["y"] + name["height"] - 1, (name, tops)
        for label in planet.locator("dt").all():
            expect(label).to_be_visible()


def test_a_planet_row_from_720_px_is_one_line_under_one_row_of_labels(page, sky_nights):
    page.set_viewport_size(TABLET)
    sky = SkyPage(page).open("sr")
    expect(sky.planet_labels).to_be_visible()
    expect(sky.planet_labels).to_have_attribute("aria-hidden", "true")
    for planet in sky.visible_planets.all():
        cells = [planet.locator("h3")] + [
            planet.get_by_test_id(testid)
            for testid in ("planet-when", "planet-altitude", "planet-direction")
        ]
        boxes = [cell.bounding_box() for cell in cells]
        assert all(box is not None for box in boxes)
        tops = [box["y"] for box in boxes if box]
        lefts = [box["x"] for box in boxes if box]
        assert max(tops) - min(tops) <= 16, tops
        assert lefts == sorted(lefts) and len(set(lefts)) == 4, lefts
        for label in planet.locator("dt").all():  # still there for a screen reader
            box = label.bounding_box()
            assert box is not None and box["width"] <= 1.5 and box["height"] <= 1.5, box


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, TABLET], ids=["360px", "720px"])
def test_invisible_planets_are_solid_muted_pills_not_dashed(page, sky_nights, size, scheme):
    """A dashed frame means "no data"; a planet below the horizon is data."""
    use_scheme(page, size, scheme)
    sky = SkyPage(page).open("sr")
    expect(sky.hidden_planets).to_have_count(2)
    colors = token_colors(page, "--border", "--muted")
    for pill in sky.hidden_planets.all():
        expect(pill).to_be_visible()
        box = pill.evaluate(JS_BOX_STYLE)
        for side, border in box["borders"].items():
            assert border["style"] == "solid", (side, border)
            assert border["width"] == "1px", (side, border)
            assert border["color"] == colors["--border"], (side, border)
        assert pill.evaluate(JS_COLOR) == colors["--muted"]


# --- AC-81: the stylesheet has no side stripe ---------------------------------------------------

SIDE_BORDER = re.compile(r"border-(?:left|inline-start)(?:-width)?\s*:\s*([^;}]*)")
SIDE_INSET = re.compile(r"inset\s+(-?\d*\.?\d+)px\s+0(?:px)?\s+0(?:px)?\b")


def test_the_stylesheet_has_no_side_stripes():
    """No ``border-left`` / ``border-inline-start`` over 1 px, no ``inset Npx 0 0`` with N >= 2."""
    css = re.sub(r"/\*.*?\*/", "", STYLESHEET.read_text(encoding="utf-8"), flags=re.DOTALL)
    stripes = [
        match.group(0).strip()
        for match in SIDE_BORDER.finditer(css)
        if any(float(px) > 1 for px in re.findall(r"(\d*\.?\d+)px", match.group(1)))
    ]
    stripes += [
        match.group(0) for match in SIDE_INSET.finditer(css) if abs(float(match.group(1))) >= 2
    ]
    assert stripes == []


# --- AC-82: one form of the invitation ---------------------------------------------------------


def assert_top_rule_only(page, root, what: str) -> None:
    """A 3 px ``--text`` rule on top; nothing on the sides, no fill, in the box or its children."""
    text = token_colors(page, "--text")["--text"]
    boxes = root.evaluate(JS_BOX_AND_CHILDREN)
    carriers = [box for box in boxes if box["top"]["width"] == "3px"]
    assert len(carriers) == 1, (what, [(box["name"], box["top"]) for box in boxes])
    assert carriers[0]["top"]["style"] == "solid", (what, carriers[0])
    assert carriers[0]["top"]["color"] == text, (what, carriers[0], text)
    for box in boxes:
        assert box["left"]["width"] == "0px" and box["right"]["width"] == "0px", (what, box)
        assert box["background"] == TRANSPARENT, (what, box)


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["360px", "1280px"])
@pytest.mark.parametrize("page_class", [EventsListPage, BlogListPage], ids=["events", "blog"])
def test_the_invite_strip_is_a_top_rule_with_a_moon(page, polish_world, page_class, size, scheme):
    use_scheme(page, size, scheme)
    page_class(page).open("sr")
    strip = page.get_by_test_id("invite-strip")
    expect(strip).to_be_visible()
    assert_top_rule_only(page, strip, "invite-strip")
    expect(
        page.get_by_test_id("invite-strip-when").locator("svg use[href='#i-moon']")
    ).to_have_count(1)
    assert strip.evaluate("el => el.getBoundingClientRect().right") <= size["width"]


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("path", ["prognoza", "nebo", "mars"])
def test_next_visit_has_the_same_top_rule_and_is_not_a_card(page, polish_world, path, scheme):
    use_scheme(page, DESKTOP, scheme)
    page.goto(f"/sr/{path}/")
    visit = NextVisitBlock(page)
    expect(visit.root).to_be_visible()
    assert_top_rule_only(page, visit.root, "next-visit")
    expect(visit.root.locator(".card")).to_have_count(0)
    expect(page.get_by_test_id("next-visit-when").locator("svg use[href='#i-moon']")).to_have_count(
        1
    )
    expect(visit.directions).to_be_visible()
    expect(visit.heading).to_be_visible()


# --- AC-83: no stripe on the notes, the current row of the hours and the quote -----------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_price_notice_is_a_plate_with_a_maybe_icon_and_no_stripe(page, polish_world, scheme):
    use_scheme(page, DESKTOP, scheme)
    note = PricesPage(page).open("sr").common_note
    expect(note).to_be_visible()
    colors = token_colors(page, "--surface-2", "--text")
    box = note.evaluate(JS_BOX_STYLE)
    assert box["background"] == colors["--surface-2"], box
    assert box["borders"]["Left"]["width"] == "0px", box
    radius = token_length(page, "borderTopLeftRadius", "--r-md")
    assert box["radii"] == [radius] * 4, (box["radii"], radius)
    expect(note.locator("svg use[href='#i-maybe']")).to_have_count(1)
    assert note.locator("p").first.evaluate(JS_COLOR) == colors["--text"]


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_current_row_of_the_hours_is_a_plate_without_an_inset_stripe(
    page, polish_world, scheme
):
    use_scheme(page, DESKTOP, scheme)
    schedule = SchedulePage(page).open("sr")
    expect(schedule.current_rows.first).to_be_visible()
    surface = token_colors(page, "--surface-2")["--surface-2"]
    for row in schedule.current_rows.all():
        box = row.evaluate(JS_BOX_STYLE)
        assert box["shadow"] == "none", box
        assert box["background"] == surface, box
    expect(schedule.badge_now.first).to_be_visible()  # "in force now" stays a badge
    expect(schedule.row_today).to_have_count(0)  # the word "today" was not introduced


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize(
    ("lang", "font_style", "weight"),
    [("sr", "normal", "500"), ("sr-latn", "italic", "400"), ("en", "italic", "400")],
)
def test_the_quote_is_indented_alegreya_sans_with_a_big_opening_mark(
    page,
    polish_world,
    events_blog_content,
    assert_no_serious_a11y_violations,
    scheme,
    lang,
    font_style,
    weight,
):
    """Cyrillic: upright Alegreya Sans 500; Latin pages: italic (klub-ziv §11 item 1)."""
    use_scheme(page, MOBILE, scheme)
    body = BlogPostPage(page, events_blog_content.post_slug).open(lang).body
    quote = body.locator("blockquote")
    expect(quote).to_be_visible()
    style = quote.evaluate(
        """el => {
          const s = getComputedStyle(el);
          return {
            left: s.borderLeftWidth, start: s.borderInlineStartWidth, style: s.fontStyle,
            family: s.fontFamily, indent: s.paddingLeft, weight: s.fontWeight,
          };
        }"""
    )
    assert style["left"] == "0px" and style["start"] == "0px", style
    assert style["style"] == font_style, style
    if lang == "sr":
        assert style["weight"] == weight, style
    assert style["family"].replace('"', "").startswith("Alegreya Sans"), style
    assert style["indent"] == token_length(page, "paddingLeft", "--s5"), style
    mark = quote.evaluate(JS_PSEUDO, "::before")
    assert "“" in mark["content"], mark
    assert mark["color"] == token_colors(page, "--act-edge")["--act-edge"], mark
    assert quote.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    assert_no_serious_a11y_violations()


# --- AC-86: the order of the forecast page -----------------------------------------------------


@pytest.mark.parametrize("forecast_state", ["fresh", "stale", "session"], indirect=True)
def test_the_forecast_page_reads_days_then_the_invitation_then_the_sources(page, forecast_state):
    forecast = ForecastPage(page).open("sr")
    visit = NextVisitBlock(page)
    expect(forecast.day_list).to_be_visible()
    expect(visit.root).to_be_visible()
    expect(forecast.sources).to_be_visible()
    order = [forecast.day_list, visit.root, forecast.sources]
    if forecast_state == "stale":
        expect(forecast.stale_note).to_be_visible()
        order.insert(0, forecast.stale_note)
    for before, after in itertools.pairwise(order):
        assert before.evaluate(JS_FOLLOWS, after.element_handle())
    assert visit.last_section_testid() != "next-visit"
    # The card of the night already says it: the invitation does not repeat the verdict.
    expect(visit.verdict).to_have_count(0)
    expect(visit.when).to_be_visible()
    expect(visit.directions).to_be_visible()


# --- AC-88: headings break between words -------------------------------------------------------


@pytest.fixture
def long_title_event(polish_world) -> str:
    """An event whose title is long (but made of words that fit a 360 px line)."""
    from apps.events.models import Event

    start, end = belgrade_window(8)
    Event.objects.create(
        title_sr="Међународна конференција о астрофотографији и спектроскопији",
        title_en="International conference on astrophotography and spectroscopy",
        slug="dugacak-naslov-e2e",
        kind="lecture",
        status="published",
        starts_at=start,
        ends_at=end,
    )
    return "dugacak-naslov-e2e"


def _h1_pages(slug: str) -> dict[str, str]:
    return {
        "home": "",
        "forecast": "prognoza/",
        "sky": "nebo/",
        "mars": "mars/",
        "about": "o-drustvu/",
        "event": f"dogadjaji/{slug}/",
    }


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", list(_h1_pages("")))
def test_no_word_of_the_h1_is_broken_and_nothing_scrolls_at_360(page, long_title_event, key, lang):
    page.set_viewport_size(MOBILE)
    page.goto(f"/{lang}/{_h1_pages(long_title_event)[key]}")
    h1 = page.get_by_role("heading", level=1)
    expect(h1).to_have_count(1)
    expect(h1).to_be_visible()
    measured = h1.evaluate(JS_WORD_BREAKS)
    assert measured["lines"] == measured["normal"], measured
    assert measured["overflow"] <= 1, measured
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]


@pytest.mark.parametrize("path", ["/sr/", "/en/o-drustvu/", "/sr/prognoza/"])
def test_headings_break_only_when_a_word_is_longer_than_the_line(page, polish_world, path):
    page.goto(path)
    headings = page.locator("main h1, main h2, main h3")
    assert headings.count() >= 3
    for heading in headings.all():
        style = heading.evaluate(
            """el => {
              const s = getComputedStyle(el);
              return {wrap: s.overflowWrap, hyphens: s.hyphens, balance: s.textWrap};
            }"""
        )
        assert style["wrap"] == "break-word", style
        assert style["hyphens"] == "manual", style
        assert "balance" in style["balance"], style


# --- AC-91: the credit of a Mars photo breaks after a slash ------------------------------------

LONG_CREDIT = "NASA/JPL-Caltech/LANL/CNES/CNRS/IRAP/IAS/LPG-Nantes/Arizona-State-University"


@pytest.fixture
def long_credit(mars_fresh) -> int:
    from apps.mars.models import MarsPhoto

    # 104 (MCZ_LEFT) is on the home strip as well as on the Mars page.
    MarsPhoto.objects.filter(api_id=104).update(credit=LONG_CREDIT)
    return 104


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("page_class", [HomeMarsPage, MarsPage], ids=["home", "mars"])
def test_a_long_credit_breaks_after_slashes_and_does_not_scroll_at_360(
    page, long_credit, page_class, lang
):
    page.set_viewport_size(MOBILE)
    site_page = page_class(page).open(lang)
    credit = site_page.card(long_credit).credit
    expect(credit).to_be_visible()
    expect(credit).to_contain_text("NASA/")
    assert credit.locator("wbr").count() == LONG_CREDIT.count("/")
    assert "/<wbr>" in (credit.inner_html() or "")
    assert credit.evaluate("el => getComputedStyle(el).overflowWrap") == "break-word"
    measured = credit.evaluate(JS_WORD_BREAKS)
    assert measured["lines"] == measured["normal"], measured  # no word torn in the middle
    assert measured["lines"] > 1, measured  # the credit really is longer than a line
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]


# --- AC-92: every control is at least 44 px high at 360 ----------------------------------------


def _walk_paths(content, lang: str) -> dict[str, str]:
    base = f"/{lang}/"
    return {
        "home": base,
        "forecast": f"{base}prognoza/",
        "sky": f"{base}nebo/",
        "mars": f"{base}mars/",
        "events": f"{base}dogadjaji/",
        "archive": f"{base}dogadjaji/arhiva/",
        "event": f"{base}dogadjaji/{content.event_slug}/",
        "blog": f"{base}blog/",
        "post": f"{base}blog/{content.post_slug}/",
        "schedule": f"{base}raspored/",
        "prices": f"{base}cene/",
        "telescopes": f"{base}teleskopi/",
        "about": f"{base}o-drustvu/",
        "contact": f"{base}kontakt/",
    }


WALK_KEYS = [
    "home",
    "forecast",
    "sky",
    "mars",
    "events",
    "archive",
    "event",
    "blog",
    "post",
    "schedule",
    "prices",
    "telescopes",
    "about",
    "contact",
]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", WALK_KEYS)
def test_every_link_button_summary_and_field_is_44_px_high_at_360(
    page, polish_world, events_blog_content, key, lang
):
    page.set_viewport_size(MOBILE)
    response = page.goto(_walk_paths(events_blog_content, lang)[key])
    assert response is not None and response.status == 200
    expect(page.locator("main")).to_be_visible()
    page.get_by_test_id("nav-mobile").locator("summary").click()
    expect(page.get_by_test_id("nav-mobile")).to_have_attribute("open", "")
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]
    assert page.evaluate(JS_TOUCH_TARGET_WALK, TAP_TARGET) == []


# --- review round: the "all nights unavailable" block (R-1, R-2) and the current menu item -----


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("forecast_state", ["no_days"], indirect=True)
def test_all_nights_unavailable_is_one_dashed_block_with_the_phone_inside(
    page, forecast_state, scheme
):
    use_scheme(page, MOBILE, scheme)
    forecast = ForecastPage(page).open("sr")
    block = forecast.no_data
    expect(block).to_have_count(1)
    expect(block).to_have_attribute("data-reason", "unavailable")
    expect(forecast.day_cards).to_have_count(0)
    muted = token_colors(page, "--muted")["--muted"]
    frame = block.evaluate(JS_BOX_STYLE)["borders"]
    for side, border in frame.items():
        assert (border["style"], border["width"], border["color"]) == ("dashed", "2px", muted), side
    phone = block.get_by_test_id("phone-check")
    expect(phone).to_have_count(1)
    expect(forecast.phone_check).to_have_count(1)
    link = phone.get_by_role("link")
    expect(link).to_have_attribute("href", "tel:+381113032133")
    box = link.bounding_box()
    assert box is not None and box["height"] >= TAP_TARGET - 0.5, box
    # The Saturday evening of the frozen clock is named once, inside the block.
    expect(block.get_by_test_id("forecast-empty-session")).to_have_count(1)
    assert forecast.scroll_width() <= MOBILE["width"]


def test_all_nights_unavailable_shows_no_stale_note_even_when_a_source_failed(
    page, frozen_forecast
):
    from scenario_data.forecast_moments import T1

    frozen_forecast(T1, nights=frozenset(), seventimer_age_hours=10, seventimer_failed=True)
    forecast = ForecastPage(page).open("sr")
    expect(forecast.no_data).to_have_count(1)
    expect(forecast.stale_note).to_have_count(0)
    expect(forecast.sources).to_be_visible()  # the "(stale)" word stays with the sources


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_current_mobile_menu_item_is_bold_on_a_plate_without_a_stripe(
    page, polish_world, scheme
):
    use_scheme(page, MOBILE, scheme)
    sky = SkyPage(page).open("sr")
    sky.open_menu()
    current = sky.nav_mobile.locator('a[aria-current="page"]')
    expect(current).to_have_count(1)
    expect(current).to_be_visible()
    surface = token_colors(page, "--surface-2")["--surface-2"]
    style = current.evaluate(
        "el => { const s = getComputedStyle(el);"
        " return {weight: s.fontWeight, background: s.backgroundColor, shadow: s.boxShadow}; }"
    )
    assert int(style["weight"]) >= 700, style
    assert style["background"] == surface, style
    assert style["shadow"] == "none", style
