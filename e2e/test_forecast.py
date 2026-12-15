"""Scenarios 1 and 6: the observing forecast on the home page and on its own page.

The data comes from the ORM fixtures ``forecast_fresh`` / ``forecast_stale`` / ``forecast_state``.
Most tests do not freeze time: they do not compute which nights the site shows, they read the
cards by position. The tests of the "not yet" / "unavailable" lines and of the answer card of the
home page freeze the clock (``frozen_forecast``, moments of ``scenario_data/forecast_moments.py``).
"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect
from scenario_data.forecast_moments import FRIDAY, SATURDAY, SUNDAY, T1, T3, T4

from apps.sky.sources import OPEN_METEO_LICENSE_URL
from pages.forecast_pages import (
    CLEAR_NIGHT,
    OPEN_METEO_URL,
    OVERCAST_NIGHT,
    SEVENTIMER_URL,
    ForecastPage,
    HomeForecastPage,
)

LATIN_LETTERS = "A-Za-z"
CYRILLIC_LETTERS = "А-Яа-я"


def badge(label: str) -> re.Pattern[str]:
    """The label at the end of the badge text (an aria-hidden icon precedes it)."""
    return re.compile(rf"(?<![{CYRILLIC_LETTERS}{LATIN_LETTERS}]){re.escape(label)}$")


def assert_verdicts_in_sr(forecast) -> None:
    days = forecast.days_by_position()
    assert set(days) == {CLEAR_NIGHT, OVERCAST_NIGHT, 2}  # the third night is half cloudy
    friday, saturday = days[CLEAR_NIGHT], days[OVERCAST_NIGHT]
    assert friday.verdict == "go"
    expect(friday.badge).to_have_text(badge("Посматрамо"))
    expect(friday.reason("clear")).to_be_visible()
    assert saturday.verdict == "no_go"
    expect(saturday.badge).to_have_text(badge("Не посматрамо"))
    expect(saturday.reason("cloudy")).to_contain_text("85%")
    expect(saturday.reason("cloudy")).to_contain_text("Open-Meteo")


OTHER_NIGHTS_SR = "Прогноза за вечери када је опсерваторија затворена"


def assert_home_verdicts_in_sr(home) -> None:
    """The home block shows only the observatory evenings (Friday, Saturday), 2 cards.

    The seed keys the data by the position of the night among the three nights of the forecast
    page (the 10th, 11th, 12th): the evening of the 11th is overcast, the 12th is half cloudy.
    """
    days = home.days_by_position(expected=2)
    friday, saturday = days[0], days[1]
    assert (friday.date, saturday.date) == (FRIDAY, SATURDAY)
    assert friday.is_session and saturday.is_session
    assert friday.verdict == "no_go"
    expect(friday.badge).to_have_text(badge("Не посматрамо"))
    expect(friday.reason("cloudy")).to_contain_text("85%")
    expect(friday.reason("cloudy")).to_contain_text("Open-Meteo")
    expect(saturday.badge).to_have_count(1)
    # Thursday is closed: one line with a link instead of a third card.
    expect(home.other_nights).to_have_count(1)
    expect(home.other_nights).to_contain_text(OTHER_NIGHTS_SR)
    expect(home.other_nights.get_by_role("link")).to_have_attribute("href", "/sr/prognoza/")


def assert_verdicts(forecast) -> None:
    if isinstance(forecast, HomeForecastPage):
        assert_home_verdicts_in_sr(forecast)
    else:
        assert_verdicts_in_sr(forecast)
        expect(forecast.other_nights).to_have_count(0)


def assert_source_links(forecast) -> None:
    expect(forecast.link_7timer).to_be_visible()
    expect(forecast.link_7timer).to_have_attribute("href", SEVENTIMER_URL)
    expect(forecast.link_open_meteo).to_be_visible()
    expect(forecast.link_open_meteo).to_have_attribute("href", OPEN_METEO_URL)


# --- scenario 1 -------------------------------------------------------------------------------


def test_home_shows_friday_and_saturday_verdicts_and_sources(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    expect(home.widget).to_be_visible()
    assert_home_verdicts_in_sr(home)
    assert_source_links(home)
    expect(home.stale_note).to_have_count(0)


def test_home_friday_explains_the_verdict_with_numbers(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    friday = home.days_by_position(expected=2)[0]
    expect(friday.reason("cloudy")).to_contain_text("85%")
    expect(friday.window).to_have_text("Прогноза за 20:00–23:00")


def test_the_page_explains_the_clear_night_with_numbers(page, forecast_fresh):
    """The forecast page keeps its three nights: the first one (closed) is the clear one."""
    first = ForecastPage(page).open("sr").days_by_position()[CLEAR_NIGHT]
    expect(first.reason("clear")).to_contain_text("13%")


def test_forecast_link_opens_the_page_with_hour_tables(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    forecast = home.open_forecast_page()
    expect(page).to_have_url(re.compile(r"/sr/prognoza/$"))
    friday = forecast.days_by_position()[CLEAR_NIGHT]
    expect(friday.open_meteo_table).to_be_visible()
    expect(friday.open_meteo_rows).to_have_count(4)
    expect(friday.seventimer_table).to_be_visible()
    expect(friday.seventimer_rows.first).to_be_visible()


def test_forecast_page_repeats_the_verdicts_of_the_widget(page, forecast_fresh):
    forecast = ForecastPage(page).open("sr")
    assert_verdicts_in_sr(forecast)
    assert_source_links(forecast)
    expect(forecast.license_open_meteo).to_have_attribute("href", OPEN_METEO_LICENSE_URL)
    expect(forecast.disclaimer).to_be_visible()
    expect(forecast.updated("7timer")).to_have_attribute("data-state", "fresh")
    expect(forecast.updated("open-meteo")).to_have_attribute("data-state", "fresh")


def test_forecast_page_in_english(page, forecast_fresh):
    forecast = ForecastPage(page).open("en")
    days = forecast.days_by_position()
    expect(days[CLEAR_NIGHT].badge).to_have_text(badge("Observing"))
    expect(days[OVERCAST_NIGHT].badge).to_have_text(badge("Not observing"))
    expect(days[OVERCAST_NIGHT].reason("cloudy")).to_contain_text("85%")
    expect(forecast.updated("7timer")).to_contain_text("updated")


# --- scenario 6, variant A: a source is stale -------------------------------------------------


@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_stale_source_keeps_verdicts_and_shows_a_note(page, forecast_stale, path_class):
    forecast = path_class(page)
    response = page.goto(forecast.path("sr"))
    assert response is not None and response.status == 200
    expect(forecast.root).to_be_visible()
    assert_verdicts(forecast)
    seventimer = forecast.updated("7timer")
    expect(seventimer).to_have_attribute("data-state", "stale")
    expect(seventimer).to_contain_text("ажурирано пре")
    expect(seventimer).to_contain_text("10")
    expect(forecast.updated("open-meteo")).to_have_attribute("data-state", "fresh")
    expect(forecast.stale_note).to_be_visible()
    expect(forecast.stale_note).to_have_class(re.compile(r"\bstale-note\b"))
    # AC-29: the note names the stale source as the freshness list does.
    expect(forecast.stale_note).to_contain_text(
        "Застарели подаци: 7Timer; приказани су последњи примљени подаци."
    )
    expect(forecast.stale_note).not_to_contain_text("Open-Meteo")
    # AC-30: every card with a verdict says it rests on out-of-date data.
    for card in forecast.day_cards.all():
        if card.get_by_test_id("verdict-badge").count():
            expect(card.get_by_test_id("verdict-stale")).to_have_text("по застарелим подацима")
    expect(forecast.stale_icon).to_have_count(1)
    expect(seventimer).to_contain_text("(застарело)")
    expect(forecast.updated("open-meteo")).not_to_contain_text("(застарело)")
    expect(forecast.sources.locator("use[href='#i-maybe']")).to_have_count(0)


@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_stale_source_error_text_never_reaches_the_visitor(page, forecast_stale, path_class):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    forecast = path_class(page).open("sr")
    expect(forecast.stale_note).to_be_visible()
    html = page.content()
    # The exact error the fixture stores, its exception name and the status code in error context.
    # A bare "503" is not searched: it collides with canvas width/height attributes.
    for secret in (
        "SourceUnavailable: 7Timer returned HTTP 503",
        "SourceUnavailable",
        "returned HTTP",
        "HTTP 503",
        "503 Service",
    ):
        assert secret not in forecast.visible_text()
        assert secret not in html
    assert errors == []


def test_stale_source_page_still_has_hour_tables(page, forecast_stale):
    forecast = ForecastPage(page).open("sr")
    friday = forecast.days_by_position()[CLEAR_NIGHT]
    expect(friday.open_meteo_rows).to_have_count(4)
    expect(friday.seventimer_rows.first).to_be_visible()


# --- scenario 6, variant B: no data at all ----------------------------------------------------


@pytest.mark.parametrize("forecast_state", ["empty"], indirect=True)
@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_empty_cache_shows_a_message_and_source_links(page, forecast_state, path_class):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    forecast = path_class(page)
    response = page.goto(forecast.path("sr"))
    assert response is not None and response.status == 200
    expect(forecast.root).to_be_visible()
    expect(forecast.empty).to_be_visible()
    expect(forecast.empty).to_contain_text("Прогноза тренутно није доступна.")
    # AC-20: the empty state names the next step, a phone call.
    phone_check = forecast.empty.get_by_test_id("phone-check")
    expect(phone_check).to_contain_text("Да ли посматрамо, питајте телефоном: 011 303-2133")
    expect(phone_check.get_by_role("link")).to_have_attribute("href", "tel:+381113032133")
    expect(forecast.page.locator("body")).not_to_contain_text("три дана унапред")
    expect(forecast.day_cards).to_have_count(0)
    assert_source_links(forecast)
    expect(forecast.updated("7timer")).to_have_attribute("data-state", "missing")
    expect(forecast.updated("open-meteo")).to_have_attribute("data-state", "missing")
    assert errors == []


# --- no external requests from the browser ----------------------------------------------------


@pytest.mark.parametrize("forecast_state", ["fresh", "empty"], indirect=True)
@pytest.mark.parametrize("page_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_browser_makes_no_requests_outside_the_live_server(
    page, base_url, forecast_state, page_class
):
    """No 7timer.info, open-meteo.com or any other host: the page only reads the database."""
    own_host = urlsplit(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlsplit(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own_host:
            foreign.append(request.url)

    page.on("request", record)
    site_page = page_class(page).open("sr")
    expect(site_page.sources).to_be_visible()
    page.wait_for_load_state("networkidle")
    assert foreign == []


# --- the lines of a night without a forecast (AC-5, AC-6, AC-7) ---------------------------------


@pytest.mark.parametrize("forecast_state", ["no_days"], indirect=True)
@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_no_night_covered_is_one_line_and_a_phone_number(page, forecast_state, path_class):
    """AC-5: snapshots exist but cover no night: "not available right now", then the phone."""
    forecast = path_class(page).open("sr")
    expect(forecast.day_cards).to_have_count(0)
    expect(forecast.no_data).to_have_count(1)
    expect(forecast.no_data).to_have_attribute("data-reason", "unavailable")
    # R-1: frozen Thursday, so the first observatory evening is named in the one block.
    expect(forecast.no_data.get_by_test_id("forecast-empty-session")).to_have_text(
        "Петак, 11. децембар: опсерваторија је отворена; прогноза тренутно није доступна."
    )
    expect(forecast.phone_check).to_have_count(1)
    expect(forecast.phone_check.get_by_role("link")).to_have_attribute("href", "tel:+381113032133")
    expect(forecast.phone_check).to_have_text("Да ли посматрамо, питајте телефоном: 011 303-2133")
    # The phone line is inside the block (inside its dashed frame), after the sentence.
    expect(forecast.no_data.get_by_test_id("phone-check")).to_have_count(1)
    expect(forecast.page.locator("body")).not_to_contain_text("три дана унапред")
    expect(forecast.page.locator("body")).not_to_contain_text("three days ahead")


@pytest.mark.parametrize("forecast_state", ["no_days"], indirect=True)
def test_no_night_covered_in_english(page, forecast_state):
    forecast = ForecastPage(page).open("en")
    expect(forecast.no_data.get_by_test_id("forecast-empty-session")).to_have_text(
        "Friday, 11 December: the observatory is open; the forecast is not available right now."
    )
    expect(forecast.phone_check).to_have_text("Ask by phone whether we are observing: 011 303-2133")


@pytest.mark.parametrize("forecast_state", ["not_yet"], indirect=True)
@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_a_night_too_far_ahead_says_when_its_forecast_arrives(page, forecast_state, path_class):
    """AC-6: Thursday 23:30; the 11th and 12th have cards, the 13th "arrives two days earlier"."""
    forecast = path_class(page).open("sr")
    expect(forecast.day_cards).to_have_count(2)
    if path_class is HomeForecastPage:
        # The home block shows only the observatory evenings; Sunday is one of the "other nights".
        expect(forecast.no_data_line(SUNDAY)).to_have_count(0)
        expect(forecast.other_nights).to_have_count(1)
        return
    line = forecast.no_data_line(SUNDAY)
    expect(line).to_have_count(1)
    expect(line).to_have_attribute("data-reason", "not_yet")
    expect(line).to_have_text(
        "Недеља, 13. децембар 2026: прогноза стиже два дана раније (петак, 11. децембар)."
    )
    expect(forecast.phone_check).to_have_count(0)


@pytest.mark.parametrize("forecast_state", ["not_yet"], indirect=True)
def test_a_night_too_far_ahead_in_english(page, forecast_state):
    forecast = ForecastPage(page).open("en")
    expect(forecast.no_data_line(SUNDAY)).to_have_text(
        "Sunday, 13 December 2026: the forecast arrives two days earlier (Friday, 11 December)."
    )


@pytest.mark.parametrize("forecast_state", ["first_only"], indirect=True)
@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_observatory_nights_without_data_are_state_cards_with_a_phone_number(
    page, forecast_state, path_class
):
    """AC-7 after N10 (AC-84): Friday and Saturday are observatory evenings, so instead of two
    grey lines they are two state cards in place, next to the card of Thursday with data."""
    forecast = path_class(page).open("sr")
    if path_class is HomeForecastPage:
        # Both evenings of the home block lack data: they collapse into one "not available"
        # block with the phone number inside; Thursday (with data) is an "other night".
        expect(forecast.day_cards).to_have_count(0)
        expect(forecast.no_data).to_have_count(1)
        expect(forecast.no_data).to_have_attribute("data-reason", "unavailable")
        expect(forecast.no_data).to_contain_text("прогноза тренутно није доступна")
        expect(forecast.no_data.get_by_test_id("phone-check")).to_have_count(1)
        expect(forecast.other_nights).to_have_count(1)
        return
    expect(forecast.day_cards).to_have_count(3)
    states = forecast.day_cards.and_(page.locator(".forecast-day--no-data"))
    expect(states).to_have_count(2)
    for index, label in enumerate(("11. децембар", "12. децембар")):
        card = states.nth(index)
        expect(card).to_have_attribute("data-reason", "unavailable")
        expect(card.get_by_test_id("forecast-day-name")).to_contain_text(label)
        expect(card.get_by_test_id("forecast-no-data")).to_have_text(
            "Прогноза тренутно није доступна."
        )
    # Spec §11: one phone line per days section, inside the first observatory card.
    expect(forecast.phone_check).to_have_count(1)
    expect(states.nth(0).get_by_test_id("phone-check")).to_have_count(1)


# --- the answer card of the home page without a verdict (AC-8, AC-9, AC-10) ---------------------


def test_answer_without_any_snapshot_says_it_is_unavailable(page, frozen_forecast):
    """AC-8: Thursday, no snapshots at all: no badge, a plain sentence about Friday."""
    frozen_forecast(T1, snapshots=False)
    home = HomeForecastPage(page).open("sr")
    expect(home.visit_verdict).to_have_text("Прогноза за петак тренутно није доступна.")
    expect(home.visit_verdict.get_by_test_id("verdict-badge")).to_have_count(0)
    expect(HomeForecastPage(page).open("en").visit_verdict).to_have_text(
        "The forecast for Friday is not available right now."
    )


def test_answer_for_an_evening_beyond_the_forecast_says_when_it_arrives(page, frozen_forecast):
    """AC-9: Monday; the data covers the 7th to the 9th, Friday's forecast comes on Wednesday.

    Owner's decision of 2026-12-15 (F3): the sentence is said once, in ``forecast-pending``; the
    answer card has no verdict line.
    """
    frozen_forecast(T3, nights=frozenset({0, 1, 2}))
    home = HomeForecastPage(page).open("sr")
    expect(home.visit_verdict).to_have_count(0)
    expect(page.get_by_test_id("forecast-pending")).to_have_text(
        "Прогноза за петак стиже у среду, 9. децембра."
    )
    en = HomeForecastPage(page)
    en.open("en")
    expect(en.visit_verdict).to_have_count(0)
    expect(page.get_by_test_id("forecast-pending")).to_have_text(
        "The forecast for Friday arrives on Wednesday, 9 December."
    )


def test_answer_for_tonight_without_snapshots_says_so(page, frozen_forecast):
    """AC-10: Friday afternoon, no snapshots: "for tonight"."""
    frozen_forecast(T4, snapshots=False)
    home = HomeForecastPage(page).open("sr")
    expect(home.visit_verdict).to_have_text("Прогноза за вечерас тренутно није доступна.")
    expect(HomeForecastPage(page).open("en").visit_verdict).to_have_text(
        "The forecast for tonight is not available right now."
    )
