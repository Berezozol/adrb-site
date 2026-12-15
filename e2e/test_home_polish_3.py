"""Home page, small fixes after the critique of 2026-12-15.

Specification: docs/proposals/2026-12-15-home-polish-3.md.

AC-1 no gap between the membership band and the footer, AC-4 the line spacing of the steps of
"First time with us?" on a phone, AC-5 the orbit diagram on a phone, AC-6 the call button on the
first screen of 360 x 640. The clock is frozen (``home_full``): Thursday 10 December 2026, 16:00
Belgrade.

Decision of 2026-12-15 (frontend-dev) for AC-5: on a phone the planet labels are hidden as a whole
(``.orbit text`` is ``display:none`` below 720 px); the circles and the orbits stay, and the
``aria-label`` of the SVG names the five planets. From 720 px the labels are visible.
"""

import pytest
from playwright.sync_api import expect

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
PHONE = {"width": 360, "height": 800}
SMALL_PHONE = {"width": 360, "height": 640}
DESKTOP = {"width": 1280, "height": 800}
TAP_TARGET = 44
PLANETS = ["venus", "earth", "mars", "jupiter", "saturn"]

JS_GAP = """([upper, lower]) => {
  const a = document.querySelector(upper).getBoundingClientRect();
  const b = document.querySelector(lower).getBoundingClientRect();
  return b.top - a.bottom;
}"""
JS_LINE_HEIGHT = "el => parseFloat(getComputedStyle(el).lineHeight)"
JS_LINK_BOXES = """el => [...el.querySelectorAll('a')].map((a) => {
  const r = a.getBoundingClientRect();
  return {height: r.height, width: r.width};
})"""
JS_ORBIT_LABELS = """el => [...el.querySelectorAll('text')].map((t) => t.textContent.trim())"""


def use(page, size, scheme="light") -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


# --- AC-1: the membership band touches the footer ---------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_there_is_no_gap_between_the_membership_band_and_the_footer(page, home_full, size, scheme):
    use(page, size, scheme)
    page.goto("/sr/")
    expect(page.get_by_test_id("home-membership")).to_be_visible()
    expect(page.get_by_test_id("site-footer")).to_be_attached()
    gap = page.evaluate(JS_GAP, ['[data-testid="home-membership"]', '[data-testid="site-footer"]'])
    assert abs(gap) < 0.5, f"{gap:.2f} px between the membership band and the footer"


# --- AC-4: the steps of "First time with us?" on a phone ---------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_the_first_and_the_third_step_have_the_line_spacing_of_the_second_and_tall_links(
    page, home_full, lang
):
    use(page, PHONE)
    page.goto(f"/{lang}/")
    steps = page.get_by_test_id("first-visit-step")
    count = steps.count()
    assert count >= 2, "the section lost its steps"
    expect(steps.first).to_be_visible()
    reference = steps.nth(1).evaluate(JS_LINE_HEIGHT)
    for index in range(count):
        step = steps.nth(index)
        line = step.evaluate(JS_LINE_HEIGHT)
        assert line <= reference + 1, f"step {index + 1}: line {line} px, step 2: {reference} px"
        for link in step.evaluate(JS_LINK_BOXES):
            assert link["height"] >= TAP_TARGET, (index + 1, link)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]


# --- AC-5: the orbit diagram -------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_on_a_phone_the_orbit_labels_are_hidden_but_the_circles_stay_and_the_svg_names_the_planets(
    page, home_full, lang
):
    use(page, PHONE)
    page.goto(f"/{lang}/")
    orbit = page.get_by_test_id("orbit-model")
    expect(orbit).to_be_visible()
    texts = orbit.locator("svg text")
    assert texts.count() == len(PLANETS)
    for index in range(texts.count()):
        expect(texts.nth(index)).to_be_hidden()
    expect(orbit.locator("svg circle.sun")).to_be_visible()
    for planet in PLANETS:
        expect(orbit.locator(f"g[data-planet={planet}] circle.pl")).to_be_visible()
    assert orbit.locator("svg ellipse.ring").count() == len(PLANETS)
    label = orbit.locator("svg").get_attribute("aria-label") or ""
    names = orbit.evaluate(JS_ORBIT_LABELS)
    assert len(names) == len(PLANETS) and all(names), names
    for name in names:
        assert name in label, (name, label)


@pytest.mark.parametrize("lang", LANGS)
def test_on_a_wide_screen_the_orbit_labels_name_the_planets(page, home_full, lang):
    use(page, DESKTOP)
    page.goto(f"/{lang}/")
    orbit = page.get_by_test_id("orbit-model")
    expect(orbit).to_be_visible()
    texts = orbit.locator("svg text")
    assert texts.count() == len(PLANETS)
    for index in range(texts.count()):
        expect(texts.nth(index)).to_be_visible()
    names = orbit.evaluate(JS_ORBIT_LABELS)
    assert len(set(names)) == len(PLANETS), names
    for planet, name in zip(PLANETS, names, strict=True):
        expect(orbit.locator(f"g[data-planet={planet}] text")).to_have_text(name)


# --- AC-6: the call button on the first screen of a small phone --------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_call_button_is_whole_on_the_first_screen_of_360_x_640(page, home_full, lang, scheme):
    use(page, SMALL_PHONE, scheme)
    page.goto(f"/{lang}/")
    call = page.get_by_test_id("visit-call")
    expect(call).to_be_visible()
    box = call.bounding_box()
    assert box is not None
    assert box["y"] + box["height"] <= SMALL_PHONE["height"], (
        f"the call button ends at {box['y'] + box['height']:.0f} px, the screen is "
        f"{SMALL_PHONE['height']} px"
    )
    expect(call).to_be_in_viewport(ratio=1)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= SMALL_PHONE["width"]
