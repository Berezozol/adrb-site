"""Page objects for the Django admin (Unfold theme) screens.

Selectors follow the spec 6.3: Django field ids, ``name`` attributes, ARIA roles and the
classes of libraries (jQuery UI tabs, django-prose-editor, select2). Utility classes of the
theme (Tailwind) are never used, so a theme update does not break the tests.
"""

import re
from datetime import date, datetime
from typing import Literal

from playwright.sync_api import BrowserContext, Locator, Page, expect

# Rich text widget (django-prose-editor, ProseMirror): ``div.prose-editor`` wraps the textarea,
# the button panel and the editable area. Chained locators match relative to their scope, so the
# widget is found first and the parts are looked up inside it.
RICH_TEXT_WRAPPER = (
    "xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '), ' prose-editor ')][1]"
)
RICH_TEXT_EDITABLE = ".ProseMirror[contenteditable='true']"
RICH_TEXT_MENUBAR = ".prose-menubar"
RICH_TEXT_BUTTON = ".prose-menubar__button"
BOLD_SHORTCUT = "Control+b"
LANGUAGE_COOKIE = "django_language"
DEFAULT_ADMIN_LANGUAGE = "sr"

Theme = Literal["light", "dark"]


def set_admin_language(context: BrowserContext, base_url: str, language: str) -> None:
    """Pin the admin language (``/admin/`` is outside i18n_patterns) with the Django cookie."""
    context.add_cookies([{"name": LANGUAGE_COOKIE, "value": language, "url": base_url}])


def admin_language(page: Page) -> str:
    """The language the admin of this browser context renders in (cookie, else the default)."""
    for cookie in page.context.cookies():
        if cookie["name"] == LANGUAGE_COOKIE:
            return cookie["value"]
    return DEFAULT_ADMIN_LANGUAGE


def use_admin_theme(
    page: Page, theme: Theme, *, via: Literal["media", "storage"] = "media"
) -> None:
    """Select the admin theme before the first admin page is opened.

    Unfold follows the system scheme by default (``html.dark`` marks the dark theme), so the
    primary way is ``emulate_media``. ``via="storage"`` is the fallback: Unfold's own choice,
    kept in ``localStorage['adminTheme']`` as a JSON string.
    """
    if via == "media":
        page.emulate_media(color_scheme=theme)
    else:
        page.add_init_script(f"localStorage.setItem('adminTheme', '\"{theme}\"')")


def expect_admin_theme(page: Page, theme: Theme) -> None:
    """Wait until the page really renders in ``theme`` (``html.dark`` present or absent)."""
    html = page.locator("html")
    if theme == "dark":
        expect(html).to_have_class(re.compile(r"(^|\s)dark(\s|$)"))
    else:
        expect(html).not_to_have_class(re.compile(r"(^|\s)dark(\s|$)"))


def admin_success_text(model, obj, *, added: bool, language: str = DEFAULT_ADMIN_LANGUAGE) -> str:
    """The success message Django shows after saving ``obj``, from Django's catalog.

    ``model`` is the model class (its verbose name is translated), ``obj`` the saved instance or
    its display text; both are rendered under ``language`` like the admin request does.
    """
    from django.utils import translation

    with translation.override(language):
        template = _success_template(added)
        label = obj if isinstance(obj, str) else str(obj)
        return template.format(name=str(model._meta.verbose_name), obj=label)


def _success_template(added: bool) -> str:
    from django.utils.translation import gettext

    if added:
        return gettext("The {name} “{obj}” was added successfully.")
    return gettext("The {name} “{obj}” was changed successfully.")


def _success_pattern(model, *, added: bool, language: str) -> re.Pattern[str]:
    """Regex of the success message for any object (the object label is ``.+``)."""
    marker = "@@OBJ@@"
    text = admin_success_text(model, marker, added=added, language=language)
    before, after = text.split(marker)
    return re.compile(re.escape(before) + r".+" + re.escape(after))


class AdminLoginPage:
    def __init__(self, page: Page):
        self.page = page
        self.form = page.locator("form#login-form")
        self.submit_button = page.locator("form#login-form [type=submit]")

    def open(self, next_path: str | None = None) -> "AdminLoginPage":
        self.page.goto("/admin/login/" + (f"?next={next_path}" if next_path else ""))
        expect(self.form).to_be_visible()
        return self

    def submit(self, username: str, password: str) -> None:
        """Fill and submit the login form that is already open."""
        self.page.locator("#id_username").fill(username)
        self.page.locator("#id_password").fill(password)
        self.submit_button.click()

    def log_in(self, username: str, password: str, *, landing: str = "/admin/") -> None:
        """Open ``/admin/login/``, sign in and wait for ``landing`` (the admin index by default)."""
        self.open()
        self.submit(username, password)
        self.page.wait_for_url(re.compile(rf"{re.escape(landing)}$"))


