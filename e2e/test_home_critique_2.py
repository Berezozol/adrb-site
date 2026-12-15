"""Home page, second round of the critique (docs/proposals/2026-12-15-home-critique-2.md).

AC-1 the society name above the heading, AC-8 the warm dark sky, AC-9 the honest rover text,
AC-13 the place of the motion button, AC-14 its changing label, AC-15 the membership band,
AC-16 the phone menu. Decisions of the owner of 2026-12-15 refine the specification:
``hero-eyebrow`` is shown below 720 px only, the ISS is hidden below 720 px, the motion button
sits under the answer card without ``aria-pressed``, the parked rover says so as in
design/README.md (F6). The clock is frozen (``home_full``): Thursday 10 December 2026, 16:00
Belgrade.

The Serbian and English strings are new msgids of this round: until content-editor has translated
them, the tests on texts can fail on the English fallback.
"""

import itertools
import re

import pytest
from design_checks import JS_TOKENS
from playwright.sync_api import expect
from test_home_sections import JS_WORST_CASE_RATIOS

from pages.events_pages import NAV_ORDER
from pages.klub_ziv import MOTION_KEY, MOTION_START, MOTION_STOP, KlubHome, label_off, label_on

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
PHONE = {"width": 360, "height": 800}
DESKTOP = {"width": 1280, "height": 800}
MIN_CONTRAST = 4.5

EYEBROW = {
    "sr": "Астрономско друштво „Руђер Бошковић“ · од 1934.",
    "sr-latn": "Astronomsko društvo „Ruđer Bošković“ · od 1934.",
    "en": "Astronomical Society “Ruđer Bošković” · Since 1934",
}


def use(page, size, scheme="light") -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# --- AC-1: the name of the society on the first screen of a phone ----------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_society_name_stands_above_the_heading_on_the_first_screen_of_a_phone(
    page, home_full, lang, scheme
):
    """AC-1: eyebrow above h1, and the place and the call button are still above the fold."""
    use(page, PHONE, scheme)
    page.goto(f"/{lang}/")
    eyebrow = page.get_by_test_id("hero-eyebrow")
    expect(eyebrow).to_be_visible()
    expect(eyebrow).to_be_in_viewport(ratio=1)
    assert squash(eyebrow.inner_text()) == EYEBROW[lang]
    eyebrow_box = eyebrow.bounding_box()
    h1_box = page.locator("main h1").first.bounding_box()
    assert eyebrow_box is not None and h1_box is not None
    assert eyebrow_box["y"] + eyebrow_box["height"] <= h1_box["y"] + 1, (eyebrow_box, h1_box)
    # One line: the strip keeps its 44 px and the first screen does not grow.
    assert eyebrow_box["height"] <= 44.5, eyebrow_box
    place = page.locator("[data-venue=observatory]").get_by_test_id("visit-fact-place")
    expect(place).to_be_in_viewport(ratio=1)
    expect(page.get_by_test_id("visit-call")).to_be_in_viewport(ratio=1)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]


def test_the_society_name_is_not_repeated_above_the_heading_on_a_wide_screen(page, home_full):
    """Owner's decision of 2026-12-15: from 720 px the name is already in the header."""
    use(page, DESKTOP)
    page.goto("/sr/")
    expect(page.get_by_test_id("brand-name")).to_be_visible()
    expect(page.get_by_test_id("hero-eyebrow")).to_be_hidden()
    expect(page.get_by_test_id("hero-eyebrow")).to_have_count(1)


# --- AC-8: the dark sky is warm, the stars stay, the text stays readable ----------------------

SKY_TOKENS = ["--sky-page-0", "--sky-page-1", "--sky-page-2"]
JS_WARM_MAIN_SECTIONS = ("home-first-visit", "home-events", "home-sky-mars", "home-posts")


def test_the_dark_page_sky_is_plum_brown_not_black_and_still_has_stars(page, home_full):
    use(page, DESKTOP, "dark")
    page.goto("/sr/")
    canvas = page.get_by_test_id("sky-canvas-page")
    expect(canvas).to_be_visible()
    expect(canvas).not_to_have_attribute("data-sky-state", "off")  # the stars are drawn
    tokens = page.evaluate(JS_TOKENS, SKY_TOKENS)
    for name, value in tokens.items():
        red, green, blue = (int(value[i : i + 2], 16) for i in (1, 3, 5))
        assert red > green and red > blue, f"{name} {value} is not warm"
        assert red >= 0x14, f"{name} {value} is nearly black"
    # The gradient really uses the tokens (and not the old blue-black ones).
    background = canvas.evaluate("el => getComputedStyle(el).backgroundImage")
    for value in tokens.values():
        rgb = ", ".join(str(int(value[i : i + 2], 16)) for i in (1, 3, 5))
        assert f"rgb({rgb})" in background, (value, background)


