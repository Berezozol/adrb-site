"""The "Moon phases" scale of /nebo/ and the next phases on the home page.

Spec docs/proposals/2026-12-15-demo-content.md, AC-23..AC-26 (and AC-21 as seen by a visitor).
The nights come from ``scenario_data.moon_month`` by ORM; the clock is frozen.
"""

import json
from datetime import date, datetime

import pytest
from conftest import COLLECTOR, _freeze_default_clock
from playwright.sync_api import expect
from scenario_data import moon_month as data

from pages.moon_month_page import STATE_RECORDER, MoonMonth

MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 800}
THEME_SETTER = "try { localStorage.setItem('adrb-theme', %s); } catch (e) {}"
MOTION_OFF = "try { localStorage.setItem('adrb-motion', 'off'); } catch (e) {}"
FIRST_QUARTER_NIGHT = date(2026, 12, 23)


@pytest.fixture
def moon_world(request, site_settings):
    _freeze_default_clock(request)
    data.seed_moon_nights()


@pytest.fixture
def scale(page, moon_world) -> MoonMonth:
    page.set_viewport_size(DESKTOP)
    return MoonMonth(page).open()


# --- AC-23: choosing a day -----------------------------------------------------------------------


def test_clicking_a_day_changes_the_big_moon(scale):
    scale.wait_interactive()
    first = data.START
    expect(scale.big).to_have_attribute("data-date", first.isoformat())
    expect(scale.day(first)).to_have_attribute("aria-pressed", "true")
    first_path = scale.day_path(first).get_attribute("d")
    assert first_path and first_path != data.FIRST_QUARTER_PATH

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.big).to_have_attribute("data-date", FIRST_QUARTER_NIGHT.isoformat())
    expect(scale.big_path).to_have_attribute("d", data.FIRST_QUARTER_PATH)
    expect(scale.day_path(FIRST_QUARTER_NIGHT)).to_have_attribute("d", data.FIRST_QUARTER_PATH)
    expect(scale.caption).to_contain_text("50")
    expect(scale.day(FIRST_QUARTER_NIGHT)).to_have_attribute("aria-pressed", "true")
    expect(scale.day(first)).to_have_attribute("aria-pressed", "false")
    expect(scale.page.locator("[data-testid='moon-day'][aria-pressed='true']")).to_have_count(1)


def test_the_caption_names_the_phase_of_the_chosen_day_in_english(page, moon_world):
    page.set_viewport_size(DESKTOP)
    scale = MoonMonth(page).open("en")
    scale.wait_interactive()

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.caption).to_contain_text("First quarter")
    expect(scale.caption).to_contain_text("50% lit")
    scale.day(date(2026, 12, 31)).click()
    expect(scale.caption).to_contain_text("Full Moon")
    expect(scale.caption).to_contain_text("100% lit")
    expect(scale.big).to_have_attribute("data-date", "2026-12-31")


def test_arrow_keys_home_and_end_move_the_choice(scale):
    scale.wait_interactive()
    dates = data.scale_dates()
    scale.day(dates[0]).focus()

    scale.page.keyboard.press("ArrowRight")
    expect(scale.big).to_have_attribute("data-date", dates[1].isoformat())
    expect(scale.day(dates[1])).to_be_focused()
    expect(scale.day(dates[1])).to_have_attribute("aria-pressed", "true")
    expect(scale.day(dates[0])).to_have_attribute("aria-pressed", "false")

    scale.page.keyboard.press("ArrowRight")
    scale.page.keyboard.press("ArrowLeft")
    expect(scale.big).to_have_attribute("data-date", dates[1].isoformat())

    scale.page.keyboard.press("End")
    expect(scale.big).to_have_attribute("data-date", dates[-1].isoformat())
    expect(scale.day(dates[-1])).to_be_focused()
    scale.page.keyboard.press("ArrowRight")  # no day after the last one
    expect(scale.big).to_have_attribute("data-date", dates[-1].isoformat())

    scale.page.keyboard.press("Home")
    expect(scale.big).to_have_attribute("data-date", dates[0].isoformat())
    expect(scale.day(dates[0])).to_be_focused()


