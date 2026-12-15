"""Home sections: first visit, membership, sky and Mars, the closing invitation.

Stage D3.2 (AC-16...AC-19) and the home critique of 2026-12-14
(docs/proposals/2026-12-14-home-critique-fixes.md: AC-6, AC-7, AC-9, AC-13, AC-14, AC-28).
"""

import re

import pytest
from design_checks import _JS_LIB, JS_SELF_RATIO, JS_TOKENS, MIN_TEXT_CONTRAST
from playwright.sync_api import expect

from pages.design_blocks import FirstVisitBlock
from pages.society_pages import HomeMembershipBlock

LANGS = ["sr", "sr-latn", "en"]
SCHEMES = ["light", "dark"]
MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
NEW_SECTIONS = ("home-first-visit", "home-membership")
# AC-6: the order of the sections in ``main``; the sky and Mars blocks sit inside ``home-sky-mars``.
SECTION_ORDER = [
    "home-hero",
    "home-first-visit",
    "forecast-verdict",
    "home-events",
    "home-sky-mars",
    "sky-tonight",
    "mars-strip",
    "home-posts",
    "home-membership",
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
def home_data(home_full):
    return home_full


@pytest.fixture
def one_public_telescope(home_sections):
    """The Dobsonian is not used at public observing evenings (``is_public`` is off)."""
    from apps.society.models import Telescope

    Telescope.objects.filter(name_en="Dobsonian 250").update(is_public=False)


# --- the content -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "texts"),
    [
        (
            "sr",
            {
                "titles": ["Проверите вече", "Дођите у Горњи град 16", "Погледајте кроз телескоп"],
                "address": "Горњи град 16",
                "observatory_note": "Долазите на време.",
                "telescope": "Рефрактор 102 (рефрактор)",
                "not_public": "Добсон 250",
                "telescopes_link": "Телескопи",
                "planetarium": "Планетаријум",
                "planetarium_note": "Груписане посете су по договору.",
                "membership": "Чланарина: 1400",
                "unit": "годишње",
                "member_note": "Укључује предавања.",
            },
        ),
        (
            "en",
            {
                "titles": [
                    "Check the evening",
                    "Come to Gornji Grad 16",
                    "Look through the telescope",
                ],
                "address": "Gornji Grad 16",
                "observatory_note": "Please come on time.",
                "telescope": "Refractor 102 (refractor)",
                "not_public": "Dobsonian 250",
                "telescopes_link": "Telescopes",
                "planetarium": "Planetarium",
                "planetarium_note": "Group visits by arrangement.",
                "membership": "Membership: 1400",
                "unit": "per year",
                "member_note": "Includes the lectures.",
            },
        ),
    ],
)
def test_the_new_sections_show_the_scenario_data(
    page, home_full, one_public_telescope, lang, texts
):
    """AC-13, AC-9, AC-28: three steps, public telescopes in step 3, the planetarium on its own."""
    page.goto(f"/{lang}/")
    first = FirstVisitBlock(page)
    expect(first.root).to_be_visible()
    expect(first.root.get_by_role("heading", level=2)).to_be_visible()
    expect(first.step).to_have_count(3)
    titles = [squash(step.locator("b").first.inner_text()) for step in first.step.all()]
    for title, expected in zip(titles, texts["titles"], strict=True):
        assert title.startswith(expected), (titles, texts["titles"])
    assert squash(first.step.nth(0).inner_text()).count(texts["observatory_note"]) == 1
    assert f"/{lang}/prognoza/" in (first.step.nth(0).locator("a").get_attribute("href") or "")
    expect(first.step.nth(1)).to_contain_text(texts["address"])
    # Round 2 (F2, owner's decision of 2026-12-15): step 2 names the place, not the time again.
    expect(first.step.nth(1)).not_to_contain_text("20:00")

    # Step 3: only the telescopes with ``is_public`` (the Dobsonian is not), the type in brackets.
    expect(first.telescopes).to_have_count(1)
    expect(first.telescopes).to_have_text(texts["telescope"])
    expect(first.step.nth(2)).not_to_contain_text(texts["not_public"])
    link = first.step.nth(2).get_by_role("link", name=texts["telescopes_link"])
    expect(link).to_have_attribute("href", f"/{lang}/teleskopi/")

    # The planetarium is a line of its own, outside the numbered steps.
    expect(first.steps.get_by_test_id("first-visit-planetarium")).to_have_count(0)
    expect(first.planetarium).to_be_visible()
    expect(first.planetarium).to_contain_text(texts["planetarium"])
    expect(first.planetarium).to_contain_text("10:00")
    expect(first.planetarium).to_contain_text(texts["planetarium_note"])

    membership = page.get_by_test_id("home-membership")
    expect(membership).to_be_visible()
    price = squash(page.get_by_test_id("membership-price").inner_text())
    assert price.startswith(texts["membership"]) and price.endswith(texts["unit"]), price
    expect(membership).to_contain_text(texts["member_note"])
    expect(page.get_by_test_id("membership-unconfirmed")).to_be_visible()
    # Stage E3 (AC-46): the ask button, the e-mail link and "All prices" are three links.
    expect(membership.get_by_role("link")).to_have_count(3)

    # The block of the telescopes is gone from the home page (AC-6).
    expect(page.get_by_test_id("home-telescopes")).to_have_count(0)
    expect(page.get_by_test_id("home-telescope")).to_have_count(0)


