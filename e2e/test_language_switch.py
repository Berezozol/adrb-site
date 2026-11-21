"""Scenario 3: switching sr -> sr-latn -> en on the home page."""

import re

from playwright.sync_api import expect

from pages.home_page import HomePage
from pages.society_pages import TelescopesPage

CYRILLIC = re.compile(r"[Ѐ-ӿ]")


def test_language_switch_sr_to_latin_to_en_and_back(page):
    home = HomePage(page).open("sr")
    assert home.html_lang() == "sr"
    expect(home.hero).to_contain_text("Руђер Бошковић")

    home.switch_language("sr-latn")
    expect(page).to_have_url(re.compile(r"/sr-latn/$"))
    assert home.html_lang() == "sr-latn"
    expect(home.hero).to_contain_text("Ruđer Bošković")
    assert not CYRILLIC.search(home.visible_text()), "Cyrillic found on the Latin page"

    home.switch_language("en")
    expect(page).to_have_url(re.compile(r"/en/$"))
    assert home.html_lang() == "en"
    expect(home.hero).to_contain_text("Astronomical Society")

    home.switch_language("sr")
    expect(page).to_have_url(re.compile(r"/sr/$"))
    assert home.html_lang() == "sr"
    expect(home.hero).to_contain_text("Руђер Бошковић")


def test_language_switch_on_telescopes_keeps_the_page(page, society_content):
    telescopes = TelescopesPage(page).open("sr")
    assert telescopes.html_lang() == "sr"
    expect(telescopes.cards.first).to_contain_text("Рефрактор 102")

    telescopes.switch_language("sr-latn")
    expect(page).to_have_url(re.compile(r"/sr-latn/teleskopi/$"))
    assert telescopes.html_lang() == "sr-latn"
    expect(telescopes.root).to_be_visible()
    assert not CYRILLIC.search(telescopes.visible_text()), "Cyrillic found on the Latin page"

    telescopes.switch_language("en")
    expect(page).to_have_url(re.compile(r"/en/teleskopi/$"))
    assert telescopes.html_lang() == "en"
    expect(telescopes.cards.first).to_contain_text("Refractor 102")
