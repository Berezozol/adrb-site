"""Home page after the critique of 2026-12-14 (docs/proposals/2026-12-14-home-critique-fixes.md).

AC-22 small text, AC-27/39 the first screen of 360 x 800, AC-35 the grouped menu, AC-36 the ISS
path, AC-38 the type scale, AC-40 axe, CSP and external requests. The clock is frozen
(``home_full``): Thursday 10 December 2026, 16:00 Belgrade.
"""

import re
from urllib.parse import urlsplit

import pytest
from conftest import COLLECTOR
from playwright.sync_api import expect

from pages.events_pages import NAV_GROUPS, NAV_ORDER
from pages.home_page import HomePage
from pages.klub_ziv import MOTION_KEY, KlubHome, tab_to

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
PHONE = {"width": 360, "height": 800}
DESKTOP = {"width": 1280, "height": 800}
TAP_TARGET = 44


def use(page, size, scheme="light") -> None:
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)


# --- AC-27, AC-39: the first screen of a phone --------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
def test_the_place_and_the_call_button_are_on_the_first_screen_of_360_x_800(
    page, home_full, lang, scheme
):
    """AC-27/AC-39: the type scale must not push the call button below the fold, in any language."""
    use(page, PHONE, scheme)
    page.goto(f"/{lang}/")
    place = page.locator("[data-venue=observatory]").get_by_test_id("visit-fact-place")
    expect(place).to_be_visible()
    expect(place).to_be_in_viewport(ratio=1)
    expect(page.get_by_test_id("visit-call")).to_be_in_viewport(ratio=1)
    # The place of the planetarium is hidden below 720 px (decision of 2026-12-14); the address
    # stays in "First time with us?".
    planetarium = page.locator("[data-venue=planetarium]").get_by_test_id("visit-fact-place")
    expect(planetarium).to_have_count(1)
    expect(planetarium).to_be_hidden()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]


def test_the_places_of_both_venues_show_on_a_wide_screen(page, home_full, planetarium_address):
    """AC-8 seen by a visitor: the observatory and the planetarium each name their address."""
    use(page, DESKTOP)
    page.goto("/sr/")
    observatory = page.locator("[data-venue=observatory]").get_by_test_id("visit-fact-place")
    planetarium = page.locator("[data-venue=planetarium]").get_by_test_id("visit-fact-place")
    expect(observatory).to_contain_text("Горњи град 16")
    expect(planetarium).to_be_visible()
    expect(planetarium).to_contain_text(planetarium_address["sr"])


# --- AC-22: small text -------------------------------------------------------------------------

SMALL_TEXT = [".credit", ".model-note", ".note", ".when-sub", "figcaption", ".rover-hint"]
JS_SMALL_TEXT = """(selectors) => {
  const main = document.querySelector('main');
  const shown = (el) => {
    const style = getComputedStyle(el);
    return el.getClientRects().length > 0 && style.visibility !== 'hidden'
      && style.display !== 'none';
  };
  const rows = [];
  for (const selector of selectors) {
    for (const el of main.querySelectorAll(selector)) {
      if (!shown(el)) continue;
      rows.push([selector, parseFloat(getComputedStyle(el).fontSize),
        el.textContent.trim().slice(0, 30)]);
    }
  }
  for (const selector of ['.orbit text', '.iss text']) {
    for (const el of main.querySelectorAll(selector)) {
      // Hidden labels are not read: the orbit labels are display: none below 720 px
      // (decision of 2026-12-15, home-polish-3 AC-5).
      if (getComputedStyle(el).display === 'none') continue;
      const matrix = el.getScreenCTM();
      if (!matrix) continue;
      rows.push([selector, parseFloat(getComputedStyle(el).fontSize) * matrix.a,
        el.textContent.trim().slice(0, 30)]);
    }
  }
  return rows;
}"""


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_small_text_of_the_home_page_is_at_least_14_px(page, home_full, size, scheme):
    """AC-22: captions and notes >= 14.4 px; the labels inside the SVG models >= 12 px on screen."""
    use(page, size, scheme)
    page.goto("/sr/")
    expect(page.get_by_test_id("mars-strip")).to_be_visible()
    rows = page.evaluate(JS_SMALL_TEXT, [*SMALL_TEXT, ".mars-freshness li"])
    selectors = {row[0] for row in rows}
    # Below 720 px the orbit labels and the ISS are hidden (decisions of 2026-12-15).
    expected = {".credit", ".model-note"} | (
        set() if size is PHONE else {".orbit text", ".iss text"}
    )
    assert expected <= selectors, selectors
    too_small = [
        row
        for row in rows
        if row[1] < (12 if row[0] in (".orbit text", ".iss text") else 14.4) - 0.05
    ]
    assert not too_small, too_small