def test_the_planetarium_line_carries_its_address(page, home_sections, planetarium_address):
    """AC-9: the line carries the address of ``SiteSettings.planetarium_address``."""
    page.goto("/sr/")
    line = FirstVisitBlock(page).planetarium
    expect(line).to_contain_text(planetarium_address["sr"])
    page.goto("/en/")
    expect(FirstVisitBlock(page).planetarium).to_contain_text(planetarium_address["en"])


def test_without_planetarium_hours_the_line_is_not_drawn(page, home_sections):
    """AC-9: no hours of the planetarium, no line; the three steps stay."""
    from apps.society.models import OpeningHours

    OpeningHours.objects.filter(venue="planetarium").delete()
    page.goto("/sr/")
    block = FirstVisitBlock(page)
    expect(block.root).to_be_visible()
    expect(block.planetarium).to_have_count(0)
    expect(block.step).to_have_count(3)


def test_without_public_telescopes_there_are_two_steps(page, home_sections):
    """AC-13: nothing to look through (no ``is_public`` telescope) leaves two steps."""
    from apps.society.models import Telescope

    Telescope.objects.update(is_public=False)
    page.goto("/sr/")
    block = FirstVisitBlock(page)
    expect(block.step).to_have_count(2)
    expect(block.telescopes).to_have_count(0)


def test_sr_latn_sections_have_no_cyrillic(page, home_sections):
    page.goto("/sr-latn/")
    for testid in NEW_SECTIONS:
        section = page.get_by_test_id(testid)
        expect(section).to_be_visible()
        assert not re.search("[Ѐ-ӿ]", section.inner_text()), testid


def test_sections_follow_the_designed_order(page, home_data):
    """AC-6: hero, first visit, forecast, events, sky and Mars, posts, membership, invitation."""
    page.goto("/sr/")
    positions = [page.get_by_test_id(testid).evaluate(JS_TOP) for testid in SECTION_ORDER]
    assert positions == sorted(positions), dict(zip(SECTION_ORDER, positions, strict=True))
    assert page.get_by_test_id("site-footer").evaluate(JS_TOP) > max(positions)


def test_sky_and_mars_share_one_section_with_h3_headings(page, home_data):
    """AC-6: ``home-sky-mars`` has the h2 "Небо и Марс"; the two blocks inside have h3."""
    page.goto("/sr/")
    section = page.get_by_test_id("home-sky-mars")
    expect(section.get_by_role("heading", level=2)).to_have_count(1)
    expect(section.get_by_role("heading", level=2)).to_have_text("Небо и Марс")
    for testid in ("sky-tonight", "mars-strip"):
        block = section.get_by_test_id(testid)
        expect(block).to_have_count(1)
        expect(block.get_by_role("heading", level=3).first).to_be_visible()
        expect(block.get_by_role("heading", level=2)).to_have_count(0)
    page.goto("/en/")
    expect(page.get_by_test_id("home-sky-mars").get_by_role("heading", level=2)).to_have_text(
        "Sky and Mars"
    )


def test_the_membership_band_closes_the_page_without_the_invitation(page, home_data):
    """Round 2 (F2): ``next-visit`` is gone from the home; ``home-membership`` ends ``main``.

    Replaces the AC-7 of the round of 2026-12-14 (the invitation closed the page) after the
    owner's decision of 2026-12-15: the answer is already on the first screen.
    """
    page.goto("/sr/")
    expect(page.get_by_test_id("next-visit")).to_have_count(0)
    expect(page.get_by_test_id("home-membership")).to_be_visible()
    is_last = page.locator("main").evaluate(
        """main => {
          const last = main.lastElementChild;
          return last.matches('[data-testid="home-membership"]')
            || last.querySelector('[data-testid="home-membership"]') !== null;
        }"""
    )
    assert is_last, "home-membership is not the last section of main"


def test_sections_without_data_are_not_drawn(page, site_settings):
    page.goto("/sr/")
    for testid in NEW_SECTIONS:
        expect(page.get_by_test_id(testid)).to_have_count(0)
    expect(page.get_by_test_id("next-visit")).to_have_count(0)  # AC-7: no hours, no invitation