def test_only_the_chosen_day_is_a_tab_stop(scale):
    scale.wait_interactive()
    dates = data.scale_dates()
    stops = scale.page.locator("button[data-testid='moon-day'][tabindex='0']")
    expect(stops).to_have_count(1)
    expect(stops).to_have_attribute("data-date", dates[0].isoformat())

    scale.day(dates[5]).click()

    expect(stops).to_have_count(1)
    expect(stops).to_have_attribute("data-date", dates[5].isoformat())
    expect(scale.page.locator("button[data-testid='moon-day'][tabindex='-1']")).to_have_count(29)


def test_the_main_phases_list_shows_four_phases_by_time(scale):
    expect(scale.phase_items).to_have_count(4)
    phases = [item.get_attribute("data-phase") for item in scale.phase_items.all()]
    assert phases == ["new_moon", "first_quarter", "full_moon", "last_quarter"]
    moments = [
        datetime.fromisoformat(item.locator("time").get_attribute("datetime"))
        for item in scale.phase_items.all()
    ]
    assert moments == [moment for _, moment in data.PRINCIPAL.values()]


# --- AC-24: the transition and the motion switch -------------------------------------------------


def test_with_motion_on_the_state_is_animating_then_idle(page, moon_world):
    page.set_viewport_size(DESKTOP)
    page.clock.install(time=datetime.now())
    page.add_init_script(STATE_RECORDER)
    scale = MoonMonth(page).open()
    scale.wait_interactive()
    expect(scale.block).to_have_attribute("data-moon-month-state", "idle")

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.block).to_have_attribute("data-moon-month-state", "animating")
    page.clock.run_for(800)
    expect(scale.block).to_have_attribute("data-moon-month-state", "idle")
    assert scale.recorded_states() == ["animating", "idle"]


def test_the_motion_button_makes_the_change_instant(page, moon_world):
    from pages.klub_ziv import MOTION_KEY

    page.set_viewport_size(DESKTOP)
    page.goto("/sr/")
    page.get_by_test_id("motion-toggle").click()
    assert page.evaluate(f"localStorage.getItem('{MOTION_KEY}')") == "off"
    page.add_init_script(STATE_RECORDER)
    scale = MoonMonth(page).open()
    expect(scale.html).to_have_attribute("data-motion", "off")
    scale.wait_interactive()

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.big).to_have_attribute("data-date", FIRST_QUARTER_NIGHT.isoformat())
    expect(scale.block).to_have_attribute("data-moon-month-state", "idle")
    assert "animating" not in scale.recorded_states()


def test_stored_motion_off_is_instant(page, moon_world):
    page.add_init_script(MOTION_OFF)
    page.add_init_script(STATE_RECORDER)
    scale = MoonMonth(page).open()
    expect(scale.html).to_have_attribute("data-motion", "off")
    scale.wait_interactive()

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.big_path).to_have_attribute("d", data.FIRST_QUARTER_PATH)
    expect(scale.block).to_have_attribute("data-moon-month-state", "idle")
    assert "animating" not in scale.recorded_states()


def test_reduced_motion_is_instant(page, moon_world):
    page.emulate_media(reduced_motion="reduce")
    page.add_init_script(STATE_RECORDER)
    scale = MoonMonth(page).open()
    scale.wait_interactive()

    scale.day(FIRST_QUARTER_NIGHT).click()

    expect(scale.big_path).to_have_attribute("d", data.FIRST_QUARTER_PATH)
    expect(scale.block).to_have_attribute("data-moon-month-state", "idle")
    assert "animating" not in scale.recorded_states()


# --- AC-25: without JavaScript -------------------------------------------------------------------


