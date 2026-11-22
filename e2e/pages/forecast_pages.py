"""Page objects for the stage 4 forecast: the page, the home widget and shared day blocks."""

from datetime import date

from playwright.sync_api import Locator, Page, expect

from apps.sky.sources import OPEN_METEO_SITE_URL, SEVENTIMER_SITE_URL
from pages.events_pages import PublicPage

FRIDAY = 4  # date.weekday()
SATURDAY = 5
SEVENTIMER_URL = SEVENTIMER_SITE_URL
OPEN_METEO_URL = OPEN_METEO_SITE_URL


class ForecastDay:
    """One ``forecast-day`` card."""

    def __init__(self, root: Locator):
        self.root = root
        self.name = root.get_by_test_id("forecast-day-name")
        self.window = root.get_by_test_id("forecast-window")
        self.badge = root.get_by_test_id("verdict-badge")
        self.reasons = root.get_by_test_id("verdict-reason")
        self.open_meteo_table = root.get_by_test_id("forecast-hours-open-meteo")
        self.open_meteo_rows = root.get_by_test_id("forecast-hour")
        self.seventimer_table = root.get_by_test_id("forecast-points-7timer")
        self.seventimer_rows = root.get_by_test_id("forecast-point")

    @property
    def date(self) -> date:
        return date.fromisoformat(self.root.get_attribute("data-date") or "")

    @property
    def verdict(self) -> str | None:
        return self.root.get_attribute("data-verdict")

    def reason(self, code: str) -> Locator:
        return self.root.locator(f'[data-testid="verdict-reason"][data-reason="{code}"]')


class ForecastBlocks:
    """Locators shared by the forecast page and the home widget."""

    def _init_forecast(self, page: Page) -> None:
        self.day_cards = page.get_by_test_id("forecast-day")
        self.empty = page.get_by_test_id("forecast-empty")
        self.stale_note = page.get_by_test_id("forecast-stale")
        self.sources = page.get_by_test_id("forecast-sources")
        self.disclaimer = page.get_by_test_id("forecast-disclaimer")
        self.link_7timer = page.get_by_test_id("source-link-7timer")
        self.link_open_meteo = page.get_by_test_id("source-link-open-meteo")
        self.license_open_meteo = page.get_by_test_id("source-license-open-meteo")

    def updated(self, source: str) -> Locator:
        """``source-updated`` of ``7timer`` or ``open-meteo``."""
        return self.sources.locator(f'[data-testid="source-updated"][data-source="{source}"]')

    def days_by_weekday(self, expected: int = 2) -> dict[int, ForecastDay]:
        """The shown days keyed by ``date.weekday()``; which dates show is up to the site."""
        expect(self.day_cards).to_have_count(expected)
        days = [ForecastDay(self.day_cards.nth(i)) for i in range(expected)]
        by_weekday = {day.date.weekday(): day for day in days}
        assert len(by_weekday) == expected, [day.date for day in days]
        return by_weekday


class ForecastPage(PublicPage, ForecastBlocks):
    path_template = "/{lang}/prognoza/"
    root_testid = "page-forecast"

    def __init__(self, page: Page):
        super().__init__(page)
        self._init_forecast(page)
        self.tables = self.root.locator("table")
        self.wrapped_tables = self.root.locator(".table-wrap table")


class HomeForecastPage(PublicPage, ForecastBlocks):
    """The home page seen through the forecast widget."""

    path_template = "/{lang}/"
    root_testid = "home-hero"

    def __init__(self, page: Page):
        super().__init__(page)
        self._init_forecast(page)
        self.widget = page.get_by_test_id("forecast-verdict")
        self.link = page.get_by_test_id("forecast-link")

    def open_forecast_page(self) -> ForecastPage:
        self.link.click()
        self.page.wait_for_url(lambda url: url.endswith("/prognoza/"))
        forecast = ForecastPage(self.page)
        expect(forecast.root).to_be_visible()
        return forecast