# --- AC-38: the type scale ---------------------------------------------------------------------

JS_SCALE = """() => {
  const px = (el) => parseFloat(getComputedStyle(el).fontSize);
  const shown = (el) => el.getClientRects().length > 0
    && getComputedStyle(el).visibility !== 'hidden';
  const inMain = (tag) => [...document.querySelectorAll('main ' + tag)].filter(shown).map(px);
  return {
    h1: [...document.querySelectorAll('h1')].filter(shown).map(px),
    h2: inMain('h2'), h3: inMain('h3'), body: px(document.body),
  };
}"""


def test_the_type_scale_steps_by_at_least_1_25_at_390_px(page, home_full):
    """AC-38: h1 >= 1.25 x h2 >= 1.25^2 x h3, and no h3 smaller than the body text (18.4 px)."""
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto("/sr/")
    expect(page.get_by_test_id("home-sky-mars")).to_be_visible()
    sizes = page.evaluate(JS_SCALE)
    assert sizes["h1"] and sizes["h2"] and sizes["h3"], sizes
    assert sizes["body"] >= 18.35, sizes
    assert min(sizes["h1"]) >= 1.25 * max(sizes["h2"]) - 0.05, sizes
    assert min(sizes["h2"]) >= 1.25 * max(sizes["h3"]) - 0.05, sizes
    assert min(sizes["h3"]) >= 18.35, sizes


# --- AC-35: the menu with three groups ---------------------------------------------------------

GROUP_LABELS = {
    "sr": {"visit": "Посетите нас", "sky": "Небо и Марс", "society": "Друштво"},
    "en": {"visit": "Visit us", "sky": "Sky and Mars", "society": "The society"},
}


def collect_tab_order(page, first: str, count: int) -> list[str]:
    """``data-testid`` of ``first`` and of the next ``count - 1`` elements that take the focus."""
    tab_to(page, first)
    order = [first]
    for _ in range(count - 1):
        page.keyboard.press("Tab")
        order.append(page.evaluate("document.activeElement.dataset.testid"))
    return order


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_wide_menu_shows_all_eleven_links_in_three_groups_without_a_click(
    page, home_full, lang
):
    use(page, DESKTOP)
    page.goto(f"/{lang}/")
    desktop = page.get_by_test_id("nav-desktop")
    expect(desktop).to_be_visible()
    expect(desktop.locator("a")).to_have_count(11)
    for testid in NAV_ORDER:
        link = desktop.get_by_test_id(testid)
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET - 0.5, (testid, box)
    assert_groups(desktop, "nav-", lang)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= DESKTOP["width"]
    assert collect_tab_order(page, "nav-home", 11) == list(NAV_ORDER)


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_the_phone_menu_shows_three_labelled_groups_when_opened(page, home_full, lang):
    use(page, PHONE)
    page.goto(f"/{lang}/")
    menu = page.get_by_test_id("nav-mobile")
    expect(menu).to_be_visible()
    menu.locator("summary").click()
    expect(menu).to_have_attribute("open", "")
    assert_groups(menu, "nav-mobile-", lang)
    for testid in NAV_ORDER:
        link = menu.get_by_test_id(testid.replace("nav-", "nav-mobile-", 1))
        expect(link).to_be_visible()
        box = link.bounding_box()
        assert box is not None and box["height"] >= TAP_TARGET - 0.5, (testid, box)
    assert page.evaluate("document.scrollingElement.scrollWidth") <= PHONE["width"]
    mobile_order = [testid.replace("nav-", "nav-mobile-", 1) for testid in NAV_ORDER]
    assert collect_tab_order(page, "nav-mobile-home", 11) == mobile_order


