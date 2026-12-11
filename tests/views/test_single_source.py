"""Opening hours and prices come from one source everywhere they are shown (AC-16)."""

from datetime import time

import pytest

from tests.html_helpers import parse
from tests.society_factories import make_hours, make_price

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_summer"),
]

PATHS = [
    "/sr/",
    "/sr/o-drustvu/",
    "/sr/teleskopi/",
    "/sr/cene/",
    "/sr/raspored/",
    "/sr/kontakt/",
]


def _root(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


def _footer_summary(root):
    footer = root.one("site-footer")
    (summary,) = footer.find_all("opening-hours-summary")
    return summary


@pytest.fixture
def hours_and_price():
    return (
        make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0), season="all"),
        make_price(category="observatory", price_rsd=100),
    )


@pytest.mark.parametrize("path", PATHS)
def test_footer_of_every_page_shows_hours_from_the_record(client, hours_and_price, path):
    summary = _footer_summary(_root(client, path))
    assert "Петак и субота" in summary.text
    assert "20:00–22:00" in summary.text


def test_home_visit_facts_show_hours_and_first_ticket_price(client, hours_and_price):
    root = _root(client, "/sr/")
    assert root.find_all("home-visit") == []  # D3: the duplicate block is gone
    facts = root.one("visit-facts")
    assert "Петак и субота, 20:00–22:00 · 100 дин." in facts.text


def test_schedule_page_full_hours_show_the_record(client, hours_and_price):
    block = _root(client, "/sr/raspored/").one("opening-hours")
    assert "Петак и субота" in block.text
    assert "20:00–22:00" in block.text


def test_prices_page_shows_the_price(client, hours_and_price):
    (table,) = _root(client, "/sr/cene/").find_all("price-table")
    assert "100 дин." in table.text


@pytest.mark.parametrize("path", PATHS)
def test_footer_links_to_schedule_and_prices_on_every_page(client, hours_and_price, path):
    footer = _root(client, path).one("site-footer")
    links = {n.get("href"): n.text for n in footer.find_all(tag="a")}
    assert links["/sr/raspored/"] == "Цео распоред"
    assert links["/sr/cene/"] == "Све цене"


@pytest.mark.parametrize("path", PATHS)
def test_footer_has_no_prices(client, hours_and_price, path):
    footer = _root(client, path).one("site-footer")
    assert "100 дин." not in footer.text
    assert footer.find_all("price-table") == []


def test_saving_changed_hours_and_price_updates_every_place_immediately(client, hours_and_price):
    hours, price = hours_and_price
    for path in PATHS:  # warm any cache a page might (wrongly) keep
        _root(client, path)
    hours.opens_at = time(20, 30)
    hours.save()
    price.price_rsd = 150
    price.save()
    for path in PATHS:
        footer = _footer_summary(_root(client, path))
        assert "20:30–22:00" in footer.text, path
        assert "20:00–22:00" not in footer.text, path
    facts = _root(client, "/sr/").one("visit-facts")
    assert "Петак и субота, 20:30–22:00 · 150 дин." in facts.text
    assert "20:00–22:00" not in facts.text
    assert "100 дин." not in facts.text
    assert "20:30–22:00" in _root(client, "/sr/raspored/").one("opening-hours").text
    (table,) = _root(client, "/sr/cene/").find_all("price-table")
    assert "150 дин." in table.text
    assert "100 дин." not in table.text


def test_changed_hours_are_visible_in_english_and_latin_too(client, hours_and_price):
    hours, _price = hours_and_price
    hours.opens_at = time(20, 30)
    hours.save()
    en = _footer_summary(_root(client, "/en/kontakt/"))
    assert "Friday and Saturday" in en.text
    assert "20:30–22:00" in en.text
    latn = _footer_summary(_root(client, "/sr-latn/"))
    assert "Petak i subota" in latn.text


def test_footer_without_hours_shows_empty_state_with_phone(client):
    footer = _root(client, "/sr/").one("site-footer")
    empty = footer.one("hours-empty")
    assert "011 303-2133" in empty.text


def test_home_without_prices_shows_no_price_empty_state(client):
    make_hours()
    root = _root(client, "/sr/")
    assert root.find_all("prices-empty") == []


def test_repeated_price_note_is_shown_once_in_the_plaque_and_follows_the_record(client):
    first = make_price(category="observatory", name_sr="Одрасли", note_sr="Проверите телефоном")
    second = make_price(
        category="groups", name_sr="Групе", note_sr="Проверите телефоном", price_rsd=200
    )
    root = _root(client, "/sr/cene/")
    assert root.one("prices-common-note").text == "Проверите телефоном"
    assert all("Проверите телефоном" not in t.text for t in root.find_all("price-table"))
    for item in (first, second):
        item.note_sr = "Позовите унапред"
        item.save()
    root = _root(client, "/sr/cene/")
    assert root.one("prices-common-note").text == "Позовите унапред"
    assert "Проверите телефоном" not in root.text
