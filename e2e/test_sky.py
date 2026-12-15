"""Scenarios 9 and 10: "Sky over Belgrade tonight" and the Moon note of the forecast.

Rows come from the ORM (``scenario_data/sky.py``, the set N1 shifted to the date of the night).
The fixtures freeze the clock at ``DEFAULT_MOMENT``: ``D0`` is the tonight of that moment, and
every expected clock label is derived with
``zoneinfo`` from the stored UTC moments.
"""

import re
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect
from scenario_data.sky import (
    EVENING_KINDS,
    INVISIBLE_ORDER,
    MORNING_KINDS,
    SKY_FIRST_NIGHT,
    VISIBLE_ORDER,
    event_moment,
    iso_utc,
    last_selectable_night,
    planet_best_time,
    time_label,
    tonight_date,
)

from pages.forecast_pages import CLEAR_NIGHT, OVERCAST_NIGHT, ForecastPage, HomeForecastPage
from pages.sky_pages import SKY_NAV_TESTIDS, HomeSkyPage, SkyPage


def assert_night_data(sky: SkyPage, night, *, lang: str = "sr") -> None:
    """The set N1 on the page: 8 Sun events, three Moon events, five planets in order."""
    sky.open_twilight()
    expect(sky.events).to_have_count(8)
    for kind in (*EVENING_KINDS, *MORNING_KINDS):
        row = sky.event(kind)
        expect(row).to_have_count(1)
        expect(row).to_have_attribute("data-time", iso_utc(event_moment(night, kind)))
        expect(row).to_contain_text(time_label(event_moment(night, kind)))
    assert sky.planet_order() == [(body, True) for body in VISIBLE_ORDER] + [
        (body, False) for body in INVISIBLE_ORDER
    ]


# --- scenario 9: from the home block to the sky page -------------------------------------------


def test_home_block_leads_to_the_sky_page_with_tonights_data(page, sky_nights):
    home = HomeSkyPage(page).open("sr")
    expect(home.block).to_be_visible()
    expect(home.moon).to_contain_text("Растући Месец")
    expect(home.moon).to_contain_text("78%")
    expect(home.planets).to_have_text("Венера, Сатурн, Јупитер")
    dusk = event_moment(sky_nights.tonight, "astronomical_dusk")
    expect(home.darkness).to_have_text(time_label(dusk))
    expect(page.locator("#soon")).to_have_count(0)

    sky = home.open_sky_page()
    assert urlsplit(page.url).path == "/sr/nebo/"
    expect(sky.heading).to_have_text("Небо изнад Београда вечерас")
    assert sky.shown_date() == sky_nights.tonight.isoformat()
    expect(sky.tonight_badge).to_be_visible()
    expect(sky.past_badge).to_have_count(0)
    expect(sky.tonight_link).to_have_count(0)
    assert_night_data(sky, sky_nights.tonight)


@pytest.mark.parametrize("lang", ["sr", "sr-latn", "en"])
def test_chosen_night_shows_its_date_once_and_not_in_the_heading(page, sky_nights, lang):
    """AC-13: the date is not in the h1; ``sky-date-label`` is the only place it is shown."""
    sky = SkyPage(page).open_night(lang, sky_nights.next_night)
    expect(sky.date_label).to_have_count(1)
    label = sky.date_label.inner_text().strip()
    assert label
    heading = sky.heading.inner_text()
    assert label not in heading
    assert str(sky_nights.next_night.year) not in heading
    assert not re.search(r"\d", heading), heading
    assert sky.visible_text().count(label) == 1, label