@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_the_text_of_the_sections_keeps_4_5_to_1_on_the_dark_sky(page, home_full, size):
    """Worst case: every translucent layer is composited over a white pixel (a star)."""
    use(page, size, "dark")
    page.goto("/sr/")
    checked = 0
    for testid in JS_WARM_MAIN_SECTIONS:
        section = page.get_by_test_id(testid)
        if section.count() == 0:
            continue
        checked += 1
        rows = section.evaluate(JS_WORST_CASE_RATIOS)
        assert rows, testid
        weak = [row for row in rows if row[1] < MIN_CONTRAST]
        assert not weak, (testid, weak)
    assert checked >= 2, "too few home sections to measure"


# --- AC-9: the rover does not claim to drive when it stands ----------------------------------

ROVER_DRIVING = {
    "sr": "Ровер вози по површини Марса. Кликните или додирните да стане и сними фотографије.",
    "en": "The rover drives across the surface of Mars. Click or tap to make it stop and take "
    "pictures.",
}
ROVER_PARKED = {
    "sr": "Ровер стоји на површини Марса. Кликните или додирните да сними фотографију.",
    "en": "The rover is parked on the surface of Mars. Click or tap to make it take a picture.",
}
ROVER_HINT_PARKED = {
    "sr": "Ровер стоји. Кликните или додирните да сними фотографију.",
    "en": "The rover is parked. Click or tap to make it take a picture.",
}
DRIVING_WORDS = re.compile(r"вози|vozi|drives", re.I)


def assert_rover_parked(page, lang: str) -> None:
    track = page.get_by_test_id("rover-track")
    hint = page.locator(".rover-hint")
    expect(hint.locator(".still")).to_be_visible()
    expect(hint.locator(".def")).to_be_hidden()
    expect(hint.locator(".alt")).to_be_hidden()
    expect(track).to_have_attribute("aria-label", ROVER_PARKED[lang])
    assert not DRIVING_WORDS.search(squash(hint.locator(".still").inner_text()))
    assert squash(hint.locator(".still").inner_text()) == ROVER_HINT_PARKED[lang]


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_rover_says_it_stands_when_the_motion_is_switched_off(page, home_full, lang):
    use(page, DESKTOP)
    page.add_init_script(f"localStorage.setItem('{MOTION_KEY}', 'off')")
    page.goto(f"/{lang}/")
    expect(page.locator("html")).to_have_attribute("data-motion", "off")
    assert_rover_parked(page, lang)


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_rover_says_it_stands_under_reduced_motion(page, home_full, lang):
    use(page, DESKTOP)
    page.emulate_media(reduced_motion="reduce")
    page.goto(f"/{lang}/")
    assert_rover_parked(page, lang)


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_rover_label_follows_the_motion_button(page, home_full, lang):
    use(page, DESKTOP)
    page.goto(f"/{lang}/")
    home = KlubHome(page)
    expect(home.rover_track).to_have_attribute("aria-label", ROVER_DRIVING[lang])
    expect(page.locator(".rover-hint .def")).to_be_visible()
    home.motion.click()
    assert_rover_parked(page, lang)
    home.motion.click()
    expect(home.rover_track).to_have_attribute("aria-label", ROVER_DRIVING[lang])


# --- AC-13: the place of the motion button ------------------------------------------------------


def test_the_motion_button_is_under_the_answer_card_and_clear_of_the_header_at_360(page, home_full):
    """AC-13: not above the heading, >= 16 px under the header, under the card."""
    use(page, PHONE)
    page.goto("/sr/")
    button = KlubHome(page).motion
    expect(button).to_be_attached()
    page.wait_for_function("() => !document.querySelector('[data-testid=motion-toggle]').hidden")
    box = button.bounding_box()
    header = page.get_by_test_id("site-header").bounding_box()
    answer = page.get_by_test_id("visit-answer").bounding_box()
    h1 = page.locator("main h1").first.bounding_box()
    assert box and header and answer and h1
    assert box["y"] >= h1["y"] + h1["height"], (box, h1)
    assert box["y"] - (header["y"] + header["height"]) >= 16, (box, header)
    assert box["y"] >= answer["y"] + answer["height"] - 1, (box, answer)
    assert box["width"] >= 44 and box["height"] >= 44, box
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]


