"""Page objects for the stage 3 events pages, plus helpers shared with the blog pages."""

import re
from datetime import date, datetime, time, timedelta
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from playwright.sync_api import Locator, Page, expect

LANGUAGES = ("sr", "sr-latn", "en")
BELGRADE = ZoneInfo("Europe/Belgrade")
UTC = ZoneInfo("UTC")
GOOGLE_CALENDAR_PREFIX = "https://calendar.google.com/calendar/render?action=TEMPLATE"

# Header menu of docs/proposals/2026-12-14-home-critique-fixes.md 6.6: "home" and three groups
# (the group labels are not links), in the Tab order.
NAV_GROUPS = {
    "visit": ("nav-schedule", "nav-prices", "nav-events", "nav-contact"),
    "sky": ("nav-forecast", "nav-sky", "nav-mars"),
    "society": ("nav-about", "nav-telescopes", "nav-blog"),
}
NAV_ORDER = ("nav-home", *(testid for group in NAV_GROUPS.values() for testid in group))


def belgrade_window(days_ahead: int = 7, *, start_hour: int = 19, hours: int = 2):
    """Event interval ``days_ahead`` days from the real today, local Belgrade time.

    Returns ``(start, end)`` as aware datetimes in Europe/Belgrade. UTC values are derived with
    ``zoneinfo`` so a daylight-saving change inside the window is accounted for.
    """
    day: date = datetime.now(BELGRADE).date() + timedelta(days=days_ahead)
    start = datetime.combine(day, time(start_hour, 0), tzinfo=BELGRADE)
    # Local wall-clock arithmetic: 19:00 + 2 h is 21:00 on the same local day.
    end = datetime.combine(day, time(start_hour + hours, 0), tzinfo=BELGRADE)
    return start, end


def ics_utc(moment: datetime) -> str:
    """``YYYYMMDDTHHMMSSZ`` for an aware datetime."""
    return moment.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


DESKTOP_MENU_MIN_WIDTH = 1000  # px, design/README.md


def is_desktop_menu(page: Page) -> bool:
    size = page.viewport_size
    assert size is not None
    return size["width"] >= DESKTOP_MENU_MIN_WIDTH


def open_mobile_menu(page: Page, nav_mobile: Locator) -> None:
    if is_desktop_menu(page):
        return
    nav_mobile.locator("summary").click()
    expect(nav_mobile).to_have_attribute("open", "")


def nav_link(page: Page, header: Locator, testid: str) -> Locator:
    """``nav-x`` at >= 1000 px, ``nav-mobile-x`` below (the two menus use different test ids)."""
    if is_desktop_menu(page):
        return header.get_by_test_id(testid)
    return header.get_by_test_id(testid.replace("nav-", "nav-mobile-", 1))


class PublicPage:
    """A public page addressed by ``path_template`` (``{lang}`` placeholder) and a root test id."""

    path_template = "/{lang}/"
    root_testid = ""

    def __init__(self, page: Page):
        self.page = page
        self.root = page.get_by_test_id(self.root_testid)
        self.header = page.get_by_test_id("site-header")
        self.html = page.locator("html")
        self.nav_desktop = self.header.get_by_test_id("nav-desktop")
        self.nav_mobile = self.header.get_by_test_id("nav-mobile")
        self.menu_toggle = self.nav_mobile.locator("summary")
        self.heading = page.get_by_role("heading", level=1)
        self.brand_name = self.header.get_by_test_id("brand-name")
        self.breadcrumbs = page.get_by_test_id("breadcrumbs")
        self.current_crumb = self.breadcrumbs.locator("li[aria-current='page']")

    def path(self, lang: str) -> str:
        return self.path_template.format(lang=lang)

    def open(self, lang: str = "sr"):
        self.page.goto(self.path(lang))
        expect(self.root).to_be_visible()
        return self

    def switch_language(self, code: str) -> None:
        assert code in LANGUAGES, code
        self.page.get_by_test_id("language-switcher").get_by_test_id(f"lang-{code}").click()
        self.page.wait_for_url(re.compile(rf"{re.escape(self.path(code))}$"))

    def html_lang(self) -> str:
        return (self.html.get_attribute("lang") or "").lower()

    def visible_text(self) -> str:
        return self.page.locator("body").inner_text()

    def open_menu(self) -> None:
        """Open the ``<details>`` menu (below 1000 px); a no-op when the desktop menu shows."""
        open_mobile_menu(self.page, self.nav_mobile)

    def nav_link(self, testid: str) -> Locator:
        """The menu link ``nav-<x>`` of whichever menu is visible at the current width."""
        return nav_link(self.page, self.header, testid)

    def scroll_width(self) -> int:
        return self.page.evaluate("document.documentElement.scrollWidth")


