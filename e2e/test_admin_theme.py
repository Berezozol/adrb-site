"""Translation tabs and the rich text editor fit the admin theme in both themes (AC-13, AC-14).

Styles are asserted on computed values (spec 6.6): the effective background is dark/light enough
and the text keeps a readable contrast. "In Unfold's style" as a whole is judged on screenshots.
"""

import pytest
from playwright.sync_api import expect

from pages.admin_pages import (
    RICH_TEXT_BUTTON,
    AdminLoginPage,
    EventChangeForm,
    PostChangeForm,
    computed_style,
    expect_admin_theme,
    luminance,
    text_contrast,
    use_admin_theme,
)

THEMES = ["light", "dark"]
DARK_MAX_LUMINANCE = 0.2
LIGHT_MIN_LUMINANCE = 0.7
MIN_CONTRAST = 4.5
CONTAINERS = ["[role=tablist]", "div[role=tabpanel]", ".prose-editor"]


def _assert_surface(label: str, style: dict, theme: str) -> None:
    lum = luminance(style["background"])
    if theme == "dark":
        assert lum <= DARK_MAX_LUMINANCE, f"{label}: background {style['background']} is not dark"
    else:
        assert lum >= LIGHT_MIN_LUMINANCE, f"{label}: background {style['background']} is not light"
    ratio = text_contrast(style)
    assert ratio >= MIN_CONTRAST, f"{label}: text contrast {ratio:.2f} < {MIN_CONTRAST}"


def _signed_in_event_form(page, volunteer, theme: str) -> EventChangeForm:
    use_admin_theme(page, theme)
    AdminLoginPage(page).log_in(*volunteer)
    form = EventChangeForm(page).open_add()
    expect_admin_theme(page, theme)
    return form


@pytest.mark.parametrize("theme", THEMES)
def test_translation_tabs_follow_the_theme(page, volunteer, theme):
    form = _signed_in_event_form(page, volunteer, theme)
    form.open_translation_tab("description", "en")

    active = form.tab_item("description", "en")
    inactive = form.tab_item("description", "sr")
    expect(inactive).to_have_attribute("aria-selected", "false")
    active_style = computed_style(active)
    inactive_style = computed_style(inactive)
    _assert_surface("active tab", active_style, theme)
    _assert_surface("inactive tab", inactive_style, theme)
    _assert_surface("active tab link", computed_style(form.tab("description", "en")), theme)
    _assert_surface("inactive tab link", computed_style(form.tab("description", "sr")), theme)
    _assert_surface("tab panel", computed_style(form.tab_panel("description", "en")), theme)

    def look(item, link) -> tuple:
        """Background, border and font weight of a tab item and of its link."""
        return tuple(
            (style["background"], style["border"], style["fontWeight"])
            for style in (computed_style(item), computed_style(link))
        )

    assert look(active, form.tab("description", "en")) != look(
        inactive, form.tab("description", "sr")
    ), "the active tab looks like an inactive one"

    body_font = computed_style(page.locator("body"))["fontFamily"]
    for tab in (active, inactive):
        assert computed_style(tab)["fontFamily"] == body_font
    assert computed_style(form.tab("description", "en"))["fontFamily"] == body_font


@pytest.mark.parametrize("theme", THEMES)
def test_rich_text_editor_follows_the_theme(page, volunteer, theme):
    form = _signed_in_event_form(page, volunteer, theme)
    for language in ("sr", "en"):
        form.open_translation_tab("description", language)
        editor = form.rich_text_editor("description", language)
        menubar = form.rich_text_menubar("description", language)
        expect(editor).to_be_visible()
        expect(menubar).to_be_visible()

        _assert_surface(f"editor area ({language})", computed_style(editor), theme)
        _assert_surface(f"editor toolbar ({language})", computed_style(menubar), theme)
        buttons = menubar.locator(f"{RICH_TEXT_BUTTON}:not([disabled])")
        assert buttons.count() > 0
        for index in range(buttons.count()):
            _assert_surface(
                f"toolbar button {index} ({language})", computed_style(buttons.nth(index)), theme
            )


@pytest.mark.parametrize("theme", THEMES)
def test_tabs_and_editor_pass_the_axe_contrast_rule(page, volunteer, run_axe, theme):
    form = _signed_in_event_form(page, volunteer, theme)
    form.open_translation_tab("description", "en")
    expect(form.rich_text_editor("description", "en")).to_be_visible()

    violations = run_axe(
        context={"include": [[sel] for sel in CONTAINERS]}, rules=["color-contrast"]
    )

    assert not violations, "\n".join(
        f"{v['id']}: " + "; ".join(n["html"][:120] for n in v["nodes"]) for v in violations
    )


def test_text_typed_in_each_language_tab_is_saved_in_the_dark_theme(page, volunteer):
    use_admin_theme(page, "dark")
    AdminLoginPage(page).log_in(*volunteer)
    form = PostChangeForm(page).open_add()
    expect_admin_theme(page, "dark")

    form.fill_post(
        title_sr="Тамна тема",
        title_en="Dark theme",
        body_sr="Обичан ",
        bold_sr="подебљан",
    )
    form.fill_rich_text("body", "en", "English body")
    form.save()

    from apps.blog.models import Post

    post = Post.objects.get(title_sr="Тамна тема")
    assert "<strong>подебљан</strong>" in post.body_sr
    assert "English body" in post.body_en
    assert "подебљан" not in post.body_en
    assert "<strong>" not in post.body_en