def test_sky_page_shows_the_moon_and_the_planets_of_tonight(page, sky_nights):
    sky = SkyPage(page).open("sr")
    night = sky_nights.tonight
    expect(sky.moon_phase).to_have_text("Растући Месец")
    expect(sky.moon_phase).to_have_attribute("data-phase", "waxing_gibbous")
    expect(sky.moon_illumination).to_have_text("78%")
    expect(sky.moon_illumination).to_have_attribute("data-value", "78")
    expect(sky.moon_phase_at).to_have_count(0)  # no principal phase this night
    expect(sky.moon_events).to_have_count(3)
    rise = sky.moon_event("moonrise")
    expect(rise).to_contain_text(time_label(event_moment(night, "moonrise")))
    set_ = sky.moon_event("moonset")
    expect(set_).to_contain_text(time_label(event_moment(night, "moonset")))
    expect(set_).to_contain_text("(сутрадан)")  # the Moon sets after midnight
    expect(sky.moon_event("moon_transit")).to_contain_text(
        time_label(event_moment(night, "moon_transit"))
    )

    venus = sky.planet("venus")
    expect(venus.root).to_have_attribute("data-visible", "true")
    expect(venus.root).to_have_attribute("data-direction", "SW")
    expect(venus.direction).to_have_text("југозапад")
    expect(venus.altitude).to_contain_text("18°")
    expect(venus.altitude).to_contain_text(time_label(planet_best_time(night, "venus")))
    expect(sky.planet("jupiter").direction).to_have_text("југ")
    for body in INVISIBLE_ORDER:
        expect(sky.planet(body).root).to_have_attribute("data-visible", "false")
        expect(sky.planet(body).altitude).to_have_count(0)  # a name only, no numbers
    expect(sky.note).to_be_visible()
    expect(sky.source_link).to_have_attribute("href", "https://rhodesmill.org/skyfield/")


def test_choosing_a_date_with_the_form_shows_that_night(page, sky_nights):
    sky = SkyPage(page).open("sr")
    sky.choose_date(sky_nights.next_night)
    query = parse_qs(urlsplit(page.url).query)
    assert query == {"datum": [sky_nights.next_night.isoformat()]}
    assert sky.shown_date() == sky_nights.next_night.isoformat()
    expect(sky.heading).to_have_text("Небо изнад Београда")  # not "tonight" any more, no date
    expect(sky.tonight_badge).to_have_count(0)
    expect(sky.tonight_link).to_be_visible()
    assert_night_data(sky, sky_nights.next_night)


def test_next_night_links_walk_to_an_empty_night(page, sky_nights):
    sky = SkyPage(page).open_night("sr", sky_nights.next_night)
    expect(sky.prev_link).to_have_attribute("href", f"?datum={sky_nights.tonight.isoformat()}")
    sky.follow(sky.next_link)
    assert sky.shown_date() == sky_nights.after_next.isoformat()
    assert_night_data(sky, sky_nights.after_next)

    sky.follow(sky.next_link)  # D0 + 3 has no row: the page does not calculate anything
    assert sky.shown_date() == sky_nights.empty.isoformat()
    expect(sky.empty).to_be_visible()
    expect(sky.empty).to_contain_text("Подаци о небу за овај датум тренутно нису доступни.")
    expect(sky.date_form).to_be_visible()  # the form and the neighbours stay
    expect(sky.prev_link).to_be_visible()
    expect(sky.next_link).to_be_visible()
    expect(sky.tonight_link).to_be_visible()
    expect(sky.events).to_have_count(0)
    expect(sky.planets).to_have_count(0)

    sky.follow(sky.tonight_link)  # back to tonight
    assert urlsplit(page.url).path == "/sr/nebo/"
    assert sky.shown_date() == sky_nights.tonight.isoformat()
    expect(sky.tonight_badge).to_be_visible()


def test_a_past_night_shows_its_data_and_the_previous_one_is_empty(page, sky_nights):
    sky = SkyPage(page).open_night("sr", sky_nights.past)
    assert sky.shown_date() == sky_nights.past.isoformat()
    expect(sky.past_badge).to_be_visible()
    expect(sky.past_note).to_be_visible()
    expect(sky.tonight_badge).to_have_count(0)
    expect(sky.tonight_link).to_be_visible()
    assert_night_data(sky, sky_nights.past)

    sky.follow(sky.prev_link)
    assert sky.shown_date() == sky_nights.past_empty.isoformat()
    expect(sky.empty).to_be_visible()
    expect(sky.past_badge).to_be_visible()
    expect(sky.date_form).to_be_visible()


