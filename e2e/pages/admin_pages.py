"""Page objects for the Django admin screens used by the volunteer scenario."""

import re
from datetime import datetime

from playwright.sync_api import Page, expect

# Rich text widget (django-prose-editor, ProseMirror): the editable area is the contenteditable
# element inside the nearest ancestor of the textarea that contains one.
RICH_TEXT_WRAPPER = "xpath=ancestor::*[.//*[@contenteditable='true']][1]"
RICH_TEXT_EDITABLE = "[contenteditable='true']"
BOLD_SHORTCUT = "Control+b"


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

    def open_translation_tab(self, name: str, language: str) -> None:
        self.page.locator(f"a[href='#tab_id_{name}_{language}']").click()

    def rich_text_editor(self, name: str, language: str):
        """The editable area of the rich text widget behind ``textarea#id_<name>_<language>``."""
        textarea = self.field(f"{name}_{language}")
        return textarea.locator(RICH_TEXT_WRAPPER).locator(RICH_TEXT_EDITABLE).first

    def fill_rich_text(
        self, name: str, language: str, text: str, *, bold: str | None = None
    ) -> None:
        """Type ``text`` (then ``bold`` with Ctrl+B toggled on) into a rich text field's tab."""
        self.open_translation_tab(name, language)
        editor = self.rich_text_editor(name, language)
        expect(editor).to_be_visible()
        editor.click()
        editor.press_sequentially(text)
        expect(editor).to_contain_text(text)
        if bold:
            self.page.keyboard.press(BOLD_SHORTCUT)
            editor.press_sequentially(bold)
            self.page.keyboard.press(BOLD_SHORTCUT)
            expect(editor.locator("strong")).to_contain_text(bold)

    def set_datetime(self, name: str, local: datetime) -> None:
        """Fill the split date/time widget (``#id_<name>_0`` / ``_1``) with local Belgrade time."""
        self.field(f"{name}_0").fill(local.strftime("%Y-%m-%d"))
        self.field(f"{name}_1").fill(local.strftime("%H:%M:%S"))

    def pick_autocomplete(self, name: str, query: str, option: str) -> None:
        """Choose ``option`` in an admin autocomplete (select2) field such as ``tags``."""
        container = self.field(name).locator(
            "xpath=following-sibling::span[contains(@class,'select2')]"
        )
        container.click()
        self.page.locator("input.select2-search__field").last.fill(query)
        self.page.get_by_role("option", name=option).click()

    def save(self) -> None:
        self.save_button.click()
        self.page.wait_for_url(re.compile(rf"{re.escape(self.base)}/$"))
        expect(self.page.locator("ul.messagelist li.success")).to_be_visible()


class EventChangeForm(AdminChangeForm):
    def __init__(self, page: Page):
        super().__init__(page, "events", "event")

    def fill_event(
        self,
        *,
        title_sr: str,
        title_en: str,
        start: datetime,
        end: datetime,
        status: str = "published",
        kind: str = "lecture",
        description_sr: str | None = None,
    ) -> None:
        self.fill_translated("title", "sr", title_sr)
        self.fill_translated("title", "en", title_en)
        self.select("kind", kind)
        self.select("status", status)
        self.set_datetime("starts_at", start)
        self.set_datetime("ends_at", end)
        if description_sr:
            self.fill_rich_text("description", "sr", description_sr)


class PostChangeForm(AdminChangeForm):
    def __init__(self, page: Page):
        super().__init__(page, "blog", "post")

    def fill_post(
        self,
        *,
        title_sr: str,
        title_en: str,
        body_sr: str,
        bold_sr: str | None = None,
        status: str = "published",
        kind: str = "news",
        tag: tuple[str, str] | None = None,
    ) -> None:
        """``tag`` is ``(search query, option text)`` of an existing tag."""
        self.fill_translated("title", "sr", title_sr)
        self.fill_translated("title", "en", title_en)
        self.select("kind", kind)
        self.select("status", status)
        self.fill_rich_text("body", "sr", body_sr, bold=bold_sr)
        if tag:
            self.pick_autocomplete("tags", *tag)
