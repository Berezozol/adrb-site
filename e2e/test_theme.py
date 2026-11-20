"""Theme toggle switches <html data-theme> and the choice survives a reload."""

from playwright.sync_api import expect

from pages.home_page import HomePage


def _other(theme: str) -> str:
    return "dark" if theme == "light" else "light"


def test_theme_toggle_changes_data_theme(page):
    home = HomePage(page).open("sr")
    initial = home.theme()
    assert initial in ("light", "dark")

    home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", _other(initial))

    home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", initial)


def test_theme_choice_persists_after_reload(page):
    home = HomePage(page).open("sr")
    chosen = _other(home.theme())
    home.toggle_theme()
    expect(home.html).to_have_attribute("data-theme", chosen)

    page.reload()
    expect(home.hero).to_be_visible()
    expect(home.html).to_have_attribute("data-theme", chosen)
