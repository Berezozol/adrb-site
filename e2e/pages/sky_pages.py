"""Page objects for stage 6: "Sky over Belgrade tonight", the home block and the 11-item menu."""

from datetime import date
from urllib.parse import quote

from playwright.sync_api import Locator, Page, expect

from pages.events_pages import FULL_NAV_TESTIDS, PublicPage

# The menu of stage 6: "Sky" is the third item, after "Forecast".
SKY_NAV_TESTIDS = (*FULL_NAV_TESTIDS[:2], "nav-sky", *FULL_NAV_TESTIDS[2:])


class SkyPlanetCard:
    """One ``sky-planet`` element: a row (visible) or a pill (not visible)."""

    def __init__(self, root: Locator):
        self.root = root
        self.when = root.get_by_test_id("planet-when")
        self.altitude = root.get_by_test_id("planet-altitude")
        self.direction = root.get_by_test_id("planet-direction")

    @property
    def body(self) -> str:
        return self.root.get_attribute("data-body") or ""

    @property
    def is_visible(self) -> bool:
        return self.root.get_attribute("data-visible") == "true"


class SkyPage(PublicPage):
    path_template = "/{lang}/nebo/"
    root_testid = "page-sky"

    def __init__(self, page: Page):
        super().__init__(page)
        self.date_label = page.get_by_test_id("sky-date-label")
        self.tonight_badge = page.get_by_test_id("sky-tonight-badge")
        self.past_badge = page.get_by_test_id("sky-past")
        self.past_note = page.get_by_test_id("sky-past-note")
        self.date_form = page.get_by_test_id("sky-date-form")
        self.date_input = page.get_by_test_id("sky-date-input")
        self.date_submit = page.get_by_test_id("sky-date-submit")
        self.prev_link = page.get_by_test_id("sky-prev")
        self.next_link = page.get_by_test_id("sky-next")
        self.tonight_link = page.get_by_test_id("sky-tonight-link")
        self.invalid = page.get_by_test_id("sky-date-invalid")
        self.invalid_icon = self.invalid.locator("svg[aria-hidden='true'] use[href='#i-maybe']")
        self.empty = page.get_by_test_id("sky-empty")
        self.twilight = page.get_by_test_id("sky-twilight")
        # stage E3 (spec 2026-12-10, AC-51): the summary line, the tables inside ``details``
        self.darkness_summary = page.get_by_test_id("sky-darkness-summary")
        self.twilight_details = page.get_by_test_id("sky-twilight-details")
        self.twilight_summary = self.twilight_details.locator("summary")
        self.events = page.get_by_test_id("sky-event")
        self.moon = page.get_by_test_id("sky-moon")
        self.moon_events = page.get_by_test_id("sky-moon-event")
        self.moon_phase = page.get_by_test_id("moon-phase")
        self.moon_illumination = page.get_by_test_id("moon-illumination")
        self.moon_phase_at = page.get_by_test_id("moon-phase-at")
        self.planets_section = page.get_by_test_id("sky-planets")
        self.planets = page.get_by_test_id("sky-planet")
        # N8: the visible planets are ruled rows, the others are pills
        self.planet_list = self.planets_section.locator("ul.sky-planets")
        self.planet_labels = self.planets_section.locator(".sky-planets-labels")
        self.visible_planets = self.planets.and_(page.locator('[data-visible="true"]'))
        self.hidden_planets = self.planets.and_(page.locator('[data-visible="false"]'))
        self.note = page.get_by_test_id("sky-note")
        self.source_link = page.get_by_test_id("sky-source-link")

    def open_night(self, lang: str, datum: str | date) -> "SkyPage":
        """Open ``?datum=...`` (the raw value is percent-encoded, as a browser would)."""
        value = datum.isoformat() if isinstance(datum, date) else datum
        response = self.page.goto(f"{self.path(lang)}?datum={quote(value, safe='')}")
        assert response is not None and response.status == 200, response
        expect(self.root).to_be_visible()
        return self

    def open_twilight(self) -> None:
        """Expand "All twilight times" (closed by default); safe to call twice."""
        expect(self.twilight_details).to_be_visible()
        if self.twilight_details.get_attribute("open") is None:
            self.twilight_summary.click()
        expect(self.twilight_details).to_have_attribute("open", "")

    def shown_date(self) -> str:
        """The night on show as ``YYYY-MM-DD`` (the ``datetime`` of ``sky-date-label``)."""
        return self.date_label.get_attribute("datetime") or ""

    def event(self, kind: str) -> Locator:
        return self.events.and_(self.page.locator(f'[data-kind="{kind}"]'))

    def moon_event(self, kind: str) -> Locator:
        return self.moon_events.and_(self.page.locator(f'[data-kind="{kind}"]'))

    def planet(self, body: str) -> SkyPlanetCard:
        return SkyPlanetCard(self.planets.and_(self.page.locator(f'[data-body="{body}"]')))

    def planet_order(self) -> list[tuple[str, bool]]:
        """``(body, visible)`` in document order."""
        expect(self.planets.first).to_be_visible()
        return [
            (card.get_attribute("data-body") or "", card.get_attribute("data-visible") == "true")
            for card in self.planets.all()
        ]

    def choose_date(self, night: date) -> None:
        """Type a date into the form and submit it; waits for the new address."""
        self.date_input.fill(night.isoformat())
        with self.page.expect_navigation():
            self.date_submit.click()
        expect(self.root).to_be_visible()

    def follow(self, link: Locator) -> None:
        with self.page.expect_navigation():
            link.click()
        expect(self.root).to_be_visible()


class HomeSkyPage(PublicPage):
    """The home page seen through the ``sky-tonight`` block."""

    path_template = "/{lang}/"
    root_testid = "home-hero"

    def __init__(self, page: Page):
        super().__init__(page)
        self.block = page.get_by_test_id("sky-tonight")
        self.moon = page.get_by_test_id("sky-tonight-moon")
        self.planets = page.get_by_test_id("sky-tonight-planets")
        self.darkness = page.get_by_test_id("sky-tonight-darkness")
        self.link = page.get_by_test_id("sky-link")
        self.empty = page.get_by_test_id("sky-tonight-empty")

    def open_sky_page(self) -> SkyPage:
        self.link.click()
        self.page.wait_for_url(lambda url: url.endswith("/nebo/"))
        sky = SkyPage(self.page)
        expect(sky.root).to_be_visible()
        return sky
