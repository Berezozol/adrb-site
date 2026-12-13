# ruff: noqa: F811
"""Klub uzivo: the moving models of the home page (docs/proposals/2026-12-13-klub-ziv.md).

Moon (AC-17, AC-18), orbits (AC-20), telescope (AC-21), rover (AC-22), ISS (AC-23), tap targets
(AC-27) and the page without JavaScript (AC-34).
"""

import io
import re

import pytest
from klub_world import klub_home, moon_night  # noqa: F401  (fixtures)
from playwright.sync_api import expect

from pages.klub_ziv import (
    HINT_OFF,
    HINT_ON,
    MOON_TABLE,
    MOON_TOLERANCE,
    SCOPE_OFF,
    SCOPE_ON,
    SPEED_OFF,
    SPEED_ON,
    KlubHome,
    label_off,
    label_on,
    prepare,
    tab_to,
)

MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
SIZES = [MOBILE, DESKTOP]
SIZE_IDS = ["mobile-360", "desktop-1280"]
MONTH_MS = 7000


def luminance_halves(png: bytes) -> tuple[float, float]:
    """Mean brightness of the left and the right half of a screenshot."""
    from PIL import Image

    image = Image.open(io.BytesIO(png)).convert("L")
    width, height = image.size
    left = image.crop((0, 0, width // 2, height))
    right = image.crop((width // 2, 0, width, height))

    def mean(part) -> float:
        data = list(part.get_flattened_data())
        return sum(data) / len(data)

    return mean(left), mean(right)


# --- AC-17: the Moon shows the phase of the night ------------------------------------------------


@pytest.mark.parametrize("phase, illumination, expected", MOON_TABLE)
def test_moon_model_shows_the_fraction_of_the_night(
    page, moon_night, phase, illumination, expected
):
    moon_night(phase, illumination)
    prepare(page, clock=True)
    home = KlubHome(page).open()
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))
    assert home.moon_f() == pytest.approx(expected, abs=MOON_TOLERANCE)
    assert home.moon.get_attribute("data-moon-phase") == phase
    assert home.moon.get_attribute("data-moon-illumination") == str(illumination)


@pytest.mark.parametrize(
    "phase, illumination, lit_side",
    [
        ("waxing_crescent", 20, "right"),
        ("first_quarter", 50, "right"),
        ("waxing_gibbous", 78, "right"),
        ("waning_gibbous", 78, "left"),
        ("last_quarter", 50, "left"),
        ("waning_crescent", 20, "left"),
    ],
)
def test_the_lit_side_of_the_moon_follows_the_phase(
    page, moon_night, phase, illumination, lit_side
):
    """Waxing: lit on the right; waning: on the left (northern hemisphere)."""
    moon_night(phase, illumination)
    prepare(page, clock=True)
    home = KlubHome(page).open()
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))
    left, right = luminance_halves(home.moon.locator("svg.moon-model-art").screenshot())
    lit, dark = (right, left) if lit_side == "right" else (left, right)
    assert lit > dark + 5, f"{phase}: left={left:.1f} right={right:.1f}, expected {lit_side} lit"


def test_moon_text_never_changes_with_the_animation(page, moon_night):
    """AC-17 (decision 7): the summary is the data of the night, only the picture moves."""
    moon_night("waxing_gibbous", 78)
    prepare(page, clock=True)
    home = KlubHome(page).open()
    expect(home.moon_summary).to_have_text("Растући Месец, 78%")
    today = home.moon_f()
    tab_to(page, "moon-model")
    page.keyboard.press("Enter")
    expect(home.moon).to_have_attribute("aria-pressed", "true")
    page.clock.run_for(MONTH_MS // 2)
    assert home.moon_f() != pytest.approx(today, abs=MOON_TOLERANCE)
    expect(home.moon_summary).to_have_text("Растући Месец, 78%")
    page.clock.run_for(MONTH_MS)
    expect(home.moon_summary).to_have_text("Растући Месец, 78%")


# --- AC-18: the lunar month by keyboard ----------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_enter_on_the_moon_plays_a_month_in_seven_seconds(page, moon_night, lang):
    moon_night("waxing_gibbous", 78)
    prepare(page, clock=True)
    home = KlubHome(page).open(lang)
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))
    today = home.moon_f()
    tab_to(page, "moon-model")
    page.keyboard.press("Enter")
    expect(home.moon).to_have_attribute("aria-pressed", "true")
    expect(label_on(home.moon_hint)).to_be_visible()
    expect(label_on(home.moon_hint)).to_have_text(HINT_ON[lang])
    expect(label_off(home.moon_hint)).to_be_hidden()
    page.clock.run_for(MONTH_MS + 500)
    expect(home.moon).to_have_attribute("aria-pressed", "false")
    expect(label_off(home.moon_hint)).to_be_visible()
    expect(label_off(home.moon_hint)).to_have_text(HINT_OFF[lang])
    expect(label_on(home.moon_hint)).to_be_hidden()
    assert home.moon_f() == pytest.approx(today, abs=MOON_TOLERANCE)