def test_date_input_bounds_follow_the_selectable_range(page, sky_nights):
    sky = SkyPage(page).open("sr")
    expect(sky.date_input).to_have_attribute("min", SKY_FIRST_NIGHT.isoformat())
    expect(sky.date_input).to_have_attribute(
        "max", last_selectable_night(sky_nights.tonight).isoformat()
    )
    expect(sky.date_input).to_have_value(sky_nights.tonight.isoformat())


def test_the_first_night_has_no_previous_link_and_the_last_has_no_next(page, sky_nights):
    sky = SkyPage(page).open_night("sr", SKY_FIRST_NIGHT)
    expect(sky.prev_link).to_have_count(0)
    expect(sky.next_link).to_be_visible()
    last = last_selectable_night(sky_nights.tonight)
    sky.open_night("sr", last)
    assert sky.shown_date() == last.isoformat()
    expect(sky.next_link).to_have_count(0)
    expect(sky.prev_link).to_be_visible()


@pytest.mark.parametrize(
    "raw",
    [
        "garbage",
        "2026-02-30",
        "2024-12-31",
        "<script>alert(1)</script>",
        "2026-12-10T00",
        "x" * 1000,
    ],
    ids=["text", "no-such-day", "before-first-night", "markup", "time-suffix", "long"],
)
def test_an_invalid_date_shows_tonight_and_a_notice(page, sky_nights, raw):
    sky = SkyPage(page).open_night("sr", raw)
    expect(sky.invalid).to_be_visible()
    expect(sky.invalid).to_contain_text("Изабрани датум није доступан")
    expect(sky.invalid).to_contain_text("1. јануар 2025")
    assert sky.shown_date() == sky_nights.tonight.isoformat()
    expect(sky.tonight_badge).to_be_visible()
    html = page.content()
    assert "alert(1)" not in html
    assert raw[:30] not in html
    assert "<script>alert" not in html


def test_a_valid_date_shows_no_notice(page, sky_nights):
    sky = SkyPage(page).open_night("sr", sky_nights.next_night)
    expect(sky.invalid).to_have_count(0)


def test_sky_page_in_english(page, sky_nights):
    sky = SkyPage(page).open("en")
    expect(sky.heading).to_have_text("Sky over Belgrade tonight")
    expect(sky.moon_phase).to_have_text("Waxing gibbous")
    expect(sky.planet("venus").direction).to_have_text("south-west")
    expect(sky.planet("venus").altitude).to_contain_text("18° at")
    sky.open_twilight()
    expect(sky.event("sunset")).to_contain_text("Sunset")
    expect(sky.moon_event("moonset")).to_contain_text("(next day)")
    assert sky.html_lang() == "en"
    sky.choose_date(sky_nights.next_night)
    assert urlsplit(page.url).path == "/en/nebo/"
    expect(sky.heading).to_have_text("Sky over Belgrade")


def test_sky_page_in_serbian_latin_has_no_cyrillic_in_the_data(page, sky_nights):
    sky = SkyPage(page).open("sr-latn")
    expect(sky.moon_phase).to_have_text("Rastući Mesec")
    expect(sky.planet("venus").direction).to_have_text("jugozapad")
    assert not re.search("[А-Яа-я]", sky.visible_text())


def test_sky_page_language_switch_stays_on_the_sky_page(page, sky_nights):
    sky = SkyPage(page).open_night("sr", sky_nights.next_night)
    page.get_by_test_id("language-switcher").get_by_test_id("lang-en").click()
    page.wait_for_url(re.compile(r"/en/nebo/"))
    expect(sky.root).to_be_visible()
    expect(sky.moon_phase).to_have_text("Waxing gibbous")


