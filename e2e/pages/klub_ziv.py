"""Page object of the home models and sky (docs/proposals/2026-12-13-klub-ziv.md).

Names come from the specification (6.2 and "common names"), not from the implementation.
"""

import re
from datetime import datetime

from playwright.sync_api import Locator, Page, expect

# 6.3: data-moon-f of every night of the table (phase, illumination, f).
MOON_TABLE = [
    ("new_moon", 0, 0.000),
    ("waxing_crescent", 20, 0.148),
    ("first_quarter", 50, 0.250),
    ("waxing_gibbous", 78, 0.345),
    ("full_moon", 100, 0.500),
    ("waning_gibbous", 78, 0.655),
    ("last_quarter", 50, 0.750),
    ("waning_crescent", 20, 0.852),
    ("waxing_gibbous", 100, 0.500),
    ("waning_crescent", 0, 0.000),
]
MOON_TOLERANCE = 0.002

# Visible Serbian/English strings of the models (spec 7; sr values as amended by content-editor).
HINT_ON = {
    "sr": "Један лунарни месец за неколико секунди…",
    "en": "One lunar month in a few seconds…",
}
# Round 2 (F9, owner's decision of 2026-12-15): "click or tap", "whole cycle" (was "lunar month").
HINT_OFF = {
    "sr": "Кликните или додирните да видите цео месечев циклус",
    "en": "Click or tap to see the whole lunar cycle",
}
SCENE_LABEL = {
    "sr": "Купола опсерваторије и телескоп који се окреће ка Сатурну",
    "en": "Observatory dome and a telescope turning towards Saturn",
}
SCENE_NOTE = {"sr": "Илустрација, није у размери.", "en": "Illustration, not to scale."}
SPEED_ON = {"sr": "Нормалан ход", "en": "Normal speed"}
SPEED_OFF = {"sr": "Убрзај време", "en": "Speed up time"}
SCOPE_ON = {"sr": "Врати телескоп", "en": "Turn the telescope back"}
SCOPE_OFF = {"sr": "Усмери телескоп на Сатурн", "en": "Point the telescope at Saturn"}
PLANETS = ["venus", "earth", "mars", "jupiter", "saturn"]

HIDE_DOCUMENT = """
Object.defineProperty(document, 'hidden',
  {configurable: true, get: () => window.__fakeHidden === true});
Object.defineProperty(document, 'visibilityState',
  {configurable: true, get: () => window.__fakeHidden === true ? 'hidden' : 'visible'});
"""

JS_EARTH_ANGLE = """
() => {
  const g = document.querySelector('[data-testid="orbit-model"] g[data-planet="earth"]');
  const svg = g.ownerSVGElement;
  const t = g.getAttribute('transform') || '';
  const rot = /rotate\\(\\s*(-?[\\d.]+)/.exec(t);
  if (rot) return parseFloat(rot[1]);
  const move = /translate\\(\\s*(-?[\\d.]+)[ ,]+(-?[\\d.]+)/.exec(t);
  const box = svg.viewBox.baseVal;
  const cx = box.x + box.width / 2, cy = box.y + box.height / 2;
  return Math.atan2(parseFloat(move[2]) - cy, parseFloat(move[1]) - cx) * 180 / Math.PI;
}
"""


def prepare(page: Page, *, scheme: str = "light", reduced: bool = False, clock: bool = False):
    """Set the media features (and optionally the fake clock) before the first navigation."""
    page.emulate_media(
        color_scheme=scheme,  # type: ignore[arg-type]
        reduced_motion="reduce" if reduced else "no-preference",
    )
    if clock:
        page.clock.install(time=datetime.now())


def tab_to(page: Page, testid: str, limit: int = 200) -> None:
    """Move the keyboard focus with Tab until the element with ``data-testid`` has it."""
    for _ in range(limit):
        page.keyboard.press("Tab")
        if page.evaluate("document.activeElement && document.activeElement.dataset.testid") == (
            testid
        ):
            return
    raise AssertionError(f"Tab never reached {testid!r} in {limit} presses")


