"""The visitor's way on the home page, the contact page and the ends of the sky pages
(critique fixes, stage E2: AC-33, AC-36, AC-37, AC-41).

Conditions: H (the observatory on Fridays and Saturdays from 20:00), S (phone, e-mail), the
moments T1 (Thursday 2026-12-10 16:00) and T3 (Monday 2026-12-07 10:00). The Serbian strings are
those of section 6.8 of the specification.
"""

from __future__ import annotations

import html
import re
from datetime import UTC, date, datetime

import pytest
import time_machine

from apps.society.models import OpeningHours
from tests.html_helpers import (
    Node,
    by_class,
    classes,
    find_by_id,
    href_of,
    parse,
    raw_text,
)
from tests.sky_factories import (
    PHONE_HREF,
    T1,
    T3,
    make_cover,
    make_observatory_hours,
    make_site_settings,
)
from tests.society_factories import make_price

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

THU, FRI, SAT = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)
FRIDAY_AFTERNOON = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)  # Friday 16:00 Belgrade


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def _set_address(address: str) -> None:
    from apps.core.models import SiteSettings

    row = SiteSettings.load()
    row.address_sr = address
    row.address_en = address
    row.save()


def get(client, path: str, at: datetime = T1) -> str:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return response.content.decode()


def fetch(client, path: str, at: datetime = T1) -> Node:
    return parse(get(client, path, at))


def path_of(href: str) -> str:
    return href.removeprefix("http://testserver")


# --- AC-33: the answer card has a call button and a directions button ---------------------------


def answer(client, lang: str = "sr") -> Node:
    return fetch(client, f"/{lang}/").one("visit-answer")


@pytest.mark.parametrize(
    ("lang", "sub"),
    [
        ("sr", "Време и цене проверите телефоном пре доласка"),
        ("sr-latn", "Vreme i cene proverite telefonom pre dolaska"),
        ("en", "Check the time and prices by phone before you come"),
    ],
)
def test_home_answer_sub_line_is_plain_text_without_a_link(client, lang, sub):
    (line,) = by_class(answer(client, lang), "sub", "p")
    assert line.text == sub
    assert line.find_all(tag="a") == []


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Позовите: 011 303-2133"),
        ("sr-latn", "Pozovite: 011 303-2133"),
        ("en", "Call us: 011 303-2133"),
    ],
)
def test_home_answer_has_a_call_button_with_the_society_phone(client, lang, text):
    card = answer(client, lang)
    call = card.one("visit-call")
    assert call.tag == "a"
    assert href_of(call) == PHONE_HREF
    assert call.text == text
    assert "btn" in classes(call)
    assert "secondary" not in classes(call)


@pytest.mark.parametrize(
    ("lang", "text"), [("sr", "Адреса и контакт"), ("en", "Address and contact")]
)
def test_home_answer_directions_button_is_secondary_and_leads_to_the_contact_page(
    client, lang, text
):
    card = answer(client, lang)
    directions = card.one("visit-directions")
    assert directions.tag == "a"
    assert directions.text == text
    assert {"btn", "secondary"} <= set(classes(directions))
    assert path_of(href_of(directions)) == f"/{lang}/kontakt/#directions"


def test_home_answer_buttons_stand_together_in_a_button_row(client):
    card = answer(client)
    (row,) = by_class(card, "btn-row", "div")
    assert row.find_all("visit-call") == [card.one("visit-call")]
    assert row.find_all("visit-directions") == [card.one("visit-directions")]
    children = [c for c in row.children if isinstance(c, Node)]
    assert [c.get("data-testid") for c in children] == ["visit-call", "visit-directions"]


def test_home_answer_with_directions_text_names_the_button_how_to_get_there(client):
    make_site_settings(directions_sr="Аутобус 31 до Калемегдана.", directions_en="Bus 31.")
    sr = answer(client, "sr").one("visit-directions")
    assert sr.text == "Како доћи"
    assert path_of(href_of(sr)) == "/sr/kontakt/#directions"
    en = answer(client, "en").one("visit-directions")
    assert en.text == "How to get there"
    assert path_of(href_of(en)) == "/en/kontakt/#directions"


def test_home_answer_without_a_phone_has_no_call_button_and_a_primary_directions_button(client):
    make_site_settings(phone="")
    card = answer(client)
    assert card.find_all("visit-call") == []
    directions = card.one("visit-directions")
    assert "btn" in classes(directions)
    assert "secondary" not in classes(directions)
    assert not [n for n in card.descendants() if (n.get("href") or "").startswith("tel:")]


# --- AC-37: the price sticks to the hours ------------------------------------------------------


def test_home_fact_price_starts_with_a_no_break_space_and_keeps_the_dot(client):
    make_price(category="observatory", price_rsd=400)
    facts = answer(client).one("visit-facts")
    (price,) = by_class(facts, "fact-price", "span")
    assert price.parent is not None and price.parent.tag == "dd"
    text = raw_text(price)
    assert text.startswith("\xa0")
    assert text.replace("\xa0", " ") == " · 400 дин."


