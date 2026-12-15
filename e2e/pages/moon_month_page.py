"""Page object of the "Moon phases" block of ``/<lang>/nebo/`` (spec 2026-12-15, AC-23..AC-26)."""

from datetime import date

from playwright.sync_api import Locator, Page, expect

from pages.sky_pages import SkyPage

# Records every value of data-moon-month-state (also the short-lived ones) into window.__states.
STATE_RECORDER = """
window.__states = [];
new MutationObserver((records) => {
  for (const r of records) window.__states.push(r.target.getAttribute('data-moon-month-state'));
}).observe(document, {subtree: true, attributes: true, attributeFilter: ['data-moon-month-state']});
"""


class MoonMonth(SkyPage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.block = page.get_by_test_id("moon-month")
        self.days = page.get_by_test_id("moon-day")
        self.buttons = page.locator("button[data-testid='moon-day']")
        self.big = page.get_by_test_id("moon-month-big")
        self.big_path = page.get_by_test_id("moon-month-big-path")
        self.caption = page.get_by_test_id("moon-month-caption")
        self.strip = page.get_by_test_id("moon-strip")
        self.phase_items = page.get_by_test_id("moon-phase-item")

    def open(self, lang: str = "sr"):
        self.page.goto(self.path(lang))
        expect(self.block).to_be_visible()
        return self

    def wait_interactive(self) -> None:
        """The script has turned the 30 days into buttons."""
        expect(self.buttons).to_have_count(30)

    def day(self, night: date) -> Locator:
        return self.page.locator(f"[data-testid='moon-day'][data-date='{night.isoformat()}']")

    def day_path(self, night: date) -> Locator:
        return self.day(night).get_by_test_id("moon-day-path")

    def recorded_states(self) -> list[str]:
        return self.page.evaluate("window.__states")
