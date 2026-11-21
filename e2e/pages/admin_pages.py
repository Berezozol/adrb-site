"""Page objects for the Django admin screens used by the volunteer scenario."""

import re

from playwright.sync_api import Page, expect


class AdminLoginPage:
    def __init__(self, page: Page):
        self.page = page

    def log_in(self, username: str, password: str) -> None:
        self.page.goto("/admin/login/")
        self.page.locator("#id_username").fill(username)
        self.page.locator("#id_password").fill(password)
        self.page.locator("input[type=submit]").click()
        self.page.wait_for_url(re.compile(r"/admin/$"))


class AdminChangeForm:
    """A model add/change form: fields by ``#id_<field>``, translation tabs by language."""

    def __init__(self, page: Page, app: str, model: str):
        self.page = page
        self.base = f"/admin/{app}/{model}"

    def open_change(self, pk: int) -> "AdminChangeForm":
        self.page.goto(f"{self.base}/{pk}/change/")
        expect(self.save_button).to_be_visible()
        return self

    def open_add(self) -> "AdminChangeForm":
        self.page.goto(f"{self.base}/add/")
        expect(self.save_button).to_be_visible()
        return self

    @property
    def save_button(self):
        return self.page.locator("input[name='_save']")

    def field(self, name: str):
        return self.page.locator(f"#id_{name}")

    def fill(self, name: str, value: str) -> None:
        self.field(name).fill(value)

    def select(self, name: str, value: str) -> None:
        self.field(name).select_option(value)

    def fill_translated(self, name: str, language: str, value: str) -> None:
        """Fill ``<name>_<language>`` after opening its modeltranslation tab."""
        self.page.locator(f"a[href='#tab_id_{name}_{language}']").click()
        field = self.field(f"{name}_{language}")
        expect(field).to_be_visible()
        field.fill(value)

    def save(self) -> None:
        self.save_button.click()
        self.page.wait_for_url(re.compile(rf"{re.escape(self.base)}/$"))
        expect(self.page.locator("ul.messagelist li.success")).to_be_visible()