def test_reduced_motion_steps_through_the_quarters(page, moon_night):
    """AC-18: 0.25 -> 0.5 -> 0.75 -> 0 -> today, pressed while a foreign frame is shown."""
    moon_night("waxing_gibbous", 78)
    prepare(page, reduced=True, clock=True)
    home = KlubHome(page).open()
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))
    today = home.moon_f()
    tab_to(page, "moon-model")
    for quarter in (0.25, 0.5, 0.75, 0.0):
        page.keyboard.press("Enter")
        expect(home.moon).to_have_attribute("aria-pressed", "true")
        assert home.moon_f() == pytest.approx(quarter, abs=MOON_TOLERANCE)
    page.keyboard.press("Enter")
    expect(home.moon).to_have_attribute("aria-pressed", "false")
    assert home.moon_f() == pytest.approx(today, abs=MOON_TOLERANCE)


# --- AC-20: the orbits ---------------------------------------------------------------------------


def test_speed_button_makes_the_earth_run_much_faster(page, klub_home):
    prepare(page, clock=True)
    home = KlubHome(page).open()
    expect(home.orbit_speed).to_be_visible()
    expect(label_off(home.orbit_speed)).to_have_text(SPEED_OFF["sr"])

    def turned_in_a_second() -> float:
        start = home.earth_angle()
        page.clock.run_for(1000)
        return (home.earth_angle() - start) % 360

    tab_to(page, "orbit-speed")
    slow = turned_in_a_second()
    assert slow > 0, "the Earth stands still at normal speed"
    page.keyboard.press("Enter")
    expect(home.orbit_speed).to_have_attribute("aria-pressed", "true")
    expect(label_on(home.orbit_speed)).to_be_visible()
    expect(label_on(home.orbit_speed)).to_have_text(SPEED_ON["sr"])
    fast = turned_in_a_second()
    assert fast >= 10 * slow, f"slow {slow:.2f} deg/s, fast {fast:.2f} deg/s"
    page.keyboard.press("Enter")
    expect(home.orbit_speed).to_have_attribute("aria-pressed", "false")
    expect(label_off(home.orbit_speed)).to_be_visible()
    expect(label_off(home.orbit_speed)).to_have_text(SPEED_OFF["sr"])


def test_speed_button_is_shown_with_motion_and_hidden_under_reduced_motion(page, klub_home):
    """MINOR-8: with reduced motion the button could do nothing, so it stays hidden."""
    page.set_viewport_size(DESKTOP)
    prepare(page, reduced=True)
    home = KlubHome(page).open()
    home.expect_ready_models(wide=True, reduced=True)
    expect(home.orbit_speed).to_have_attribute("hidden", "")
    page.emulate_media(reduced_motion="no-preference")
    page.reload()
    home.expect_ready_models(wide=True)


# --- AC-21: the telescope ------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_scope_button_turns_the_telescope_to_saturn_and_back(page, klub_home, lang):
    prepare(page)
    home = KlubHome(page).open(lang)
    expect(home.scope).to_be_visible()
    expect(label_off(home.scope)).to_have_text(SCOPE_OFF[lang])
    tab_to(page, "scope-aim")
    page.keyboard.press("Enter")
    expect(home.slot).to_have_class(re.compile(r"\bis-aimed\b"))
    expect(home.scope).to_have_attribute("aria-pressed", "true")
    expect(label_on(home.scope)).to_be_visible()
    expect(label_on(home.scope)).to_have_text(SCOPE_ON[lang])
    page.keyboard.press("Enter")
    expect(home.slot).not_to_have_class(re.compile(r"\bis-aimed\b"))
    expect(home.scope).to_have_attribute("aria-pressed", "false")
    expect(label_off(home.scope)).to_have_text(SCOPE_OFF[lang])