def test_membership_needs_a_membership_price(page, society_content):
    page.goto("/sr/")
    expect(page.get_by_test_id("home-membership")).to_have_count(0)
    expect(page.get_by_test_id("home-first-visit")).to_be_visible()
    expect(FirstVisitBlock(page).telescopes).not_to_have_count(0)


# --- the illustration (no photo frame), the ask button -----------------------------------------


def test_the_illustration_has_no_photo_frame_on_desktop(page, home_sections):
    """AC-14: no photo slot and no "photo" caption; the dome illustration stands without a frame."""
    page.set_viewport_size(DESKTOP)
    page.goto("/sr/")
    block = FirstVisitBlock(page)
    expect(block.old_photo_slot).to_have_count(0)
    expect(block.root).not_to_contain_text("Фотографија по одобрењу Друштва")
    expect(block.art).to_be_visible()
    scene = block.art.get_by_role(
        "img", name="Купола опсерваторије и телескоп који се окреће ка Сатурну"
    )
    expect(scene).to_be_visible()
    expect(scene).to_have_class(re.compile(r"\bscene\b"))
    expect(block.art.locator(".model-note")).to_have_text("Илустрација, није у размери.")
    expect(block.art.get_by_test_id("scope-aim")).to_be_attached()
    styles = block.art.evaluate(
        """el => {
          const s = getComputedStyle(el);
          return ['Top', 'Right', 'Bottom', 'Left'].map((side) => s['border' + side + 'Style']);
        }"""
    )
    assert "dashed" not in styles, styles


def test_the_illustration_is_hidden_and_out_of_the_a11y_tree_at_360(page, home_sections):
    page.set_viewport_size(MOBILE)
    page.goto("/sr/")
    block = FirstVisitBlock(page)
    expect(block.root).to_be_visible()
    expect(block.art).to_be_hidden()
    expect(block.art).to_have_css("display", "none")
    snapshot = block.root.aria_snapshot()
    assert "Купола" not in snapshot, snapshot


@pytest.mark.parametrize("size", [MOBILE, DESKTOP], ids=["mobile-360", "desktop-1280"])
@pytest.mark.parametrize("lang", LANGS)
def test_the_ask_button_leads_to_the_contact_page_and_is_at_least_44_px(
    page, home_sections, size, lang
):
    """Round 2 (F4): "Питајте нас о чланарини" links to the contact page, not to ``tel:``.

    Replaces AC-28 of the round of 2026-12-14 after the owner's decision of 2026-12-15.
    """
    page.set_viewport_size(size)
    page.goto(f"/{lang}/")
    ask = page.get_by_test_id("membership-ask")
    expect(ask).to_be_visible()
    href = ask.get_attribute("href") or ""
    assert href == f"/{lang}/kontakt/", href
    text = squash(ask.inner_text())
    expected = {
        "sr": "Питајте нас о чланарини",
        "sr-latn": "Pitajte nas o članarini",
        "en": "Ask us about membership",
    }[lang]
    assert text == expected, text  # the number is on the call button of the card, not here
    assert not re.search(r"\d", text), text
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
    # measured against that band above). The band stays plum in the dark theme (2026-12-14).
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


def test_the_call_button_is_on_the_first_screen_with_the_new_sections(page, home_data):
    """AC-39 (replaces the whole-card rule of AC-5): at 360 x 800 the call button is above the fold.

    The card grew with the address and the three-line "nearest" (decision of 2026-12-14); the
    button that answers "how do I get in touch" stays on the first screen. All languages and
    both themes: ``test_home_critique.py``.
    """
    page.set_viewport_size({"width": 360, "height": 800})
    page.goto("/sr/")
    expect(page.get_by_test_id("visit-call")).to_be_in_viewport(ratio=1)


@pytest.mark.parametrize("lang", LANGS)
def test_the_answer_card_offers_the_phone_the_way_and_the_calendar(page, home_data, lang):
    """Stage E2 (AC-33), AC-31: no link in the sub line; call, way, and a quiet calendar link."""
    page.goto(f"/{lang}/")
    answer = page.get_by_test_id("visit-answer")
    expect(answer.locator("p.sub")).to_be_visible()
    expect(answer.locator("p.sub").get_by_role("link")).to_have_count(0)
    call = page.get_by_test_id("visit-call")
    expect(call).to_have_attribute("href", "tel:+381113032133")
    assert "011 303-2133" in squash(call.inner_text())
    directions = page.get_by_test_id("visit-directions")
    expect(directions).to_have_attribute("href", f"/{lang}/kontakt/#directions")
    ics = page.get_by_test_id("visit-ics")
    expect(ics).to_have_attribute("href", f"/{lang}/posmatranje.ics")
    expect(ics).not_to_have_class(re.compile(r"\bbtn\b"))
    # exactly these three (no nearest link inside)
    expect(answer.get_by_role("link")).to_have_count(3)