def test_home_fact_price_follows_the_hours_inside_the_same_dd(client):
    make_price(category="observatory", price_rsd=400)
    (dd,) = [n for n in answer(client).one("visit-facts").descendants() if n.tag == "dd"]
    # F3: the place of the venue follows the price in the same dd (`visit-fact-place`)
    assert dd.text == "Петак и субота, од 20:00 · 400 дин. Горњи град 16, Калемегдан, Београд"
    assert dd.text.startswith("Петак и субота, од 20:00 · 400 дин.")


def test_home_fact_without_a_price_has_no_price_span(client):
    assert by_class(answer(client).one("visit-facts"), "fact-price") == []


def test_home_fact_price_in_english_keeps_the_currency_with_the_amount(client):
    make_price(category="observatory", price_rsd=400)
    (price,) = by_class(answer(client, "en").one("visit-facts"), "fact-price", "span")
    assert raw_text(price).replace("\xa0", " ") == " · 400 RSD"


def test_home_fact_price_in_the_raw_markup_is_one_nowrap_span(client):
    """The answer card as the browser gets it: hours, then a span holding the price."""
    make_price(category="observatory", price_rsd=400)
    markup = html.unescape(get(client, "/sr/"))
    assert re.search(r'20:00<span class="fact-price"[^>]*>\xa0· 400\xa0дин\.</span>', markup)


# --- AC-36: "How to get there" on the contact page ----------------------------------------------

DIRECTIONS_SR = "Аутобус 31 до Калемегдана.\n\n<b>Улаз</b> из парка."


def test_contact_shows_directions_as_paragraphs_with_the_markup_escaped(client):
    make_site_settings(directions_sr=DIRECTIONS_SR)
    _set_address("Горњи град 16, Београд")
    root = fetch(client, "/sr/kontakt/")
    section = find_by_id(root, "directions")
    assert (section.tag, section.get("data-testid")) == ("section", "contact-where")
    (heading,) = [n for n in section.descendants() if n.tag == "h3"]
    assert heading.text == "Како доћи"
    block = section.one("contact-directions")
    paragraphs = [n for n in block.descendants() if n.tag == "p"]
    assert [p.text for p in paragraphs] == [
        "Аутобус 31 до Калемегдана.",
        "<b>Улаз</b> из парка.",
    ]
    assert block.find_all(tag="b") == []


def test_contact_directions_markup_is_escaped_in_the_raw_html(client):
    make_site_settings(directions_sr=DIRECTIONS_SR)
    _set_address("Горњи град 16, Београд")
    markup = get(client, "/sr/kontakt/")
    assert "&lt;b&gt;Улаз&lt;/b&gt; из парка." in markup
    assert "<b>Улаз</b>" not in markup


def test_contact_directions_script_is_not_executable(client):
    make_site_settings(directions_sr="<script>alert(1)</script>")
    _set_address("Горњи град 16, Београд")
    markup = get(client, "/sr/kontakt/")
    assert "<script>alert(1)</script>" not in markup
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in markup


def test_contact_directions_follow_the_page_language(client):
    make_site_settings(directions_sr="Аутобус 31.", directions_en="Take bus 31.")
    _set_address("Gornji grad 16")

    def read(lang: str) -> list[str]:
        section = find_by_id(fetch(client, f"/{lang}/kontakt/"), "directions")
        heading = [n for n in section.descendants() if n.tag == "h3"]
        block = section.one("contact-directions")
        return [n.text for n in heading] + [n.text for n in block.descendants() if n.tag == "p"]

    assert read("en") == ["How to get there", "Take bus 31."]
    assert read("sr-latn") == ["Kako doći", "Autobus 31."]


def test_contact_without_directions_has_no_directions_block_but_keeps_the_anchor(client):
    make_site_settings(directions_sr="", directions_en="")
    _set_address("Горњи град 16, Београд")
    root = fetch(client, "/sr/kontakt/")
    assert root.find_all("contact-directions") == []
    assert find_by_id(root, "directions").get("data-testid") == "contact-where"


# --- AC-41: the invitation at the end of the forecast, sky and Mars pages -----------------------

SKY_PAGES = ["prognoza", "nebo", "mars"]


def main_sections(root: Node) -> list[Node]:
    return [n for n in find_by_id(root, "main").descendants() if n.tag == "section"]


@pytest.mark.parametrize("name", ["nebo", "mars"])
def test_page_ends_with_the_next_visit_section(client, name):
    root = fetch(client, f"/sr/{name}/")
    sections = main_sections(root)
    assert sections[-1] is root.one("next-visit")
    (heading,) = [n for n in sections[-1].descendants() if n.tag == "h2"]
    assert heading.text == "Дођите на посматрање"


def test_forecast_page_has_the_next_visit_section_before_the_sources_note(client):
    """N10 (AC-86): on the forecast page the sources go last, as a footnote."""
    root = fetch(client, "/sr/prognoza/")
    block = root.one("next-visit")
    order = list(find_by_id(root, "main").descendants())
    assert order.index(block) < order.index(root.one("forecast-sources"))
    (heading,) = [n for n in block.descendants() if n.tag == "h2"]
    assert heading.text == "Дођите на посматрање"


