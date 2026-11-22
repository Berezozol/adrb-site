"""Scenarios 1 and 6: the observing forecast on the home page and on its own page.

The data comes from the ORM fixtures ``forecast_fresh`` / ``forecast_stale`` / ``forecast_state``.
Time is not frozen: the tests do not compute which two days the site shows, they read
``data-date`` of every ``forecast-day`` and look at Friday and Saturday by weekday.
"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from apps.sky.sources import OPEN_METEO_LICENSE_URL
from pages.forecast_pages import (
    FRIDAY,
    OPEN_METEO_URL,
    SATURDAY,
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
    days = forecast.days_by_weekday()
    assert set(days) == {FRIDAY, SATURDAY}
    friday, saturday = days[FRIDAY], days[SATURDAY]
    assert friday.verdict == "go"
    expect(friday.badge).to_have_text(badge("Посматрамо"))
    expect(friday.reason("clear")).to_be_visible()
    assert saturday.verdict == "no_go"
    expect(saturday.badge).to_have_text(badge("Не посматрамо"))
    expect(saturday.reason("cloudy")).to_contain_text("85%")
    expect(saturday.reason("cloudy")).to_contain_text("Open-Meteo")


def assert_source_links(forecast) -> None:
    expect(forecast.link_7timer).to_be_visible()
    expect(forecast.link_7timer).to_have_attribute("href", SEVENTIMER_URL)
    expect(forecast.link_open_meteo).to_be_visible()
    expect(forecast.link_open_meteo).to_have_attribute("href", OPEN_METEO_URL)


# --- scenario 1 -------------------------------------------------------------------------------


def test_home_shows_friday_and_saturday_verdicts_and_sources(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    expect(home.widget).to_be_visible()
    assert_verdicts_in_sr(home)
    assert_source_links(home)
    expect(home.stale_note).to_have_count(0)


def test_home_friday_explains_the_verdict_with_numbers(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    friday = home.days_by_weekday()[FRIDAY]
    expect(friday.reason("clear")).to_contain_text("13%")
    expect(friday.window).to_have_text("Прогноза за 20:00–23:00")


def test_forecast_link_opens_the_page_with_hour_tables(page, forecast_fresh):
    home = HomeForecastPage(page).open("sr")
    forecast = home.open_forecast_page()
    expect(page).to_have_url(re.compile(r"/sr/prognoza/$"))
    friday = forecast.days_by_weekday()[FRIDAY]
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
    days = forecast.days_by_weekday()
    expect(days[FRIDAY].badge).to_have_text(badge("Observing"))
    expect(days[SATURDAY].badge).to_have_text(badge("Not observing"))
    expect(days[SATURDAY].reason("cloudy")).to_contain_text("85%")
    expect(forecast.updated("7timer")).to_contain_text("updated")


# --- scenario 6, variant A: a source is stale -------------------------------------------------


@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_stale_source_keeps_verdicts_and_shows_a_note(page, forecast_stale, path_class):
    forecast = path_class(page)
    response = page.goto(forecast.path("sr"))
    assert response is not None and response.status == 200
    expect(forecast.root).to_be_visible()
    assert_verdicts_in_sr(forecast)
    seventimer = forecast.updated("7timer")
    expect(seventimer).to_have_attribute("data-state", "stale")
    expect(seventimer).to_contain_text("ажурирано пре")
    expect(seventimer).to_contain_text("10")
    expect(forecast.updated("open-meteo")).to_have_attribute("data-state", "fresh")
    expect(forecast.stale_note).to_be_visible()


@pytest.mark.parametrize("path_class", [HomeForecastPage, ForecastPage], ids=["home", "page"])
def test_stale_source_error_text_never_reaches_the_visitor(page, forecast_stale, path_class):
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    forecast = path_class(page).open("sr")
    expect(forecast.stale_note).to_be_visible()
    html = page.content()
    for secret in ("503", "SourceUnavailable"):
        assert secret not in forecast.visible_text()
        assert secret not in html
    assert errors == []


def test_stale_source_page_still_has_hour_tables(page, forecast_stale):
    forecast = ForecastPage(page).open("sr")
    friday = forecast.days_by_weekday()[FRIDAY]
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