# The sidebar of the admin is hidden below this width (Unfold's own breakpoint, 2xl).
ADMIN_SIDEBAR_MIN_WIDTH = 1536


class AdminShell:
    """The admin frame: sidebar menu (visible from ``ADMIN_SIDEBAR_MIN_WIDTH``) and user menu."""

    def __init__(self, page: Page):
        self.page = page
        self.sidebar = page.locator("#nav-sidebar-apps")
        self.logout_button = page.locator("form#logout-form button[type=submit]")

    def menu_link(self, name: str) -> Locator:
        """A model link of the sidebar by its exact text (``id=link-<app>-<model>``).

        Section titles (*Догађаји*, *Блог*) are links too, to the app index; they are skipped.
        """
        return self.sidebar.locator("a[id^='link-']").get_by_text(name, exact=True)

    def open_menu_item(self, name: str) -> None:
        """Click a sidebar link and wait for the change list it leads to."""
        self.menu_link(name).click()
        self.page.wait_for_url(re.compile(r"/admin/\w+/\w+/$"))

    def click_add(self) -> None:
        """Click the add link of the change list (its text starts with *Додај* / *Add*)."""
        link = self.page.locator("a[href$='/add/']").filter(has_text=re.compile(r"Додај|Add"))
        link.first.click()
        self.page.wait_for_url(re.compile(r"/add/$"))

    def log_out(self, username: str) -> None:
        """Open the user menu (the user's name at the bottom of the sidebar), press log-out."""
        self.page.locator("#nav-sidebar").get_by_text(username, exact=True).click()
        self.logout_button.click()


class AdminChangeForm:
    """A model add/change form: fields by ``#id_<field>``, translation tabs by language."""

    def __init__(self, page: Page, app: str, model: str):
        from django.apps import apps

        self.page = page
        self.base = f"/admin/{app}/{model}"
        self.model = apps.get_model(app, model)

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
        # A <button form="..."> outside the <form> in Unfold: no tag in the selector.
        return self.page.locator("[name='_save']")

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

    def tab(self, name: str, language: str) -> Locator:
        """The link of the modeltranslation tab of ``<name>_<language>``."""
        return self.page.locator(f"a[href='#tab_id_{name}_{language}']")

    def tab_item(self, name: str, language: str) -> Locator:
        """The ``li[role=tab]`` holding that link (``aria-selected`` lives on it, not the link)."""
        return self.page.locator("li[role=tab]").filter(has=self.tab(name, language))

    def tab_panel(self, name: str, language: str) -> Locator:
        return self.page.locator(f"div[role=tabpanel][id='tab_id_{name}_{language}']")

    def open_translation_tab(self, name: str, language: str) -> None:
        self.tab(name, language).click()
        expect(self.tab_item(name, language)).to_have_attribute("aria-selected", "true")

    def _rich_text_widget(self, name: str, language: str) -> Locator:
        return self.field(f"{name}_{language}").locator(RICH_TEXT_WRAPPER)

    def rich_text_editor(self, name: str, language: str) -> Locator:
        """The editable area of the rich text widget behind ``textarea#id_<name>_<language>``."""
        return self._rich_text_widget(name, language).locator(RICH_TEXT_EDITABLE).first

    def rich_text_menubar(self, name: str, language: str) -> Locator:
        """The button panel of the rich text widget."""
        return self._rich_text_widget(name, language).locator(RICH_TEXT_MENUBAR).first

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

    def save(self, *, lands_on: Literal["list", "change"] = "list") -> None:
        """Save and confirm success: the redirect target plus Django's message from its catalog.

        The message text comes from the Django catalog under the language of this browser
        context, so the check does not depend on the theme's markup. ``lands_on="change"`` is for
        forms that go on to the change page (the user admin).
        """
        added = self.page.url.rstrip("/").endswith("/add")
        language = admin_language(self.page)
        self.save_button.click()
        target = rf"{re.escape(self.base)}/$" if lands_on == "list" else r"/\d+/change/$"
        self.page.wait_for_url(re.compile(target))
        message = _success_pattern(self.model, added=added, language=language)
        expect(self.page.locator("li").filter(has_text=message)).to_be_visible()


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

    # --- stage R4: the author, the observing night and the photo inline -----------------------

    def fill_observing_night(self, night: date) -> None:
        self.fill("observed_night", night.isoformat())

    def add_photo_form(self) -> None:
        """Click the inline's "add another" link (the first form is there from the start)."""
        self.page.locator("#observation_photos-group a.add-row").click()

    def _fill_inline_translated(self, name: str, language: str, value: str) -> None:
        """Forms added by the "add" link have every language visible, without tabs."""
        if self.tab(name, language).count():
            self.fill_translated(name, language, value)
        else:
            self.fill(f"{name}_{language}", value)

    def fill_photo(
        self,
        index: int,
        *,
        image: dict,
        alt_sr: str,
        credit_sr: str,
        caption_sr: str = "",
        alt_en: str = "",
        credit_en: str = "",
    ) -> None:
        """Fill photo form ``index``; ``image`` is a Playwright file payload."""
        prefix = f"observation_photos-{index}"
        self.page.locator(f"#id_{prefix}-image").set_input_files(image)
        values = {
            "alt": {"sr": alt_sr, "en": alt_en},
            "caption": {"sr": caption_sr, "en": ""},
            "credit": {"sr": credit_sr, "en": credit_en},
        }
        for name, by_language in values.items():
            for language, value in by_language.items():
                if value:
                    self._fill_inline_translated(f"{prefix}-{name}", language, value)
        self.field(f"{prefix}-sort_order").fill(str(index))