@pytest.mark.parametrize(
    ("lang", "heading", "when"),
    [
        ("sr", "Дођите на посматрање", "Следеће јавно посматрање: петак, 11. децембар, од 20:00"),
        ("en", "Come observing", "Next public observing: Friday, 11 December, from 20:00"),
    ],
)
def test_next_visit_names_the_next_public_evening(client, lang, heading, when):
    section = fetch(client, f"/{lang}/prognoza/").one("next-visit")
    assert [n.text for n in section.descendants() if n.tag == "h2"] == [heading]
    assert section.one("next-visit-when").text == when


def test_next_visit_on_the_evening_itself_says_we_observe_tonight(client):
    make_cover([FRI, SAT], now=FRIDAY_AFTERNOON)
    root = fetch(client, "/sr/nebo/", FRIDAY_AFTERNOON)
    assert root.one("next-visit-when").text == "Вечерас посматрамо од 20:00"


def test_next_visit_with_a_forecast_shows_the_badge_and_the_day(client):
    make_cover([THU, FRI, SAT], now=T1)
    line = fetch(client, "/sr/mars/").one("next-visit-verdict")
    assert line.one("verdict-badge").text == "Посматрамо"
    assert line.text == "Посматрамо за петак"


def test_next_visit_without_data_says_the_forecast_is_not_available(client):
    line = fetch(client, "/sr/nebo/").one("next-visit-verdict")
    assert line.find_all("verdict-badge") == []
    assert line.text == "Прогноза за петак тренутно није доступна."


def test_next_visit_far_ahead_says_when_the_forecast_arrives(client):
    # N10: the forecast page has no verdict line in its invitation any more; the Mars page has
    make_cover([date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)], now=T3)
    line = fetch(client, "/en/mars/", T3).one("next-visit-verdict")
    assert line.text == "The forecast for Friday arrives two days earlier (Wednesday, 9 December)."


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_next_visit_directions_button_follows_the_home_card_rule(client, lang):
    text = {"sr": "Адреса и контакт", "en": "Address and contact"}[lang]
    button = fetch(client, f"/{lang}/nebo/").one("next-visit-directions")
    assert button.tag == "a"
    assert "btn" in classes(button)
    assert button.text == text
    assert path_of(href_of(button)) == f"/{lang}/kontakt/#directions"


def test_next_visit_directions_button_with_directions_text_leads_to_the_anchor(client):
    make_site_settings(directions_sr="Аутобус 31.")
    button = fetch(client, "/sr/mars/").one("next-visit-directions")
    assert button.text == "Како доћи"
    assert path_of(href_of(button)) == "/sr/kontakt/#directions"


@pytest.mark.parametrize("name", ["nebo", "mars"])
def test_next_visit_links_to_the_detailed_forecast_from_sky_and_mars(client, name):
    link = fetch(client, f"/sr/{name}/").one("next-visit-forecast")
    assert link.tag == "a"
    assert link.text == "Детаљна прогноза"
    assert path_of(href_of(link)) == "/sr/prognoza/"


def test_next_visit_on_the_forecast_page_has_no_link_to_itself(client):
    assert fetch(client, "/sr/prognoza/").find_all("next-visit-forecast") == []


@pytest.mark.parametrize("name", SKY_PAGES)
def test_next_visit_without_observatory_hours_is_absent(client, name):
    OpeningHours.objects.all().delete()
    assert fetch(client, f"/sr/{name}/").find_all("next-visit") == []


def test_home_page_has_no_next_visit_section(client):
    """Owner's decision of 2026-12-15 (F2, AC-2): the invitation left the home page."""
    root = fetch(client, "/sr/")
    assert root.find_all("next-visit") == []


def test_contact_with_blank_directions_has_no_section_and_the_home_button_is_the_contact_one(
    client,
):
    make_site_settings(directions_sr="   \n ")
    assert fetch(client, "/sr/kontakt/").find_all("contact-directions") == []
    button = answer(client).one("visit-directions")
    assert button.text == "Адреса и контакт"
    assert path_of(href_of(button)) == "/sr/kontakt/#directions"


def test_phone_without_digits_offers_the_contact_page_everywhere_and_no_empty_href(client):
    make_site_settings(phone="по договору")
    home = get(client, "/sr/")
    root = parse(home)
    assert root.find_all("visit-call") == []
    assert 'href=""' not in home
    assert 'href=""' not in get(client, "/sr/prognoza/")
    assert 'href=""' not in get(client, "/sr/nebo/")


def test_phone_without_digits_makes_the_phone_check_a_contact_link(client):
    make_site_settings(phone="по договору")
    link = fetch(client, "/sr/prognoza/").one("forecast-empty").one("phone-check")
    assert link.tag == "a"
    assert link.text == "Питајте нас да ли посматрамо"
    assert path_of(href_of(link)) == "/sr/kontakt/"