def test_empty_database_shows_the_empty_block_on_home_and_page(page, site_settings):
    home = HomeSkyPage(page).open("sr")
    expect(home.empty).to_be_visible()
    expect(home.link).to_be_visible()
    expect(home.moon).to_have_count(0)
    sky = home.open_sky_page()
    expect(sky.empty).to_be_visible()
    expect(sky.date_form).to_be_visible()
    expect(sky.invalid).to_have_count(0)


def test_menu_has_eleven_items_with_sky_third(page, sky_nights):
    page.set_viewport_size({"width": 1280, "height": 800})
    sky = SkyPage(page).open("sr")
    items = sky.nav_desktop.locator("a[data-testid^='nav-']").evaluate_all(
        "nodes => nodes.map(n => n.dataset.testid)"
    )
    assert items == list(SKY_NAV_TESTIDS)
    assert len(items) == 11
    expect(sky.nav_link("nav-sky")).to_have_attribute("aria-current", "page")
    expect(sky.nav_desktop.locator("[aria-current='page']")).to_have_count(1)
    expect(sky.nav_link("nav-sky")).to_have_text("Небо")
    sky.open_night("sr", sky_nights.next_night)  # a query does not change the current item
    expect(sky.nav_link("nav-sky")).to_have_attribute("aria-current", "page")


def test_browser_makes_no_requests_outside_the_live_server(page, base_url, sky_nights):
    """The sky is read from the database: no sky/ephemeris host, no fonts, no map tiles."""
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    home = HomeSkyPage(page).open("sr")
    expect(home.block).to_be_visible()
    sky = home.open_sky_page()
    sky.choose_date(sky_nights.next_night)
    page.wait_for_load_state("networkidle")
    assert foreign == []


# --- scenario 10: the Moon and the darkness in the forecast ------------------------------------


def friday_and_saturday(forecast):
    days = forecast.days_by_position()
    assert set(days) == {CLEAR_NIGHT, OVERCAST_NIGHT, 2}  # the third night is half cloudy
    return days[CLEAR_NIGHT], days[OVERCAST_NIGHT]


def test_the_home_block_has_the_darkness_line_and_no_moon_note_on_a_no_go_evening(
    page, forecast_with_moon
):
    """The home block shows Friday (overcast, "no go") and Saturday: the darkness line is there,
    the Moon note is not (the visit is cancelled for the clouds)."""
    home = HomeForecastPage(page).open("sr")
    friday = home.days_by_position(expected=2)[0]
    assert friday.verdict == "no_go"
    dusk = event_moment(friday.date, "astronomical_dusk")
    expect(friday.root.get_by_test_id("forecast-darkness")).to_contain_text(
        f"Потпуни мрак од {time_label(dusk)}"
    )
    expect(friday.root.get_by_test_id("verdict-moon")).to_have_count(0)


@pytest.mark.parametrize("page_class", [ForecastPage], ids=["page"])
def test_forecast_marks_the_moon_and_the_darkness_without_changing_the_verdict(
    page, forecast_with_moon, page_class
):
    forecast = page_class(page).open("sr")
    friday, saturday = friday_and_saturday(forecast)

    note = friday.root.get_by_test_id("verdict-moon")
    expect(note).to_have_attribute("data-moon", "moon_bright")
    expect(note).to_contain_text("Месец је на небу у време посматрања")
    expect(note).to_contain_text("80%")
    assert friday.verdict == "go"  # the note is context: the verdict stays (variant A)
    expect(friday.reason("clear")).to_be_visible()
    expect(friday.reasons).to_have_count(1)  # and the note is not one of the reasons

    dusk = event_moment(friday.date, "astronomical_dusk")
    expect(friday.root.get_by_test_id("forecast-darkness")).to_contain_text(
        f"Потпуни мрак од {time_label(dusk)}"
    )

    # Saturday is "no go": no note about the Moon (the visit is cancelled for the clouds).
    assert saturday.verdict == "no_go"
    expect(saturday.root.get_by_test_id("verdict-moon")).to_have_count(0)


