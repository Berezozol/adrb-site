"""Stage D3.2 home sections: first visit, membership, telescopes (AC-16...AC-19)."""

import re

import pytest
from design_checks import _JS_LIB, JS_SELF_RATIO, JS_TOKENS, MIN_TEXT_CONTRAST
from playwright.sync_api import expect

from pages.society_pages import HomeMembershipBlock, HomeTelescopesBlock

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
NEW_SECTIONS = ("home-first-visit", "home-membership", "home-telescopes")
SECTION_ORDER = [
    "home-hero",
    "home-first-visit",
    "forecast-verdict",
    "home-events",
    "home-membership",
    "sky-tonight",
    "mars-strip",
    "home-posts",
    "home-telescopes",
]

JS_TOP = "el => el.getBoundingClientRect().top + scrollY"
JS_CANONICAL = (
    "(value) => { const c = document.createElement('canvas').getContext('2d');"
    " c.fillStyle = value; return c.fillStyle.toUpperCase(); }"
)


# Colour of a computed background as ``{hex, alpha}`` (alpha-aware: canvas would flatten it).
JS_BAND_COLOR = """(value) => {
  // "rgb(r, g, b)", "rgba(r, g, b, a)" or "color(srgb r g b / a)" (channels 0..1)
  const nums = value.match(/[\\d.]+/g).map(Number);
  const scale = value.startsWith('color(') ? 255 : 1;
  const [r, g, b] = nums.slice(0, 3).map((n) => Math.round(n * scale));
  const alpha = nums.length > 3 ? nums[3] : 1;
  const hex = '#' + [r, g, b].map((c) => c.toString(16).padStart(2, '0')).join('').toUpperCase();
  return {hex, alpha};
}"""

# Text contrast in the worst case: every translucent layer under the text, up to the first opaque
# one (the page background), is composited over a white pixel (a star), as in design/README.md.
JS_WORST_CASE_RATIOS = (
    "(root) => {"
    + _JS_LIB
    + """
  const over = (top, under) => ({
    r: top.r * top.a + under.r * (1 - top.a),
    g: top.g * top.a + under.g * (1 - top.a),
    b: top.b * top.a + under.b * (1 - top.a),
    a: 1,
  });
  const worstBackdrop = (el) => {
    const layers = [];
    let base = null;
    for (let node = el; node; node = node.parentElement) {
      const color = toRgb(getComputedStyle(node).backgroundColor);
      if (color.a === 0) continue;
      if (color.a === 1) { base = color; break; }
      layers.push(color);
    }
    if (layers.length) base = {r: 255, g: 255, b: 255, a: 1};
    base = base || toRgb(getComputedStyle(document.documentElement).backgroundColor);
    for (const layer of layers.reverse()) base = over(layer, base);
    return base;
  };
  const rows = [];
  for (const el of [root, ...root.querySelectorAll('*')]) {
    if (!ownText(el) || !visible(el)) continue;
    const bg = worstBackdrop(el);
    const fg = toRgb(getComputedStyle(el).color);
    const label = el.tagName.toLowerCase() + '.' + (el.className.baseVal ?? el.className)
      + ' "' + el.textContent.trim().slice(0, 30) + '"';
    rows.push([label, ratio(over(fg, bg), bg), hex(fg), hex(bg)]);
  }
  return rows;
}"""
)


def squash(text: str) -> str:
    """Collapse all whitespace, no-break spaces included."""
    return re.sub(r"\s+", " ", text).strip()


@pytest.fixture
def home_data(home_sections, events_blog_content, forecast_fresh, sky_nights, mars_fresh):
    return events_blog_content


