"""Scenario 3: switching sr -> sr-latn -> en on the home page, a list page, an event and a post."""

import re

from playwright.sync_api import expect

from pages.blog_pages import BlogPostPage
from pages.events_pages import EventDetailPage
from pages.home_page import HomePage
from pages.society_pages import TelescopesPage

CYRILLIC = re.compile(r"[Ѐ-ӿ]")


def test_language_switch_sr_to_latin_to_en_and_back(page):
    home = HomePage(page).open("sr")
    assert home.html_lang() == "sr"
    expect(home.heading).to_have_text("Петком и суботом, кад је ведро, отварамо телескоп за све")
    expect(home.footer).to_contain_text("Руђер Бошковић")

    home.switch_language("sr-latn")
    expect(page).to_have_url(re.compile(r"/sr-latn/$"))
    assert home.html_lang() == "sr-latn"
    expect(home.heading).to_have_text("Petkom i subotom, kad je vedro, otvaramo teleskop za sve")
    expect(home.footer).to_contain_text("Ruđer Bošković")
    assert not CYRILLIC.search(home.visible_text()), "Cyrillic found on the Latin page"

    home.switch_language("en")
    expect(page).to_have_url(re.compile(r"/en/$"))
    assert home.html_lang() == "en"
    expect(home.heading).to_have_text(
        "Fridays and Saturdays, when the sky is clear, we open the telescope for everyone"
    )
    expect(home.footer).to_contain_text("Astronomical Society")

    home.switch_language("sr")
    expect(page).to_have_url(re.compile(r"/sr/$"))
    assert home.html_lang() == "sr"
    expect(home.heading).to_have_text("Петком и суботом, кад је ведро, отварамо телескоп за све")
    expect(home.footer).to_contain_text("Руђер Бошковић")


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


def test_language_switch_on_an_event_keeps_the_slug(page, lecture_event):
    event_page = EventDetailPage(page, lecture_event.slug).open("sr")
    assert event_page.html_lang() == "sr"
    expect(event_page.heading).to_have_text("Предавање: Марс")

    event_page.switch_language("sr-latn")
    expect(page).to_have_url(re.compile(rf"/sr-latn/dogadjaji/{lecture_event.slug}/$"))
    assert event_page.html_lang() == "sr-latn"
    expect(event_page.heading).to_have_text("Predavanje: Mars")
    assert not CYRILLIC.search(event_page.visible_text()), "Cyrillic found on the Latin page"

    event_page.switch_language("en")
    expect(page).to_have_url(re.compile(rf"/en/dogadjaji/{lecture_event.slug}/$"))
    assert event_page.html_lang() == "en"
    expect(event_page.heading).to_have_text("Lecture: Mars")


def test_language_switch_on_a_post_keeps_the_slug(page, events_blog_content):
    post_page = BlogPostPage(page, events_blog_content.post_slug).open("sr")
    assert post_page.html_lang() == "sr"
    expect(post_page.heading).to_have_text("Нови телескоп")

    post_page.switch_language("sr-latn")
    expect(page).to_have_url(re.compile(rf"/sr-latn/blog/{events_blog_content.post_slug}/$"))
    assert post_page.html_lang() == "sr-latn"
    expect(post_page.heading).to_have_text("Novi teleskop")
    assert not CYRILLIC.search(post_page.visible_text()), "Cyrillic found on the Latin page"

    post_page.switch_language("en")
    expect(page).to_have_url(re.compile(rf"/en/blog/{events_blog_content.post_slug}/$"))
    assert post_page.html_lang() == "en"
    expect(post_page.heading).to_have_text("New telescope")
