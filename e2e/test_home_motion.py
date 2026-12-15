# ruff: noqa: F811
"""The motion switch of the home page (docs/proposals/2026-12-14-home-critique-fixes.md, 6.5).

AC-16 stop, AC-17 remembered across a reload, AC-18 reduced motion wins, AC-19 the models stand
still, AC-20 the key survives other pages and only ``'off'`` counts, AC-21 the green hero sky in
the dark theme. Round 2 (owner's decision of 2026-12-15, F12): the button has no ``aria-pressed``;
its label changes ("Заустави кретање" <-> "Покрени кретање"). The state is read through
``html[data-motion]``, ``data-sky-state``,
``localStorage['adrb-motion']`` and the Web Animations API, never through pixels.
"""

import re

import pytest
from design_checks import _JS_LIB, JS_TOKENS, MIN_TEXT_CONTRAST
from klub_world import klub_home, moon_night  # noqa: F401  (fixtures)
from playwright.sync_api import expect

from pages.klub_ziv import (
    JS_RUNNING_MODEL_ANIMATIONS,
    MOON_TOLERANCE,
    MOTION_KEY,
    MOTION_START,
    MOTION_STOP,
    RECORD_SKY_STATES,
    KlubHome,
    label_off,
    label_on,
    prepare,
    stored_motion,
    tab_to,
    visible_canvases,
)

MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
SCHEMES = ["light", "dark"]
JS_NO_RUNNING_MODEL_ANIMATIONS = f"({JS_RUNNING_MODEL_ANIMATIONS})().length === 0"


def expect_every_canvas(page, state: str) -> None:
    """All canvases that are on screen have ``data-sky-state`` equal to ``state``."""
    canvases = visible_canvases(page)
    expect(canvases.first).to_be_visible()
    for canvas in canvases.all():
        expect(canvas).to_have_attribute("data-sky-state", state)


def expect_motion_off(home: KlubHome, lang: str = "sr") -> None:
    expect(home.html).to_have_attribute("data-motion", "off")
    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_on(home.motion)).to_be_visible()
    expect(label_on(home.motion)).to_have_text(MOTION_START[lang])
    expect(label_off(home.motion)).to_be_hidden()


# --- AC-16: the button stops the sky, the ISS, the rover ---------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_the_motion_button_stops_the_sky_the_iss_and_the_rover(page, klub_home, scheme):
    page.set_viewport_size(DESKTOP)
    prepare(page, scheme=scheme)
    home = KlubHome(page).open()
    expect(home.motion).to_be_visible()
    box = home.motion.bounding_box()
    assert box and box["width"] >= 44 and box["height"] >= 44, box
    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_off(home.motion)).to_have_text(MOTION_STOP["sr"])
    expect(label_on(home.motion)).to_be_hidden()
    expect(home.html).not_to_have_attribute("data-motion", re.compile(".*"))
    expect_every_canvas(page, "running")
    expect(home.iss).not_to_have_css("display", "none")
    # Before the click something does move: otherwise the check below proves nothing.
    assert page.evaluate(f"({JS_RUNNING_MODEL_ANIMATIONS})().length") > 0

    home.motion.click()

    expect_motion_off(home)
    assert stored_motion(page) == "off"
    expect_every_canvas(page, "static")
    expect(home.iss).to_have_css("display", "none")
    page.wait_for_function(JS_NO_RUNNING_MODEL_ANIMATIONS)


# --- AC-17: the choice survives a reload and is taken back by the second press -----------------


def test_the_choice_is_remembered_from_the_first_frame_and_taken_back(page, klub_home):
    prepare(page)
    home = KlubHome(page).open()
    home.motion.click()
    expect_motion_off(home)

    page.add_init_script(RECORD_SKY_STATES)
    page.reload(wait_until="domcontentloaded")
    # ``theme-init.js`` sets the attribute in <head>: it is there on DOMContentLoaded.
    assert page.evaluate("document.documentElement.dataset.motion") == "off"
    expect_motion_off(home)
    expect_every_canvas(page, "static")
    seen = set(page.evaluate("window.__skyStates"))
    assert seen <= {"static", "off"}, f"the sky ran before it stood still: {sorted(seen)}"

    home.motion.click()
    expect(home.html).not_to_have_attribute("data-motion", re.compile(".*"))
    assert stored_motion(page) is None
    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_off(home.motion)).to_be_visible()
    expect(home.canvas("light")).to_have_attribute("data-sky-state", "running")


# --- AC-18: reduced motion is stronger than the switch -----------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
def test_reduced_motion_hides_the_button_and_writes_nothing(page, klub_home, scheme):
    page.set_viewport_size(DESKTOP)
    prepare(page, scheme=scheme, reduced=True)
    home = KlubHome(page).open()
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))  # the scripts have run
    expect(home.motion).to_have_attribute("hidden", "")
    expect(home.motion).to_be_hidden()
    assert stored_motion(page) is None
    expect_every_canvas(page, "static")
    expect(home.iss).to_have_css("display", "none")
    page.wait_for_function(JS_NO_RUNNING_MODEL_ANIMATIONS)
    expect(home.html).not_to_have_attribute("data-motion", re.compile(".*"))
    assert stored_motion(page) is None


# --- AC-19: the models stand still like under reduced motion ------------------------------------


