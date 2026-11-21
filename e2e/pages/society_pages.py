"""Page objects for the stage 2 public pages (about, telescopes, prices, schedule, contact)."""

import re
from dataclasses import dataclass

from playwright.sync_api import Locator, Page, expect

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
        self.menu_toggle = self.header.locator("button[aria-controls='main-nav']")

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
        self.menu_toggle.click()
        expect(self.menu_toggle).to_have_attribute("aria-expanded", "true")

    def scroll_width(self) -> int:
        return self.page.evaluate("document.documentElement.scrollWidth")


class HomeVisitPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "home")
        self.visit = page.get_by_test_id("home-visit")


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