# --- the content -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "texts"),
    [
        (
            "sr",
            {
                "address": "Горњи град 16",
                "observatory_note": "Долазите на време.",
                "planetarium_note": "Карте се купују на благајни.",
                "membership": "Чланарина: 1400",
                "unit": "годишње",
                "member_note": "Укључује предавања.",
                "telescopes": ["Рефрактор 102", "Добсон 250"],
                "photo_caption": "Фотографија по одобрењу Друштва",
            },
        ),
        (
            "en",
            {
                "address": "Gornji Grad 16",
                "observatory_note": "Please come on time.",
                "planetarium_note": "Tickets are sold at the desk.",
                "membership": "Membership: 1400",
                "unit": "per year",
                "member_note": "Includes the lectures.",
                "telescopes": ["Refractor 102", "Dobsonian 250"],
                "photo_caption": "Photo with the society's permission",
            },
        ),
    ],
)
def test_the_new_sections_show_the_scenario_data(page, home_sections, lang, texts):
    page.goto(f"/{lang}/")
    first = page.get_by_test_id("home-first-visit")
    expect(first).to_be_visible()
    expect(first.get_by_role("heading", level=2)).to_be_visible()
    steps = page.get_by_test_id("first-visit-step")
    expect(steps).to_have_count(3)
    assert squash(steps.nth(0).inner_text()).count(texts["observatory_note"]) == 1
    assert f"/{lang}/prognoza/" in (steps.nth(0).locator("a").get_attribute("href") or "")
    expect(steps.nth(1)).to_contain_text(texts["address"])
    expect(steps.nth(1)).to_contain_text("20:00")
    expect(steps.nth(2)).to_contain_text("10:00")
    expect(steps.nth(2)).to_contain_text(texts["planetarium_note"])

    membership = page.get_by_test_id("home-membership")
    expect(membership).to_be_visible()
    price = squash(page.get_by_test_id("membership-price").inner_text())
    assert price.startswith(texts["membership"]) and price.endswith(texts["unit"]), price
    expect(membership).to_contain_text(texts["member_note"])
    expect(page.get_by_test_id("membership-unconfirmed")).to_be_visible()
    # Stage E3 (AC-46): the ask button, the e-mail link and "All prices" are three links.
    expect(membership.get_by_role("link")).to_have_count(3)

    scopes = page.get_by_test_id("home-telescopes")
    expect(scopes).to_be_visible()
    names = [item.inner_text().strip() for item in page.get_by_test_id("home-telescope").all()]
    assert names == texts["telescopes"]
    expect(scopes.locator("a").first).to_have_attribute("href", f"/{lang}/teleskopi/")
    expect(page.get_by_test_id("first-visit-photo-slot")).to_contain_text(texts["photo_caption"])


@pytest.mark.parametrize("lang", LANGS)
def test_the_telescopes_stand_in_one_line_with_one_icon(page, home_sections, lang):
    """AC-45: ``p.scopes-line`` holds the names (spans) in the order of the telescopes page."""
    page.goto(f"/{lang}/")
    block = HomeTelescopesBlock(page)
    expect(block.line).to_have_count(1)
    expect(block.names).to_have_count(2)
    for name in block.names.all():
        assert name.evaluate("el => el.tagName") == "SPAN"
        expect(block.line.locator(name)).to_have_count(1)
    expect(block.icons).to_have_count(1)
    line = squash(block.line.inner_text())
    names = [squash(name.inner_text()) for name in block.names.all()]
    assert line == ", ".join(names), line
    # One line: the names do not wrap on a desktop screen.
    page.set_viewport_size(DESKTOP)
    box = block.line.bounding_box()
    assert box is not None and box["height"] < 60, box


def test_sr_latn_sections_have_no_cyrillic(page, home_sections):
    page.goto("/sr-latn/")
    for testid in NEW_SECTIONS:
        section = page.get_by_test_id(testid)
        expect(section).to_be_visible()
        assert not re.search("[Ѐ-ӿ]", section.inner_text()), testid


def test_sections_follow_the_designed_order(page, home_data):
    page.goto("/sr/")
    positions = [page.get_by_test_id(testid).evaluate(JS_TOP) for testid in SECTION_ORDER]
    assert positions == sorted(positions), dict(zip(SECTION_ORDER, positions, strict=True))
    assert page.get_by_test_id("site-footer").evaluate(JS_TOP) > max(positions)