# --- AC-22: the rover ----------------------------------------------------------------------------


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_rover_stops_to_take_pictures_and_credit_stays_visible(page, klub_home, size):
    page.set_viewport_size(size)
    prepare(page)
    home = KlubHome(page).open()
    expect(home.rover).to_be_visible()
    expect(home.rover_track).to_have_attribute("aria-pressed", "false")
    credits = page.get_by_test_id("mars-strip").get_by_test_id("mars-photo-credit")
    assert credits.count() > 0
    for index in range(credits.count()):
        expect(credits.nth(index)).to_be_visible()
    tab_to(page, "rover-track")
    page.keyboard.press("Enter")
    expect(home.rover).to_have_class(re.compile(r"\bis-stopped\b"))
    expect(home.rover_track).to_have_attribute("aria-pressed", "true")
    assert (
        home.rover.locator(".rover").evaluate("e => getComputedStyle(e).animationPlayState")
        == "paused"
    )
    expect(home.rover.locator(".alt")).to_be_visible()
    for index in range(credits.count()):
        expect(credits.nth(index)).to_be_visible()


# --- AC-23: the ISS stays behind the text --------------------------------------------------------


def test_iss_lies_below_the_hero_text(page, klub_home):
    prepare(page)
    page.set_viewport_size(DESKTOP)
    home = KlubHome(page).open()
    expect(home.iss).to_have_attribute("aria-hidden", "true")
    z = home.hero.evaluate(
        """hero => {
          const num = v => (v === 'auto' ? 0 : parseInt(v, 10));
          const iss = hero.querySelector('[data-testid="iss-model"]');
          const wrap = hero.querySelector('.wrap');
          return [num(getComputedStyle(iss).zIndex), num(getComputedStyle(wrap).zIndex)];
        }"""
    )
    assert z[0] < z[1], f"ISS z-index {z[0]} is not below .wrap {z[1]}"


# --- AC-27: tap targets and focus ring -----------------------------------------------------------


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
@pytest.mark.parametrize("testid", ["moon-model", "orbit-speed", "scope-aim", "rover-track"])
def test_model_buttons_are_44px_with_a_3px_focus_ring(page, klub_home, size, testid):
    page.set_viewport_size(size)
    prepare(page)
    home = KlubHome(page).open()
    home.expect_ready_models(wide=size == DESKTOP)
    button = page.get_by_test_id(testid)
    if testid == "scope-aim" and size == MOBILE:
        # B-1: the photo frame (and the telescope button in it) is hidden at 360 px.
        expect(button).to_be_hidden()
        expect(home.slot).to_have_css("display", "none")
        assert "Сатурн" not in page.get_by_test_id("home-first-visit").aria_snapshot()
        return
    box = button.bounding_box()
    assert box and box["width"] >= 44 and box["height"] >= 44, (testid, box)
    tab_to(page, testid)
    ring = button.evaluate(
        "e => { const s = getComputedStyle(e);"
        " return [s.outlineStyle, s.outlineWidth, s.outlineOffset]; }"
    )
    assert ring[0] != "none" and ring[1] == "3px" and ring[2] == "3px", (testid, ring)


# --- AC-34: without JavaScript -------------------------------------------------------------------


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_without_javascript_the_blocks_still_tell_everything(browser, base_url, klub_home, size):
    context = browser.new_context(base_url=base_url, java_script_enabled=False, viewport=size)
    try:
        page = context.new_page()
        home = KlubHome(page).open()
        expect(home.hero).to_be_visible()
        expect(home.moon_summary).to_have_text("Растући Месец, 78%")
        assert home.moon.locator("use").get_attribute("href") == "#moon-waxing_gibbous"
        expect(home.orbit_speed).to_be_hidden()
        expect(home.scope).to_be_hidden()
        expect(home.orbit.locator(".model-note")).to_be_visible()
        expect(home.rover).to_be_visible()
        # JS is off: read the layout through the body box, not scrollWidth.
        box = page.locator("body").bounding_box()
        assert box and box["width"] <= size["width"] + 1, box
    finally:
        context.close()
