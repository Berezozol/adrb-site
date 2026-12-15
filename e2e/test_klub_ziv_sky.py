# ruff: noqa: F811
"""Klub uzivo: the canvas sky (docs/proposals/2026-12-13-klub-ziv.md, AC-11 to AC-15).

The sky is read through its observable state (``data-sky-state``, ``data-meteor-count``), never
through pixels; time comes from ``page.clock``.
"""

import pytest
from klub_world import klub_home  # noqa: F401  (fixture)
from playwright.sync_api import expect

from pages.klub_ziv import HIDE_DOCUMENT, KlubHome, prepare

SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}

JS_CANVAS_HAS_PIXELS = """
el => {
  const ctx = el.getContext('2d');
  const data = ctx.getImageData(0, 0, el.width, el.height).data;
  for (let i = 3; i < data.length; i += 4) if (data[i] > 0) return true;
  return false;
}
"""


@pytest.fixture(params=SCHEMES)
def scheme(request):
    return request.param


def test_dark_theme_shows_the_page_sky_and_light_theme_the_hero_sky(page, klub_home):
    """AC-11 as changed by AC-21 (2026-12-14): the page sky runs in the dark theme and the hero has
    its own green sky there too; in the light theme the hero sky runs and the page sky is off.
    The toggle swaps them in place."""
    prepare(page, scheme="dark")
    home = KlubHome(page).open()
    expect(home.canvas_page).to_have_attribute("data-sky-state", "running")
    expect(home.canvas_hero).to_be_visible()
    expect(home.canvas_hero).not_to_have_attribute("data-sky-state", "off")
    expect(home.canvas_page).to_have_attribute("aria-hidden", "true")
    assert home.canvas_page.evaluate("e => getComputedStyle(e).position") == "fixed"
    box = home.canvas_page.bounding_box()
    size = page.viewport_size
    assert box and size
    assert box["width"] >= size["width"] - 1 and box["height"] >= size["height"] - 1, box

    page.evaluate("window.__reloaded = true")
    home.theme_toggle.click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    expect(home.canvas_hero).to_have_attribute("data-sky-state", "running")
    expect(home.canvas_page).to_have_attribute("data-sky-state", "off")
    expect(home.canvas_page).to_be_hidden()
    assert page.evaluate("window.__reloaded") is True, "the theme switch reloaded the page"


def test_a_meteor_comes_after_the_first_2_5_seconds_and_then_rarely(page, klub_home):
    """AC-12: none before 2.4 s; four to seven in a minute."""
    prepare(page, scheme="dark", clock=True)
    home = KlubHome(page).open(wait="domcontentloaded")
    canvas = home.canvas_page
    assert home.meteors(canvas) == 0
    page.clock.run_for(2300)
    assert home.meteors(canvas) == 0, "a meteor flew before the 2.5 s minimum"
    page.clock.run_for(57_700)
    count = home.meteors(canvas)
    assert 4 <= count <= 7, f"{count} meteors in 60 s"


def test_a_hidden_tab_pauses_the_sky(page, klub_home):
    """AC-13: no frames and no new meteors while the tab is hidden; it resumes on return."""
    prepare(page, scheme="dark", clock=True)
    page.add_init_script(HIDE_DOCUMENT)
    home = KlubHome(page).open()
    expect(home.canvas_page).to_have_attribute("data-sky-state", "running")
    page.evaluate(
        "window.__fakeHidden = true; document.dispatchEvent(new Event('visibilitychange'))"
    )
    expect(home.canvas_page).to_have_attribute("data-sky-state", "paused")
    before = home.meteors(home.canvas_page)
    page.clock.run_for(30_000)
    assert home.meteors(home.canvas_page) == before
    page.evaluate(
        "window.__fakeHidden = false; document.dispatchEvent(new Event('visibilitychange'))"
    )
    expect(home.canvas_page).to_have_attribute("data-sky-state", "running")


def test_the_hero_sky_pauses_when_scrolled_out_of_view(page, klub_home):
    """AC-13: light theme, the hero is off-screen -> the hero canvas is paused, back -> running."""
    prepare(page, scheme="light")
    page.set_viewport_size(DESKTOP)
    home = KlubHome(page).open()
    expect(home.canvas_hero).to_have_attribute("data-sky-state", "running")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    expect(home.canvas_hero).to_have_attribute("data-sky-state", "paused")
    page.evaluate("window.scrollTo(0, 0)")
    expect(home.canvas_hero).to_have_attribute("data-sky-state", "running")


def test_reduced_motion_draws_one_still_frame(page, klub_home, scheme):
    """AC-14: static sky, no meteors, no ISS, a parked rover, frozen planets and Titan."""
    prepare(page, scheme=scheme, reduced=True, clock=True)
    home = KlubHome(page).open()
    canvas = home.canvas(scheme)
    expect(canvas).to_have_attribute("data-sky-state", "static")
    assert home.meteors(canvas) == 0
    assert canvas.evaluate(JS_CANVAS_HAS_PIXELS), "the still frame is empty: no stars drawn"
    expect(home.iss).to_be_hidden()
    assert page.locator(".rover").first.evaluate("e => getComputedStyle(e).animationName") == "none"

    planets = (
        "[...document.querySelectorAll('g[data-planet]')].map(g => g.getAttribute('transform'))"
    )
    titan = (
        "[...document.querySelectorAll('svg.scene circle')]"
        ".map(c => [c.getAttribute('cx'), c.getAttribute('cy')])"
    )
    before = (page.evaluate(planets), page.evaluate(titan))
    assert len(before[0]) == 5
    page.clock.run_for(60_000)
    assert home.meteors(canvas) == 0
    assert (page.evaluate(planets), page.evaluate(titan)) == before


def test_canvas_resolution_is_capped_at_double_density(browser, base_url, klub_home, scheme):
    """AC-15: at device pixel ratio 3 the canvas backing store stays within 2x its CSS size."""
    context = browser.new_context(device_scale_factor=3, base_url=base_url, color_scheme=scheme)
    try:
        page = context.new_page()
        home = KlubHome(page).open()
        canvas = home.canvas(scheme)
        expect(canvas).to_have_attribute("data-sky-state", "running")
        sizes = canvas.evaluate(
            "e => ({w: e.width, h: e.height, cw: e.clientWidth, ch: e.clientHeight})"
        )
        assert sizes["cw"] > 0 and sizes["ch"] > 0, sizes
        assert sizes["w"] <= 2 * sizes["cw"] and sizes["h"] <= 2 * sizes["ch"], sizes
    finally:
        context.close()


def test_no_skyline_silhouette_and_the_hero_sky_reaches_the_flat_bottom_edge(
    page, klub_home, events_blog_content, scheme
):
    """Owner decision 2026-12-13: the hero is a starry rectangle with an even bottom edge."""
    prepare(page, scheme=scheme)
    home = KlubHome(page).open()
    expect(home.hero).to_be_visible()
    expect(home.hero.locator("svg.skyline")).to_have_count(0)
    expect(page.locator("svg.skyline")).to_have_count(0)
    if scheme == "light":
        expect(home.canvas_hero).to_be_visible()
        canvas, hero = home.canvas_hero.bounding_box(), home.hero.bounding_box()
        assert canvas and hero
        gap = abs((canvas["y"] + canvas["height"]) - (hero["y"] + hero["height"]))
        assert gap <= 1, (canvas, hero)

    page.goto(f"/sr/dogadjaji/{events_blog_content.event_slug}/")
    expect(page.locator("main")).to_be_visible()
    expect(page.locator("svg.skyline")).to_have_count(0)