class KlubHome:
    def __init__(self, page: Page):
        self.page = page
        self.hero = page.get_by_test_id("home-hero")
        self.canvas_page = page.get_by_test_id("sky-canvas-page")
        self.canvas_hero = page.get_by_test_id("sky-canvas-hero")
        self.iss = page.get_by_test_id("iss-model")
        self.moon = page.get_by_test_id("moon-model")
        self.moon_summary = page.get_by_test_id("moon-summary")
        self.moon_hint = page.get_by_test_id("moon-hint")
        self.orbit = page.get_by_test_id("orbit-model")
        self.orbit_speed = page.get_by_test_id("orbit-speed")
        self.scope = page.get_by_test_id("scope-aim")
        self.art = page.get_by_test_id("first-visit-art")
        self.motion = page.get_by_test_id("motion-toggle")
        self.html = page.locator("html")
        self.rover = page.get_by_test_id("rover-model")
        self.rover_track = page.get_by_test_id("rover-track")
        self.theme_toggle = page.get_by_test_id("theme-toggle")

    def open(self, lang: str = "sr", *, wait: str = "load") -> "KlubHome":
        self.page.goto(f"/{lang}/", wait_until=wait)  # type: ignore[arg-type]
        return self

    def canvas(self, scheme: str) -> Locator:
        return self.canvas_page if scheme == "dark" else self.canvas_hero

    def meteors(self, canvas: Locator) -> int:
        return int(canvas.get_attribute("data-meteor-count") or "-1")

    def moon_f(self) -> float:
        return float(self.moon.get_attribute("data-moon-f") or "nan")

    def expect_ready_models(self, *, wide: bool, reduced: bool = False) -> None:
        """JS has taken over: the live Moon is on; the buttons follow viewport and motion.

        The speed button stays hidden under reduced motion (it could do nothing); the telescope
        button lives in the photo frame, which is hidden at 360 px.
        """
        expect(self.moon).to_have_class(re.compile(r"\bis-live\b"))
        if reduced:
            expect(self.orbit_speed).to_be_hidden()
        else:
            expect(self.orbit_speed).to_be_visible()
        if wide:
            expect(self.scope).to_be_visible()
        else:
            expect(self.scope).to_be_hidden()

    def earth_angle(self) -> float:
        return float(self.page.evaluate(JS_EARTH_ANGLE))


def label_on(button: Locator) -> Locator:
    return button.locator(".label-on")


def label_off(button: Locator) -> Locator:
    return button.locator(".label-off")


# --- the motion switch (docs/proposals/2026-12-14-home-critique-fixes.md 6.5) ---------------

MOTION_KEY = "adrb-motion"
MOTION_STOP = {"sr": "Заустави кретање", "sr-latn": "Zaustavi kretanje", "en": "Stop the motion"}
MOTION_START = {"sr": "Покрени кретање", "sr-latn": "Pokreni kretanje", "en": "Start the motion"}

# The CSS/Web animations of the rover, its wheels and the ISS that are running right now.
JS_RUNNING_MODEL_ANIMATIONS = """
() => document.getAnimations()
  .filter((a) => a.playState === 'running'
    && a.effect && a.effect.target && a.effect.target.closest
    && a.effect.target.closest('.rover, .wheel, .iss'))
  .map((a) => a.animationName || a.id || a.effect.target.className.baseVal
    || a.effect.target.className)
"""

# Records every value of ``data-sky-state`` any canvas ever has (from the first parsed element on),
# so "static from the first frame" can be told from "running, then static".
RECORD_SKY_STATES = """
window.__skyStates = [];
new MutationObserver((records) => {
  for (const record of records) {
    if (record.attributeName === 'data-sky-state') {
      window.__skyStates.push(record.target.getAttribute('data-sky-state'));
    }
  }
}).observe(document, {attributes: true, subtree: true, attributeFilter: ['data-sky-state']});
"""


def stored_motion(page: Page) -> str | None:
    return page.evaluate(f"localStorage.getItem('{MOTION_KEY}')")


def visible_canvases(page: Page) -> Locator:
    return page.locator("canvas.sky:visible")