class HomeFeedsPage(PublicPage):
    """The home page with the upcoming events and latest posts blocks."""

    path_template = "/{lang}/"
    root_testid = "home-hero"

    def __init__(self, page: Page):
        super().__init__(page)
        self.events = page.get_by_test_id("home-events")
        self.events_empty = page.get_by_test_id("home-events-empty")
        self.posts = page.get_by_test_id("home-posts")
        self.posts_empty = page.get_by_test_id("home-posts-empty")

    def open_event(self, title: str) -> None:
        self.events.get_by_role("link", name=title).first.click()


class EventsListPage(PublicPage):
    path_template = "/{lang}/dogadjaji/"
    root_testid = "page-events"

    def __init__(self, page: Page):
        super().__init__(page)
        self.cards = page.get_by_test_id("event-card")
        self.dates = page.get_by_test_id("event-date")
        self.poster = page.locator("ul.event-list")
        self.empty = page.get_by_test_id("events-empty")
        self.subscribe = page.get_by_test_id("calendar-subscribe")
        self.event_list = page.get_by_role("list").filter(has=page.get_by_test_id("event-card"))
        self.list_heading = page.get_by_role("heading", level=2).filter(
            has_text=re.compile("Предстојећи догађаји|Upcoming events|Predstojeći događaji")
        )


class EventsArchivePage(PublicPage):
    path_template = "/{lang}/dogadjaji/arhiva/"
    root_testid = "page-events-archive"

    def __init__(self, page: Page):
        super().__init__(page)
        self.cards = page.get_by_test_id("event-card")
        self.dates = page.get_by_test_id("event-date")
        self.poster = page.locator("ul.event-list")
        self.empty = page.get_by_test_id("events-archive-empty")
        self.event_list = page.get_by_role("list").filter(has=page.get_by_test_id("event-card"))
        self.list_heading = page.get_by_role("heading", level=2).filter(
            has_text=re.compile("Списак догађаја|List of events|Spisak događaja")
        )


class EventDetailPage(PublicPage):
    root_testid = "page-event"

    def __init__(self, page: Page, slug: str):
        self.slug = slug
        self.path_template = f"/{{lang}}/dogadjaji/{slug}/"
        super().__init__(page)
        self.when = page.get_by_test_id("event-when")
        self.location = page.get_by_test_id("event-location")
        self.description = page.get_by_test_id("event-description")
        self.cancelled = page.get_by_test_id("event-cancelled")
        self.google_link: Locator = page.get_by_test_id("event-google-link")
        self.ics_link: Locator = page.get_by_test_id("event-ics-link")
        # stage E2 (spec 2026-12-10, 6.3): entrance price, phone, way, forecast, cancelled state
        self.price = page.get_by_test_id("event-price")
        self.phone = page.get_by_test_id("event-phone")
        self.directions = page.get_by_test_id("event-directions")
        self.forecast = page.get_by_test_id("event-forecast")
        self.forecast_link = page.get_by_test_id("event-forecast-link")
        self.forecast_note = page.get_by_test_id("event-forecast-note")
        self.cancelled_state = page.get_by_test_id("event-cancelled-state")

    def google_href(self) -> str:
        href = self.google_link.get_attribute("href")
        assert href, "event-google-link has no href"
        return href

    def google_query(self) -> dict[str, str]:
        """Query parameters of the Google Calendar link (the link itself is never clicked)."""
        parsed = urlparse(self.google_href())
        return {key: values[0] for key, values in parse_qs(parsed.query).items()}

    def download_ics(self) -> tuple[str, str]:
        """Click the .ics link; returns ``(suggested filename, decoded content)``."""
        with self.page.expect_download() as info:
            self.ics_link.click()
        download = info.value
        path = download.path()
        assert path is not None
        with open(path, encoding="utf-8", newline="") as handle:
            return download.suggested_filename, handle.read()
