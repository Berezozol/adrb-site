"""Stage D3.2 home sections: first visit, membership, telescopes (AC-16...AC-19)."""

import re

import pytest
from design_checks import JS_SELF_RATIO, JS_TEXT_RATIOS, JS_TOKENS, MIN_TEXT_CONTRAST
from playwright.sync_api import expect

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
    expect(membership.get_by_role("link")).to_have_count(2)  # the ask button and "All prices"

    scopes = page.get_by_test_id("home-telescopes")
    expect(scopes).to_be_visible()
    names = [item.inner_text().strip() for item in page.get_by_test_id("home-telescope").all()]
    assert names == texts["telescopes"]
    expect(scopes.locator("a").first).to_have_attribute("href", f"/{lang}/teleskopi/")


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
    expect(slot).to_contain_text("Фотографија")
    expect(slot.locator("svg")).to_have_attribute("aria-hidden", "true")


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
    assert "011 303-2133" in text and "adrb@adrb.org" in text, text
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
    for testid in NEW_SECTIONS:
        rows = page.get_by_test_id(testid).evaluate(JS_TEXT_RATIOS)
        assert rows, testid
        weak = [row for row in rows if row[1] < MIN_TEXT_CONTRAST]
        assert not weak, (testid, weak)

    # The member panel sits on --surface-2 (its text was measured against it above).
    panel_bg = page.locator(".home-membership .member").evaluate(
        "el => getComputedStyle(el).backgroundColor"
    )
    tokens = page.evaluate(JS_TOKENS, ["--surface-2", "--bg", "--pri"])
    assert page.evaluate(JS_CANONICAL, panel_bg) == tokens["--surface-2"]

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
    """AC-5 after the new sections: the card (and its button) stay above the fold at 360."""
    page.set_viewport_size(MOBILE)
    page.goto("/sr/")
    box = page.get_by_test_id("visit-answer").bounding_box()
    assert box is not None and box["y"] + box["height"] <= MOBILE["height"], box