class UserAdminForm(AdminChangeForm):
    """Add and change forms of ``auth.User`` plus the separate change-password page."""

    def __init__(self, page: Page):
        super().__init__(page, "auth", "user")

    def create(self, username: str, password: str) -> None:
        """Fill the add form (name, password twice) and save; the change form opens next."""
        self.open_add()
        self.fill("username", username)
        self.fill("password1", password)
        self.fill("password2", password)
        self.save(lands_on="change")

    def allow_admin_login(self) -> None:
        """Tick *staff status* on the change form and save (only staff can enter the admin)."""
        self.field("is_staff").check()
        self.save()

    def change_password(self, pk: int, password: str) -> None:
        """Set a new password through the admin's own form (it ends on the change form)."""
        self.page.goto(f"{self.base}/{pk}/password/")
        self.field("password1").fill(password)
        self.field("password2").fill(password)
        self.page.locator("form#user_form [type=submit]").click()
        self.page.wait_for_url(re.compile(rf"{re.escape(self.base)}/{pk}/change/$"))


# --- computed style probe (spec 6.6) -------------------------------------------------------

_STYLE_PROBE_JS = """
el => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 1;
  const ctx = canvas.getContext('2d', {willReadFrequently: true});
  // The canvas turns any CSS color (oklch, color-mix, ...) into 8-bit sRGB.
  const rgba = value => {
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = '#000';
    ctx.fillStyle = value;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const layers = [];
  for (let n = el; n; n = n.parentElement) {
    const layer = rgba(getComputedStyle(n).backgroundColor);
    if (layer[3] > 0) {
      layers.push(layer);
      if (layer[3] >= 1) break;
    }
  }
  let bg = [255, 255, 255];
  for (const [r, g, b, a] of layers.reverse()) {
    bg = [r * a + bg[0] * (1 - a), g * a + bg[1] * (1 - a), b * a + bg[2] * (1 - a)];
  }
  const cs = getComputedStyle(el);
  return {
    background: bg,
    color: rgba(cs.color),
    fontFamily: cs.fontFamily,
    fontWeight: cs.fontWeight,
    border: [cs.borderTopWidth, cs.borderTopStyle, rgba(cs.borderTopColor)],
  };
}
"""


def computed_style(locator: Locator) -> dict:
    """Effective background (composited over ancestors), text color, font and border."""
    return locator.evaluate(_STYLE_PROBE_JS)


def luminance(rgb) -> float:
    """WCAG 2.x relative luminance of an ``[r, g, b]`` color (0-255)."""

    def channel(value: float) -> float:
        c = value / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(v) for v in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def text_contrast(style: dict) -> float:
    """Contrast ratio of the text color (alpha applied) against the effective background."""
    *rgb, alpha = style["color"]
    background = style["background"]
    text = [c * alpha + b * (1 - alpha) for c, b in zip(rgb, background, strict=True)]
    lighter, darker = sorted((luminance(text), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)