@pytest.mark.parametrize("mode", ["switch", "reduced"])
def test_with_motion_off_the_moon_steps_by_quarters_and_the_models_change_without_transition(
    page, moon_night, mode
):
    """Table of design/README.md "Правила движения": the same behaviour for both ways to stop."""
    moon_night("waxing_gibbous", 78)
    page.set_viewport_size(DESKTOP)
    prepare(page, reduced=mode == "reduced", clock=True)
    home = KlubHome(page).open()
    expect(home.moon).to_have_class(re.compile(r"\bis-live\b"))
    today = home.moon_f()
    if mode == "switch":
        home.motion.click()
        expect_motion_off(home)
    expect(home.orbit_speed).to_be_hidden()

    # Moon: 0.25 -> 0.5 -> 0.75 -> 0 -> today, one step per press.
    tab_to(page, "moon-model")
    for quarter in (0.25, 0.5, 0.75, 0.0):
        page.keyboard.press("Enter")
        expect(home.moon).to_have_attribute("aria-pressed", "true")
        assert home.moon_f() == pytest.approx(quarter, abs=MOON_TOLERANCE)
    page.keyboard.press("Enter")
    expect(home.moon).to_have_attribute("aria-pressed", "false")
    assert home.moon_f() == pytest.approx(today, abs=MOON_TOLERANCE)

    # Telescope: the state flips and nothing is animated on the way.
    tube = home.art.locator(".tube")
    durations = tube.evaluate("e => getComputedStyle(e).transitionDuration")
    assert set(durations.replace(" ", "").split(",")) <= {"0s"}, durations
    tab_to(page, "scope-aim")
    page.keyboard.press("Enter")
    expect(home.art).to_have_class(re.compile(r"\bis-aimed\b"))
    expect(home.scope).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Enter")
    expect(home.art).not_to_have_class(re.compile(r"\bis-aimed\b"))

    # Rover: no running animation; the button still changes its state.
    assert home.rover.locator(".rover").evaluate("e => getComputedStyle(e).animationName") == (
        "none"
    )
    tab_to(page, "rover-track")
    page.keyboard.press("Enter")
    expect(home.rover).to_have_class(re.compile(r"\bis-stopped\b"))
    expect(home.rover_track).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Enter")
    expect(home.rover).not_to_have_class(re.compile(r"\bis-stopped\b"))


# --- AC-20: the key outlives the page; only 'off' counts ----------------------------------------


def test_the_choice_survives_a_trip_to_another_page(page, klub_home):
    prepare(page)
    home = KlubHome(page).open()
    home.motion.click()
    expect_motion_off(home)

    page.goto("/sr/nebo/")
    expect(page.locator("html")).to_have_attribute("data-motion", "off")
    assert stored_motion(page) == "off"
    expect(page.get_by_test_id("motion-toggle")).to_have_count(0)  # the button is only on the home

    home.open()
    expect_motion_off(home)
    expect_every_canvas(page, "static")


@pytest.mark.parametrize("value", ["on", "true", "garbage", "OFF", " off", ""])
def test_any_value_but_off_leaves_the_motion_on(page, klub_home, value):
    prepare(page)
    page.goto("/sr/nebo/")
    page.evaluate(f"localStorage.setItem('{MOTION_KEY}', {value!r})")
    home = KlubHome(page).open()
    expect(home.motion).to_be_visible()
    expect(home.motion).not_to_have_attribute("aria-pressed", re.compile(".*"))
    expect(label_off(home.motion)).to_be_visible()
    expect(home.html).not_to_have_attribute("data-motion", re.compile(".*"))
    expect(home.canvas("light")).to_have_attribute("data-sky-state", "running")


# --- AC-21: the green sky of the hero in the dark theme -----------------------------------------

JS_HERO_TEXT_CONTRAST = (
    "([hero, stops]) => {"
    + _JS_LIB
    + """
  const gradient = stops.map((name) => tokenColor(name));
  const rows = [];
  for (const el of hero.querySelectorAll('*')) {
    if (!ownText(el) || !visible(el)) continue;
    let backdropColor = null;
    for (let node = el; node && node !== hero; node = node.parentElement) {
      const color = toRgb(getComputedStyle(node).backgroundColor);
      if (color.a === 1) { backdropColor = color; break; }
    }
    const fg = toRgb(getComputedStyle(el).color);
    const backs = backdropColor ? [backdropColor] : gradient;
    const worst = Math.min(...backs.map((b) => ratio(fg, b)));
    rows.push([el.tagName.toLowerCase() + ' "' + el.textContent.trim().slice(0, 30) + '"', worst]);
  }
  return rows;
}"""
)
SKY_HERO_STOPS = ["--sky-hero-0", "--sky-hero-1", "--sky-hero-2"]


def test_the_dark_hero_has_its_own_green_sky_and_readable_text(page, klub_home):
    page.set_viewport_size(DESKTOP)
    prepare(page, scheme="dark")
    home = KlubHome(page).open()
    hero_canvas = home.hero.locator("canvas.sky--hero")
    expect(hero_canvas).to_be_visible()
    expect(hero_canvas).not_to_have_attribute("data-sky-state", "off")
    tokens = page.evaluate(JS_TOKENS, SKY_HERO_STOPS)
    for name, value in tokens.items():
        red, green, blue = (int(value[i : i + 2], 16) for i in (1, 3, 5))
        assert green >= red and green > blue, f"{name} {value} is not green"
    rows = home.hero.evaluate(f"hero => ({JS_HERO_TEXT_CONTRAST})([hero, {SKY_HERO_STOPS!r}])")
    assert rows, "no hero text measured"
    weak = [row for row in rows if row[1] < MIN_TEXT_CONTRAST]
    assert not weak, weak


def test_the_light_hero_sky_is_unchanged(page, klub_home):
    page.set_viewport_size(DESKTOP)
    prepare(page, scheme="light")
    home = KlubHome(page).open()
    expect(home.canvas_hero).to_have_attribute("data-sky-state", "running")
    expect(home.canvas_page).to_have_attribute("data-sky-state", "off")
    expect(home.canvas_page).to_be_hidden()