def test_sections_without_data_are_not_drawn(page, site_settings):
    page.goto("/sr/")
    for testid in NEW_SECTIONS:
        expect(page.get_by_test_id(testid)).to_have_count(0)


def test_membership_needs_a_membership_price(page, society_content):
    page.goto("/sr/")
    expect(page.get_by_test_id("home-membership")).to_have_count(0)
    expect(page.get_by_test_id("home-first-visit")).to_be_visible()
    expect(page.get_by_test_id("home-telescopes")).to_be_visible()


# --- the photo frame, the ask button -----------------------------------------------------------


def test_the_photo_frame_is_visible_on_desktop(page, home_sections):
    page.set_viewport_size(DESKTOP)
    page.goto("/sr/")
    slot = page.get_by_test_id("first-visit-photo-slot")
    expect(slot).to_be_visible()
    # AC-64: no dash in the caption
    expect(slot.locator("figcaption")).to_have_text("Фотографија по одобрењу Друштва")
    # AC-21: the frame holds the dome-and-telescope scene, not a decorative placeholder
    scene = slot.get_by_role(
        "img", name="Купола опсерваторије и телескоп који се окреће ка Сатурну"
    )
    expect(scene).to_be_visible()
    expect(scene).to_have_class(re.compile(r"\bscene\b"))
    expect(slot.locator(".model-note")).to_have_text("Илустрација, није у размери.")
    expect(slot.get_by_test_id("scope-aim")).to_be_attached()


def test_the_photo_frame_is_hidden_and_out_of_the_a11y_tree_at_360(page, home_sections):
    page.set_viewport_size(MOBILE)
    page.goto("/sr/")
    expect(page.get_by_test_id("home-first-visit")).to_be_visible()
    slot = page.get_by_test_id("first-visit-photo-slot")
    expect(slot).to_be_hidden()
    expect(slot).to_have_css("display", "none")
    snapshot = page.get_by_test_id("home-first-visit").aria_snapshot()
    assert "Фотографија" not in snapshot, snapshot


@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
@pytest.mark.parametrize("lang", LANGS)
def test_the_ask_button_is_a_phone_link_of_at_least_44_px(page, home_sections, size, lang):
    page.set_viewport_size(size)
    page.goto(f"/{lang}/")
    ask = page.get_by_test_id("membership-ask")
    expect(ask).to_be_visible()
    href = ask.get_attribute("href") or ""
    assert href.startswith("tel:") and href.endswith("113032133"), href
    text = squash(ask.inner_text())
    expected = {"sr": "Питајте нас", "sr-latn": "Pitajte nas", "en": "Ask us"}[lang]
    assert text == f"{expected}: 011 303-2133", text  # AC-46: the e-mail is a link of its own
    assert "@" not in text
    email = HomeMembershipBlock(page).email
    expect(email).to_be_visible()
    expect(email).to_have_attribute("href", "mailto:adrb@adrb.org")
    write = {"sr": "Пишите нам", "sr-latn": "Pišite nam", "en": "Write to us"}[lang]
    assert squash(email.inner_text()) == f"{write}: adrb@adrb.org", email.inner_text()
    box_email = email.bounding_box()
    assert box_email is not None and box_email["height"] >= 43.5, box_email
    box = ask.bounding_box()
    assert box is not None and box["height"] >= 43.5, box
    assert box["x"] >= 0 and box["x"] + box["width"] <= size["width"], box