def test_without_javascript_the_scale_is_a_plain_list(browser, base_url, moon_world):
    context = browser.new_context(java_script_enabled=False, base_url=base_url)
    try:
        page = context.new_page()
        scale = MoonMonth(page).open()

        expect(scale.days).to_have_count(30)
        expect(page.locator("div[data-testid='moon-day']")).to_have_count(30)
        expect(scale.buttons).to_have_count(0)
        expect(scale.block.locator("button")).to_have_count(0)
        expect(scale.big).to_have_attribute("data-date", data.START.isoformat())
        dates = [day.get_attribute("data-date") for day in scale.days.all()]
        assert dates == [d.isoformat() for d in data.scale_dates()]
        for night in (data.START, FIRST_QUARTER_NIGHT):
            expect(scale.day(night).locator(".moon-day-date")).not_to_be_empty()
            expect(scale.day(night)).to_be_visible()
        expect(scale.day_path(FIRST_QUARTER_NIGHT)).to_have_attribute("d", data.FIRST_QUARTER_PATH)
        expect(scale.phase_items).to_have_count(4)
    finally:
        context.close()


# --- AC-26: 360 px, accessibility, CSP -----------------------------------------------------------


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("path", ["/sr/nebo/", "/sr/"], ids=["sky", "home"])
def test_mobile_page_does_not_scroll_sideways_and_is_accessible(
    page, moon_world, assert_no_serious_a11y_violations, path, theme
):
    page.set_viewport_size(MOBILE)
    page.add_init_script(THEME_SETTER % json.dumps(theme))
    page.add_init_script(COLLECTOR)
    page.goto(path)
    page.wait_for_load_state("networkidle")
    expect(page.locator("html")).to_have_attribute("data-theme", theme)

    assert page.evaluate("document.documentElement.scrollWidth") <= MOBILE["width"]
    if path == "/sr/nebo/":
        strip = MoonMonth(page).strip
        expect(strip).to_be_visible()
        sizes = strip.evaluate("e => [e.scrollWidth, e.clientWidth]")
        assert sizes[0] > sizes[1], f"the strip does not scroll inside itself: {sizes}"
    else:
        expect(page.get_by_test_id("moon-next-phases")).to_be_visible()
    assert_no_serious_a11y_violations()
    assert page.evaluate("window.__cspViolations") == []


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_chosen_day_state_is_accessible(
    page, moon_world, assert_no_serious_a11y_violations, theme
):
    page.set_viewport_size(DESKTOP)
    page.add_init_script(THEME_SETTER % json.dumps(theme))
    page.add_init_script(COLLECTOR)
    scale = MoonMonth(page).open()
    scale.wait_interactive()
    scale.day(FIRST_QUARTER_NIGHT).click()
    expect(scale.big).to_have_attribute("data-date", FIRST_QUARTER_NIGHT.isoformat())
    assert_no_serious_a11y_violations()
    assert page.evaluate("window.__cspViolations") == []


# --- AC-21 as a visitor sees it: the next phases on the home page ------------------------------


def test_home_lists_the_next_four_phases_and_links_to_the_scale(page, moon_world):
    page.set_viewport_size(DESKTOP)
    page.goto("/sr/")
    block = page.get_by_test_id("moon-next-phases")
    expect(block).to_be_visible()
    items = block.get_by_test_id("moon-next-phase")
    expect(items).to_have_count(4)
    assert [i.get_attribute("data-phase") for i in items.all()] == [
        "new_moon",
        "first_quarter",
        "full_moon",
        "last_quarter",
    ]
    moments = [
        datetime.fromisoformat(i.locator("time").get_attribute("datetime")) for i in items.all()
    ]
    assert moments == [moment for _, moment in data.PRINCIPAL.values()]

    link = page.get_by_test_id("moon-month-link")
    assert (link.get_attribute("href") or "").endswith("/sr/nebo/#moon-month")
    link.click()
    page.wait_for_url("**/sr/nebo/#moon-month")
    expect(page.get_by_test_id("moon-month")).to_be_in_viewport()


def test_home_has_no_next_phases_without_nights(page, site_settings, request):
    _freeze_default_clock(request)
    page.goto("/sr/")
    expect(page.get_by_test_id("home-hero")).to_be_visible()
    expect(page.get_by_test_id("moon-next-phases")).to_have_count(0)