def test_forecast_page_in_english_has_the_moon_note_text(page, forecast_with_moon):
    forecast = ForecastPage(page).open("en")
    friday, _ = friday_and_saturday(forecast)
    note = friday.root.get_by_test_id("verdict-moon")
    expect(note).to_have_attribute("data-moon", "moon_bright")
    expect(note).to_contain_text("The Moon is up during observing (80% lit)")
    expect(friday.root.get_by_test_id("forecast-darkness")).to_contain_text("Full darkness from")


def test_forecast_without_sky_rows_has_no_moon_note_and_no_darkness(page, forecast_fresh):
    forecast = ForecastPage(page).open("sr")
    friday, saturday = friday_and_saturday(forecast)
    for day in (friday, saturday):
        expect(day.root.get_by_test_id("verdict-moon")).to_have_count(0)
        expect(day.root.get_by_test_id("forecast-darkness")).to_have_count(0)
    assert friday.verdict == "go"


def test_tonight_date_matches_the_site_default(page, sky_nights):
    """Guards the helper the other tests rely on (the rollover at 06:00 Belgrade)."""
    assert tonight_date() == sky_nights.tonight
    assert sky_nights.next_night - sky_nights.tonight == timedelta(days=1)
    sky = SkyPage(page).open("sr")
    assert sky.shown_date() == sky_nights.tonight.isoformat()


# --- "(next day)" is part of the time ----------------------------------------------------------


def _squash(text: str) -> str:
    """Collapse every kind of whitespace (the site uses no-break spaces here)."""
    return re.sub(r"\s+", " ", text).strip()


@pytest.fixture
def night_with_a_phase_after_midnight(sky_nights):
    """A night whose principal Moon phase falls after midnight (02:36 UTC the next day)."""
    from datetime import UTC, datetime, time, timedelta

    from scenario_data.sky import make_night

    day = sky_nights.tonight + timedelta(days=10)
    moment = datetime.combine(day + timedelta(days=1), time(2, 36), tzinfo=UTC)
    make_night(day, moon_phase="full_moon", moon_phase_at=moment)
    return day, moment


@pytest.mark.parametrize(
    ("lang", "suffix"), [("sr", "(сутрадан)"), ("sr-latn", "(sutradan)"), ("en", "(next day)")]
)
def test_next_day_suffix_stays_inside_the_time_element(
    page, night_with_a_phase_after_midnight, lang, suffix
):
    """AC-13: the suffix is in ``<time>`` in the event table, right after the time in phrases."""
    day, phase_moment = night_with_a_phase_after_midnight
    sky = SkyPage(page).open_night(lang, day)
    sky.open_twilight()

    # Moon rows: after midnight the suffix is inside <time>; before it there is none. The Sun's
    # morning rows sit under the "morning" heading and carry no suffix (design/README.md).
    for kind in MORNING_KINDS:
        assert suffix not in sky.event(kind).inner_text()
    stamp = _squash(sky.moon_event("moonset").locator("time").inner_text())
    assert stamp == f"{time_label(event_moment(day, 'moonset'))} {suffix}", stamp
    for kind in EVENING_KINDS:
        assert suffix not in sky.event(kind).inner_text()
    assert suffix not in sky.moon_event("moonrise").inner_text()

    # Phase of the Moon: the suffix follows the time inside the phrase.
    phase_text = _squash(sky.moon_phase_at.inner_text())
    assert phase_text.endswith(f"{time_label(phase_moment)} {suffix}"), phase_text

    # Culmination of a planet that peaks after midnight (Jupiter); Venus peaks in the evening.
    jupiter = _squash(sky.planet("jupiter").altitude.inner_text())
    assert jupiter.endswith(f"{time_label(planet_best_time(day, 'jupiter'))} {suffix}"), jupiter
    assert "64°" in jupiter
    assert suffix not in sky.planet("venus").altitude.inner_text()