def assert_groups(menu, prefix: str, lang: str) -> None:
    """Three ``li.nav-group`` after "home": a label that is not a link and a labelled list."""
    keys = list(NAV_GROUPS)
    groups = menu.locator("li.nav-group")
    expect(groups).to_have_count(3)
    for index, key in enumerate(keys):
        group = groups.nth(index)
        expect(group).to_have_attribute("data-testid", f"{prefix}group-{key}")
        label = group.locator(".nav-group-label")
        expect(label).to_be_visible()
        expect(label).to_have_text(GROUP_LABELS[lang][key])
        assert label.evaluate("el => el.tagName") != "A"
        expect(group.get_by_role("link")).to_have_count(len(NAV_GROUPS[key]))
        label_id = label.get_attribute("id")
        assert label_id, "the group label needs an id for aria-labelledby"
        expect(group.locator("ul")).to_have_attribute("aria-labelledby", label_id)


# --- AC-36: the ISS flies in the upper right of the hero, clear of the heading ------------------
# Round 2 (owner's decision of 2026-12-15): below 720 px the lane belongs to ``hero-eyebrow`` and
# the ISS is hidden; the path is checked on the wide screen only.

JS_ISS_PATH = """() => {
  const iss = document.querySelector('.iss');
  const title = document.getElementById('hero-title');
  const hero = document.querySelector('[data-testid="home-hero"]');
  const animations = document.getAnimations().filter(
    (a) => a.effect && a.effect.target && a.effect.target.closest
      && a.effect.target.closest('.iss, .iss-lane'));
  if (!animations.length) return {error: 'no animation on .iss'};
  const timing = animations[0].effect.getComputedTiming();
  const cycle = timing.duration;
  const heroBox = hero.getBoundingClientRect();
  const titleBox = title.getBoundingClientRect();
  const samples = [];
  for (let step = 0; step <= 50; step += 1) {
    for (const animation of animations) {
      animation.pause();
      animation.currentTime = timing.delay + cycle * step / 50;
    }
    let opacity = 1;
    for (let node = iss; node && node !== hero; node = node.parentElement) {
      opacity *= parseFloat(getComputedStyle(node).opacity);
    }
    const box = iss.getBoundingClientRect();
    samples.push({
      step, opacity,
      overlaps: box.left < titleBox.right && box.right > titleBox.left
        && box.top < titleBox.bottom && box.bottom > titleBox.top,
      centre: (box.left + box.width / 2 - heroBox.left) / heroBox.width,
    });
  }
  return {samples};
}"""


def test_the_iss_is_hidden_on_a_phone(page, home_full):
    """Round 2 (F1): the lane of the ISS gives way to the name of the society at 360 px."""
    use(page, PHONE)
    page.goto("/sr/")
    expect(KlubHome(page).iss).to_be_hidden()
    expect(page.get_by_test_id("hero-eyebrow")).to_be_visible()


def test_the_iss_stays_in_the_right_third_and_never_crosses_the_heading(page, home_full):
    use(page, DESKTOP)
    page.goto("/sr/")
    expect(KlubHome(page).iss).to_have_count(1)
    result = page.evaluate(JS_ISS_PATH)
    assert "error" not in result, result
    seen = [sample for sample in result["samples"] if sample["opacity"] > 0]
    assert seen, "the ISS is never visible"
    crossing = [s for s in seen if s["overlaps"]]
    assert not crossing, f"the ISS crosses the heading: {crossing}"
    left_behind = [s for s in seen if s["centre"] < 2 / 3]
    assert not left_behind, f"the ISS is outside the right third of the hero: {left_behind}"


# --- AC-40: axe, CSP, external requests --------------------------------------------------------


@pytest.mark.parametrize("motion", ["on", "off"])
@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("size", [PHONE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_the_home_page_has_no_wcag_csp_or_external_problems(
    page, base_url, home_full, assert_no_wcag_violations, size, lang, scheme, motion
):
    use(page, size, scheme)
    page.add_init_script(COLLECTOR)
    if motion == "off":
        page.add_init_script(f"localStorage.setItem('{MOTION_KEY}', 'off')")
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
    home = HomePage(page).open(lang)
    expect(KlubHome(page).moon).to_have_class(re.compile(r"\bis-live\b"))
    if motion == "off":
        expect(home.html).to_have_attribute("data-motion", "off")
    page.wait_for_load_state("networkidle")
    assert_no_wcag_violations()
    assert page.evaluate("window.__cspViolations") == []
    assert foreign == []