def test_the_motion_button_is_under_the_answer_card_on_the_left_edge_at_1280(page, home_full):
    use(page, DESKTOP)
    page.goto("/sr/")
    expect(KlubHome(page).motion).to_be_visible()
    box = KlubHome(page).motion.bounding_box()
    answer = page.get_by_test_id("visit-answer").bounding_box()
    header = page.get_by_test_id("site-header").bounding_box()
    assert box and answer and header
    assert box["y"] >= answer["y"] + answer["height"] - 1, (box, answer)
    assert abs(box["x"] - answer["x"]) <= 2, (box, answer)
    assert box["y"] - (header["y"] + header["height"]) >= 16, (box, header)


# --- AC-14: the label changes, there is no aria-pressed ----------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_the_motion_button_changes_its_label_and_has_no_pressed_state(page, home_full, lang):
    use(page, DESKTOP)
    page.goto(f"/{lang}/")
    home = KlubHome(page)
    expect(home.motion).to_be_visible()
    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_off(home.motion)).to_have_text(MOTION_STOP[lang])
    expect(label_off(home.motion).locator("use")).to_have_attribute("href", "#i-pause")
    expect(label_on(home.motion)).to_be_hidden()
    expect(page.get_by_role("button", name=MOTION_STOP[lang])).to_have_count(1)

    home.motion.click()

    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_on(home.motion)).to_have_text(MOTION_START[lang])
    expect(label_on(home.motion).locator("use")).to_have_attribute("href", "#i-play")
    expect(label_off(home.motion)).to_be_hidden()
    expect(page.get_by_role("button", name=MOTION_START[lang])).to_have_count(1)


# --- AC-15: the membership band at 1280 ---------------------------------------------------------

JS_TEXT_RIGHT_EDGE = """el => {
  const range = document.createRange();
  range.selectNodeContents(el);
  return Math.max(...[...range.getClientRects()].map((rect) => rect.right));
}"""


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_price_and_the_buttons_of_the_band_stand_close_and_the_notes_are_readable(
    page, home_full, scheme
):
    use(page, DESKTOP, scheme)
    page.goto("/sr/")
    band = page.get_by_test_id("home-membership")
    expect(band).to_be_visible()
    price = page.get_by_test_id("membership-price")
    expect(price).to_be_visible()
    actions = band.locator(".member-actions").bounding_box()
    assert actions is not None
    gap = actions["x"] - price.evaluate(JS_TEXT_RIGHT_EDGE)
    assert 0 <= gap <= 120, f"the gap between the price and the buttons is {gap:.0f} px"
    notes = band.locator(".note")
    assert notes.count() > 0, "the band has no notes"
    for index in range(notes.count()):
        note = notes.nth(index)
        assert note.evaluate("el => parseFloat(getComputedStyle(el).fontSize)") >= 14
        rows = note.evaluate(JS_WORST_CASE_RATIOS)
        assert rows, "the note has no own text"
        assert all(row[1] >= MIN_CONTRAST for row in rows), rows


# --- AC-16: the phone menu ----------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_phone_menu_reads_left_to_right_top_to_bottom_in_the_dom_order(page, home_full, lang):
    use(page, PHONE)
    page.goto(f"/{lang}/")
    menu = page.get_by_test_id("nav-mobile")
    menu.locator("summary").click()
    expect(menu).to_have_attribute("open", "")
    boxes = []
    for testid in NAV_ORDER:
        link = menu.get_by_test_id(testid.replace("nav-", "nav-mobile-", 1))
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box is not None
        boxes.append((testid, box))
    for (before, a), (after, b) in itertools.pairwise(boxes):
        same_row = abs(b["y"] - a["y"]) <= 2
        assert (same_row and b["x"] > a["x"]) or b["y"] > a["y"] + 2, (before, a, after, b)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]


def test_the_opened_menu_shows_a_close_icon_instead_of_the_menu_icon(page, home_full):
    use(page, PHONE)
    page.goto("/sr/")
    menu = page.get_by_test_id("nav-mobile")
    summary = menu.locator("summary")
    expect(summary.locator("svg.i-open")).to_be_visible()
    expect(summary.locator("svg.i-close")).to_be_hidden()
    summary.click()
    expect(summary.locator("svg.i-close")).to_be_visible()
    expect(summary.locator("svg.i-open")).to_be_hidden()
    expect(summary.locator("svg.i-close use")).to_have_attribute("href", "#i-close")
    summary.click()
    expect(summary.locator("svg.i-open")).to_be_visible()