# --- AC-19: contrast, scroll, axe, first screen ------------------------------------------------


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
def test_new_sections_keep_the_contrast(page, home_sections, scheme, size):
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)
    page.goto("/sr/")
    # Worst case (AC-28): translucent panels over the sky are measured over a pure white pixel.
    for testid in NEW_SECTIONS:
        rows = page.get_by_test_id(testid).evaluate(JS_WORST_CASE_RATIOS)
        assert rows, testid
        weak = [row for row in rows if row[1] < MIN_TEXT_CONTRAST]
        assert not weak, (testid, weak)

    # Design pass: the member panel is transparent; it sits on the --hero band (its text was
    # measured against that band above).
    panel_bg = page.locator(".home-membership .member").evaluate(
        "el => getComputedStyle(el).backgroundColor"
    )
    band_bg = page.get_by_test_id("home-membership").evaluate(
        "el => getComputedStyle(el).backgroundColor"
    )
    tokens = page.evaluate(JS_TOKENS, ["--hero", "--bg", "--pri"])
    assert panel_bg == "rgba(0, 0, 0, 0)", panel_bg
    # design/README.md "Небо, модели и движение": band-hero is --hero at 92 % over the dark sky,
    # opaque in the light theme.
    band = page.evaluate(JS_BAND_COLOR, band_bg)
    assert band["hex"] == tokens["--hero"], band
    assert band["alpha"] == pytest.approx(0.92 if scheme == "dark" else 1.0, abs=0.005), band

    # The step number is a ::before pill: --bg text on --pri.
    number = page.get_by_test_id("first-visit-step").first.evaluate(
        "el => { const s = getComputedStyle(el, '::before'); return [s.color, s.backgroundColor]; }"
    )
    assert [page.evaluate(JS_CANONICAL, value) for value in number] == [
        tokens["--bg"],
        tokens["--pri"],
    ]

    ratio, _fg, _bg = page.get_by_test_id("membership-ask").evaluate(JS_SELF_RATIO)
    assert ratio >= MIN_TEXT_CONTRAST, ratio


@pytest.mark.parametrize("lang", LANGS)
def test_home_with_the_new_sections_does_not_scroll_at_360(page, home_data, lang):
    page.set_viewport_size(MOBILE)
    page.goto(f"/{lang}/")
    for testid in NEW_SECTIONS:
        expect(page.get_by_test_id(testid)).to_be_visible()
    assert page.evaluate("document.scrollingElement.scrollWidth") <= MOBILE["width"]


@pytest.mark.parametrize("scheme", SCHEMES)
@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
@pytest.mark.parametrize("lang", LANGS)
def test_home_with_the_new_sections_has_no_serious_a11y_violations(
    page, home_data, assert_no_serious_a11y_violations, lang, size, scheme
):
    page.set_viewport_size(size)
    page.emulate_media(color_scheme=scheme)
    page.goto(f"/{lang}/")
    for testid in NEW_SECTIONS:
        expect(page.get_by_test_id(testid)).to_be_visible()
    assert_no_serious_a11y_violations()


def test_the_answer_card_is_still_on_the_first_screen_with_the_new_sections(page, home_data):
    """AC-5 after the new sections: the card (and its two buttons) stay above the fold at 360."""
    page.set_viewport_size(MOBILE)
    page.goto("/sr/")
    box = page.get_by_test_id("visit-answer").bounding_box()
    assert box is not None and box["y"] + box["height"] <= MOBILE["height"], box
    for testid in ("visit-call", "visit-directions"):
        expect(page.get_by_test_id(testid)).to_be_in_viewport()


@pytest.mark.parametrize("lang", LANGS)
def test_the_answer_card_offers_the_phone_and_the_way(page, home_data, lang):
    """Stage E2 (AC-33): the sub line has no link; a call button and a way button follow."""
    page.goto(f"/{lang}/")
    answer = page.get_by_test_id("visit-answer")
    expect(answer.locator("p.sub")).to_be_visible()
    expect(answer.locator("p.sub").get_by_role("link")).to_have_count(0)
    call = page.get_by_test_id("visit-call")
    expect(call).to_have_attribute("href", "tel:+381113032133")
    assert "011 303-2133" in squash(call.inner_text())
    directions = page.get_by_test_id("visit-directions")
    expect(directions).to_have_attribute("href", f"/{lang}/kontakt/#directions")
    expect(answer.get_by_role("link")).to_have_count(
        2
    )  # exactly these two (no nearest link inside)
