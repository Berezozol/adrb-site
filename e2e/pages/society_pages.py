"""Page objects for the stage 2 public pages (about, telescopes, prices, schedule, contact)."""

import re
from dataclasses import dataclass

from playwright.sync_api import Locator, Page, expect

from pages.events_pages import nav_link, open_mobile_menu

LANGUAGES = ("sr", "sr-latn", "en")


@dataclass(frozen=True)
class PageSpec:
    key: str
    slug: str  # path after the language prefix, "" for the home page
    root_testid: str
    nav_testid: str


PAGE_SPECS: dict[str, PageSpec] = {
    spec.key: spec
    for spec in (
        PageSpec("home", "", "home-hero", "nav-home"),
        PageSpec("about", "o-drustvu/", "page-about", "nav-about"),
        PageSpec("telescopes", "teleskopi/", "page-telescopes", "nav-telescopes"),
        PageSpec("prices", "cene/", "page-prices", "nav-prices"),
        PageSpec("schedule", "raspored/", "page-schedule", "nav-schedule"),
        PageSpec("contact", "kontakt/", "page-contact", "nav-contact"),
    )
}
NEW_PAGE_KEYS = tuple(key for key in PAGE_SPECS if key != "home")
NAV_TESTIDS = tuple(spec.nav_testid for spec in PAGE_SPECS.values())


class SitePage:
    """Any public page: shared header, footer, language switcher and the page root."""

    def __init__(self, page: Page, key: str):
        self.page = page
        self.spec = PAGE_SPECS[key]
        self.root = page.get_by_test_id(self.spec.root_testid)
        self.header = page.get_by_test_id("site-header")
        self.footer = page.get_by_test_id("site-footer")
        self.footer_hours = self.footer.get_by_test_id("opening-hours-summary")
        self.html = page.locator("html")
        self.nav_desktop = self.header.get_by_test_id("nav-desktop")
        self.nav_mobile = self.header.get_by_test_id("nav-mobile")
        self.menu_toggle = self.nav_mobile.locator("summary")

    def path(self, lang: str) -> str:
        return f"/{lang}/{self.spec.slug}"

    def open(self, lang: str = "sr") -> "SitePage":
        self.page.goto(self.path(lang))
        expect(self.root).to_be_visible()
        return self

    def switch_language(self, code: str) -> None:
        assert code in LANGUAGES, code
        self.page.get_by_test_id("language-switcher").get_by_test_id(f"lang-{code}").click()
        self.page.wait_for_url(re.compile(rf"/{re.escape(code)}/{re.escape(self.spec.slug)}$"))

    def html_lang(self) -> str:
        return (self.html.get_attribute("lang") or "").lower()

    def visible_text(self) -> str:
        return self.page.locator("body").inner_text()

    def open_menu(self) -> None:
        open_mobile_menu(self.page, self.nav_mobile)

    def nav_link(self, testid: str) -> Locator:
        return nav_link(self.page, self.header, testid)

    def scroll_width(self) -> int:
        return self.page.evaluate("document.documentElement.scrollWidth")


class HomeVisitPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "home")
        self.visit = page.get_by_test_id("visit-facts")
        self.answer = page.get_by_test_id("visit-answer")


class PricesPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "prices")

    def table(self, category: str) -> Locator:
        return self.page.get_by_test_id("price-table").and_(
            self.page.locator(f"[data-category='{category}']")
        )


class TelescopesPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "telescopes")
        self.cards = page.get_by_test_id("telescope-card")


class SchedulePage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "schedule")
        self.hours = page.get_by_test_id("opening-hours")
