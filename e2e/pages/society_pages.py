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
        # stage E2 (spec 2026-12-10, AC-33): a sub line without a link and two buttons
        self.sub = self.answer.locator("p.sub")
        self.call = page.get_by_test_id("visit-call")
        self.directions = page.get_by_test_id("visit-directions")

    def fact_price(self, venue: str) -> Locator:
        """``span.fact-price`` of the fact of one venue (``observatory`` / ``planetarium``)."""
        return self.visit.locator(f'[data-venue="{venue}"] dd .fact-price')


class HomeMembershipBlock:
    """``home-membership`` (stage E3, AC-46/AC-47): the price and notes, the actions beside them."""

    def __init__(self, page: Page):
        self.root = page.get_by_test_id("home-membership")
        self.panel = self.root.locator(".member")
        self.info = self.root.locator(".member-info")
        self.price = page.get_by_test_id("membership-price")
        self.actions = self.root.locator(".member-actions")
        self.ask = page.get_by_test_id("membership-ask")
        self.email = page.get_by_test_id("membership-email")
        self.all_prices = self.actions.get_by_role(
            "link", name=re.compile("цене|prices|cene", re.I)
        )


class HomeTelescopesBlock:
    """``home-telescopes`` (AC-45): the telescopes in one line."""

    def __init__(self, page: Page):
        self.root = page.get_by_test_id("home-telescopes")
        self.line = self.root.locator("p.scopes-line")
        self.names = page.get_by_test_id("home-telescope")
        self.icons = self.root.locator("use[href='#i-scope']")


class ContactPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "contact")
        self.directions = page.get_by_test_id("contact-directions")
        # AC-72: where we are -> hours -> details -> legal data
        self.where = page.get_by_test_id("contact-where")
        self.hours = page.get_by_test_id("contact-hours")
        self.details = page.get_by_test_id("contact-details")
        self.legal = page.get_by_test_id("contact-legal")
        self.map_link = page.get_by_test_id("map-link")
        self.phone_link = self.details.locator("a[href^='tel:']")
        self.email_link = self.details.locator("a[href^='mailto:']")
        self.directions_anchor = page.locator("#directions")

    def section_tops(self) -> list[tuple[str, float]]:
        """``(testid, top)`` of the four sections, in the order the page lists them."""
        tops = []
        for name in ("where", "hours", "details", "legal"):
            box = getattr(self, name).bounding_box()
            assert box is not None, f"contact-{name} has no box"
            tops.append((f"contact-{name}", box["y"]))
        return tops


class NextVisitBlock:
    """``next-visit``: the invitation closing the forecast, sky and Mars pages (AC-41)."""

    def __init__(self, page: Page):
        self.root = page.get_by_test_id("next-visit")
        self.heading = self.root.get_by_role("heading", level=2)
        self.when = page.get_by_test_id("next-visit-when")
        self.verdict = page.get_by_test_id("next-visit-verdict")
        self.directions = page.get_by_test_id("next-visit-directions")
        self.forecast_link = page.get_by_test_id("next-visit-forecast")
        self.main_sections = page.locator("main").locator("section")

    def last_section_testid(self) -> str | None:
        """The test id of the last ``section`` inside ``main`` (the block must be it)."""
        return self.main_sections.last.get_attribute("data-testid")


class PricesPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "prices")
        self.common_note = page.get_by_test_id("prices-common-note")
        self.tables = page.get_by_test_id("price-table")

    def table(self, category: str) -> Locator:
        return self.page.get_by_test_id("price-table").and_(
            self.page.locator(f"[data-category='{category}']")
        )


class NotFoundPage:
    """The 404 page (stage E3, AC-55/AC-57); opened at an address that does not exist."""

    MISSING_PATH = "/{lang}/nema-takve-stranice/"

    def __init__(self, page: Page):
        self.page = page
        self.root = page.get_by_test_id("page-404")
        self.heading = self.root.get_by_role("heading", level=1)
        self.home = page.get_by_test_id("not-found-home")
        self.events = page.get_by_test_id("not-found-events")
        self.forecast = page.get_by_test_id("not-found-forecast")
        self.header = page.get_by_test_id("site-header")
        self.footer = page.get_by_test_id("site-footer")

    def open(self, lang: str = "sr") -> "NotFoundPage":
        response = self.page.goto(self.MISSING_PATH.format(lang=lang))
        assert response is not None and response.status == 404, response
        expect(self.root).to_be_visible()
        return self


class TelescopesPage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "telescopes")
        self.cards = page.get_by_test_id("telescope-card")


class SchedulePage(SitePage):
    def __init__(self, page: Page):
        super().__init__(page, "schedule")
        self.hours = page.get_by_test_id("opening-hours")
        # ``data-current="true"``: the row that is in force now (the season), not "today"
        self.current_rows = self.hours.locator('.row[data-current="true"]')
        self.row_today = self.hours.locator(".row-today")
        self.badge_now = self.current_rows.locator(".badge-now")


class AboutPage(SitePage):
    """``/o-drustvu/``: founders and board as cards, the presidents as a roll (N7)."""

    def __init__(self, page: Page):
        super().__init__(page, "about")
        self.founders = page.get_by_test_id("people-founders")
        self.presidents = page.get_by_test_id("people-presidents")
        self.board = page.get_by_test_id("people-board")
        self.president_roll = self.presidents.locator("ol.people-roll")
        self.president_rows = self.presidents.get_by_test_id("person-card")
        self.president_summaries = self.presidents.locator("summary")
