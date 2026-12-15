"""Page objects for the stage 4 forecast: the page, the home widget and shared day blocks."""

from datetime import date

from playwright.sync_api import Locator, Page, expect

from apps.sky.sources import OPEN_METEO_SITE_URL, SEVENTIMER_SITE_URL
from pages.events_pages import PublicPage

# R3: the page shows the next three nights. The e2e data is keyed by the position of the
# night on the page (whatever weekday it is): the first is clear, the second overcast.
CLEAR_NIGHT = 0
OVERCAST_NIGHT = 1
NIGHTS_SHOWN = 3
SEVENTIMER_URL = SEVENTIMER_SITE_URL
OPEN_METEO_URL = OPEN_METEO_SITE_URL


class ForecastDay:
    """One ``forecast-day`` card."""

    def __init__(self, root: Locator):
        self.root = root
        self.name = root.get_by_test_id("forecast-day-name")
        self.window = root.get_by_test_id("forecast-window")
        self.badge = root.get_by_test_id("verdict-badge")
        self.stale_mark = root.get_by_test_id("verdict-stale")
        self.reasons = root.get_by_test_id("verdict-reason")
        self.open_meteo_table = root.get_by_test_id("forecast-hours-open-meteo")
        self.open_meteo_rows = root.get_by_test_id("forecast-hour")
        self.seventimer_table = root.get_by_test_id("forecast-points-7timer")
        self.seventimer_rows = root.get_by_test_id("forecast-point")
        self.session = root.get_by_test_id("forecast-session")
        self.closed = root.get_by_test_id("forecast-closed")
        self.reasons_list = root.get_by_test_id("verdict-reasons")
        self.sky = root.locator(".forecast-sky")
        self.head = root.locator(".day-head")

    @property
    def date(self) -> date:
        return date.fromisoformat(self.root.get_attribute("data-date") or "")

    @property
    def verdict(self) -> str | None:
        return self.root.get_attribute("data-verdict")

    @property
    def is_session(self) -> bool:
        """``data-session``: the observatory is open to the public on this evening."""
        return self.root.get_attribute("data-session") == "true"

    def reason(self, code: str) -> Locator:
        return self.root.locator(f'[data-testid="verdict-reason"][data-reason="{code}"]')


class ForecastBlocks:
    """Locators shared by the forecast page and the home widget."""

    def _init_forecast(self, page: Page) -> None:
        self.page = page
        self.day_cards = page.get_by_test_id("forecast-day")
        self.day_list = page.get_by_test_id("forecast-days")
        self.empty = page.get_by_test_id("forecast-empty")
        # The home page counts the nights the observatory is closed in one line with a link.
        self.other_nights = page.get_by_test_id("forecast-other-nights")
        self.stale_note = page.get_by_test_id("forecast-stale")
        self.stale_icon = self.stale_note.locator("svg use[href='#i-clock']")
        self.no_data = page.get_by_test_id("forecast-no-data")
        self.phone_check = page.get_by_test_id("phone-check")
        self.next_session = page.get_by_test_id("forecast-next-session")
        self.source_items = page.locator("[data-testid=forecast-sources] .source-updates li")
        self.sources = page.get_by_test_id("forecast-sources")
        self.disclaimer = page.get_by_test_id("forecast-disclaimer")
        self.link_7timer = page.get_by_test_id("source-link-7timer")
        self.link_open_meteo = page.get_by_test_id("source-link-open-meteo")
        self.license_open_meteo = page.get_by_test_id("source-license-open-meteo")

    def updated(self, source: str) -> Locator:
        """``source-updated`` of ``7timer`` or ``open-meteo``."""
        return self.sources.locator(f'[data-testid="source-updated"][data-source="{source}"]')

    def no_data_line(self, day: date) -> Locator:
        """The ``forecast-no-data`` line of one night (``data-date``)."""
        return self.no_data.and_(self.page.locator(f'[data-date="{day.isoformat()}"]'))

    def days_by_position(self, expected: int = NIGHTS_SHOWN) -> dict[int, ForecastDay]:
        """The shown days keyed by their position; which dates show is up to the site."""
        expect(self.day_cards).to_have_count(expected)
        days = [ForecastDay(self.day_cards.nth(i)) for i in range(expected)]
        dates = [day.date for day in days]
        assert dates == sorted(set(dates)), dates
        return dict(enumerate(days))


class ForecastPage(PublicPage, ForecastBlocks):
    path_template = "/{lang}/prognoza/"
    root_testid = "page-forecast"

    def __init__(self, page: Page):
        super().__init__(page)
        self._init_forecast(page)
        self.tables = self.root.locator("table")
        self.wrapped_tables = self.root.locator(".table-wrap table")
        self.days_title = page.locator("#days-title")
        self.lead = page.locator(".page-head .lead")


class HomeForecastPage(PublicPage, ForecastBlocks):
    """The home page seen through the forecast widget."""

    path_template = "/{lang}/"
    root_testid = "home-hero"

    def __init__(self, page: Page):
        super().__init__(page)
        self._init_forecast(page)
        self.widget = page.get_by_test_id("forecast-verdict")
        self.link = page.get_by_test_id("forecast-link")
        self.visit_verdict = page.get_by_test_id("visit-verdict")

    def open_forecast_page(self) -> ForecastPage:
        self.link.click()
        self.page.wait_for_url(lambda url: url.endswith("/prognoza/"))
        forecast = ForecastPage(self.page)
        expect(forecast.root).to_be_visible()
        return forecast
