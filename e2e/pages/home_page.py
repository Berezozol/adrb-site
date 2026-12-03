import re

from playwright.sync_api import Page, expect


class HomePage:
    LANGUAGES = ("sr", "sr-latn", "en")

    def __init__(self, page: Page):
        self.page = page
        self.hero = page.get_by_test_id("home-hero")
        self.heading = page.get_by_role("heading", level=1)
        self.footer = page.get_by_test_id("site-footer")
        self.theme_toggle = page.get_by_test_id("theme-toggle")
        self.html = page.locator("html")

    def open(self, lang: str = "sr") -> "HomePage":
        self.page.goto(f"/{lang}/")
        expect(self.hero).to_be_visible()
        return self

    def switch_language(self, code: str) -> None:
        assert code in self.LANGUAGES, code
        self.page.get_by_test_id("language-switcher").get_by_test_id(f"lang-{code}").click()
        self.page.wait_for_url(re.compile(rf"/{re.escape(code)}/$"))

    def toggle_theme(self) -> None:
        self.theme_toggle.click()

    def theme(self) -> str | None:
        return self.html.get_attribute("data-theme")

    def hero_text(self) -> str:
        return self.hero.inner_text()

    def html_lang(self) -> str:
        return (self.html.get_attribute("lang") or "").lower()

    def visible_text(self) -> str:
        return self.page.locator("body").inner_text()
