"""The stale mark sits at the verdict, the contact page ends the "how to get there" way.

Critique fixes, section 12 of the proposal (AC-69, AC-71, AC-72, AC-73; AC-70 is the integration
file `tests/integration/test_stale_verdict_flags.py`). Conditions: H (the observatory on Fridays
and Saturdays from 20:00), S (phone, e-mail), the moment T1 (Thursday 2026-12-10 16:00), and a
7Timer snapshot ten hours old (it goes stale after nine hours) while Open-Meteo stays fresh.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
import time_machine

from tests.events_factories import make_event
from tests.html_helpers import Node, classes, document_order, find_by_id, href_of, parse
from tests.sky_factories import (
    T1,
    make_cover,
    make_observatory_hours,
    make_site_settings,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

THU, FRI, SAT = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)
LANGS = ["sr", "sr-latn", "en"]
STALE_AGE = timedelta(hours=10)
VERDICT_STALE = {
    "sr": "по застарелим подацима",
    "sr-latn": "po zastarelim podacima",
    "en": "based on out-of-date data",
}


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def cover(*, stale: bool) -> None:
    make_cover(
        [THU, FRI, SAT],
        now=T1,
        seventimer_age=STALE_AGE if stale else timedelta(hours=2),
    )


def fetch(client, path: str, at: datetime = T1) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


def ancestors(node: Node) -> list[Node]:
    found: list[Node] = []
    parent = node.parent
    while parent is not None:
        found.append(parent)
        parent = parent.parent
    return found


def ids_of(nodes: list[Node]) -> list[str | None]:
    return [n.get("data-testid") for n in nodes]


def next_element(node: Node) -> Node | None:
    """The element right after `node` among its siblings (text and whitespace skipped)."""
    assert node.parent is not None
    siblings = [c for c in node.parent.children if isinstance(c, Node)]
    index = siblings.index(node)
    return siblings[index + 1] if index + 1 < len(siblings) else None


# --- AC-69: the stale mark is part of the verdict section ---------------------------------------


def verdict_section(root: Node, page: str) -> Node:
    """The section that holds the verdict cards: the home widget or the nights block."""
    if page == "home":
        return root.one("forecast-verdict")
    return find_by_id(root, "days-title").parent  # type: ignore[return-value]


PAGES = {"home": "/{lang}/", "forecast": "/{lang}/prognoza/"}


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_note_is_one_and_inside_the_verdict_section(client, page):
    cover(stale=True)
    root = fetch(client, PAGES[page].format(lang="sr"))
    note = root.one("forecast-stale")
    section = verdict_section(root, page)
    assert section.tag == "section"
    assert section in ancestors(note)
    assert section.one("forecast-stale") is note


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_note_comes_before_the_day_cards(client, page):
    cover(stale=True)
    root = fetch(client, PAGES[page].format(lang="sr"))
    section = verdict_section(root, page)
    days = section.one("forecast-days")
    assert days.tag == "ul"
    ids = [n.get("data-testid") for n in document_order(section)]
    assert ids.index("forecast-stale") < ids.index("forecast-days") < ids.index("forecast-day")
    assert days not in ancestors(root.one("forecast-stale"))


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_note_is_not_inside_the_sources_block(client, page):
    cover(stale=True)
    root = fetch(client, PAGES[page].format(lang="en"))
    sources = root.one("forecast-sources")
    assert sources.find_all("forecast-stale") == []
    assert "forecast-sources" not in ids_of(ancestors(root.one("forecast-stale")))


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_source_keeps_its_word_in_the_sources_block(client, page):
    cover(stale=True)
    root = fetch(client, PAGES[page].format(lang="en"))
    by_source = {n.get("data-source"): n for n in root.find_all("source-updated")}
    assert by_source["7timer"].get("data-state") == "stale"
    assert "(out of date)" in by_source["7timer"].text
    assert "(out of date)" not in by_source["open-meteo"].text


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_fresh_sources_have_no_stale_note_anywhere(client, page):
    cover(stale=False)
    root = fetch(client, PAGES[page].format(lang="sr"))
    assert root.find_all("forecast-stale") == []


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_open_meteo_three_hours_and_a_minute_old_gets_the_stale_note_too(client, page):
    make_cover([THU, FRI, SAT], now=T1, open_meteo_age=timedelta(hours=3, minutes=1))
    root = fetch(client, PAGES[page].format(lang="en"))
    note = root.one("forecast-stale")
    # F15: it names the source; here Open-Meteo is the stale one (named as in the freshness line)
    assert note.text == "Out of date: Open-Meteo; the latest received data is shown."


# --- AC-71: the verdict says it is based on stale data -------------------------------------------


def assert_stale_right_after_the_badge(scope: Node, text: str) -> None:
    badge = scope.one("verdict-badge")
    stale = scope.one("verdict-stale")
    assert stale.parent is badge.parent
    assert next_element(badge) is stale
    assert stale.text == text


@pytest.mark.parametrize("lang", LANGS)
def test_visit_answer_stale_verdict_says_so_right_after_the_badge(client, lang):
    cover(stale=True)
    answer = fetch(client, f"/{lang}/").one("visit-answer")
    assert_stale_right_after_the_badge(answer.one("visit-verdict"), VERDICT_STALE[lang])


@pytest.mark.parametrize("lang", LANGS)
def test_next_visit_stale_verdict_says_so_right_after_the_badge(client, lang):
    cover(stale=True)
    block = fetch(client, f"/{lang}/nebo/").one("next-visit")
    assert_stale_right_after_the_badge(block.one("next-visit-verdict"), VERDICT_STALE[lang])


@pytest.mark.parametrize("lang", LANGS)
def test_event_forecast_stale_verdict_says_so_right_after_the_badge(client, lang):
    cover(stale=True)
    make_observation()
    block = fetch(client, f"/{lang}/dogadjaji/nocno-posmatranje/").one("event-forecast")
    assert_stale_right_after_the_badge(block, VERDICT_STALE[lang])


def make_observation():
    return make_event(
        title_sr="Посматрање неба",
        title_en="Sky observing",
        slug="nocno-posmatranje",
        kind="observation",
        starts_at=datetime(2026, 12, 11, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 11, 22, 0, tzinfo=UTC),
        price_rsd=None,
    )


@pytest.mark.parametrize("lang", LANGS)
def test_forecast_page_next_visit_has_no_verdict_so_no_stale_mark_either(client, lang):
    """N10 (AC-86): the forecast page does not repeat the verdict in its invitation; the stale
    mark of the verdict lives in the day cards above (the stale note, AC-69)."""
    cover(stale=True)
    root = fetch(client, f"/{lang}/prognoza/")
    block = root.one("next-visit")
    assert block.find_all("next-visit-verdict") == []
    assert block.find_all("verdict-badge") == []
    assert block.find_all("verdict-stale") == []
    assert root.one("forecast-stale")


def test_forecast_page_next_visit_fresh_has_no_verdict_and_no_stale_mark(client):
    cover(stale=False)
    block = fetch(client, "/sr/prognoza/").one("next-visit")
    assert block.find_all("verdict-badge") == []
    assert block.find_all("verdict-stale") == []


def test_fresh_verdicts_have_no_stale_mark_in_any_block(client):
    cover(stale=False)
    make_observation()
    assert fetch(client, "/sr/").find_all("verdict-stale") == []
    assert fetch(client, "/sr/nebo/").find_all("verdict-stale") == []
    assert fetch(client, "/sr/dogadjaji/nocno-posmatranje/").find_all("verdict-stale") == []


def test_stale_verdict_mark_appears_once_per_verdict(client):
    """The answer card has one mark; since F15 each day card of the widget has its own."""
    cover(stale=True)
    root = fetch(client, "/en/")
    assert len(root.one("visit-answer").find_all("verdict-stale")) == 1
    assert len(root.one("forecast-verdict").find_all("verdict-stale")) == 2
    assert len(root.find_all("verdict-stale")) == 3


def test_stale_data_without_a_verdict_for_the_evening_has_no_stale_mark(client):
    """No verdict is shown (the nights are not covered): there is nothing to mark."""
    make_cover([THU], now=T1, seventimer_age=STALE_AGE)
    root = fetch(client, "/sr/")
    assert root.one("visit-answer").find_all("verdict-badge") == []
    assert root.one("visit-answer").find_all("verdict-stale") == []


# --- AC-72: the contact page, section by section -------------------------------------------------

ADDRESS = "Горњи град 16, Калемегдан, Београд"
CONTACT_ORDER = ["contact-where", "contact-hours", "contact-details", "contact-legal"]


def set_contacts(**fields) -> None:
    from apps.core.models import SiteSettings

    row = SiteSettings.load()
    for name, value in fields.items():
        setattr(row, name, value)
    row.save()


def fill_contact(**extra) -> None:
    set_contacts(
        address_sr=ADDRESS,
        address_en="Gornji grad 16, Kalemegdan, Belgrade",
        directions_sr="Аутобус 31 до Калемегдана.",
        directions_en="Bus 31 to Kalemegdan.",
        registration_number="07033256",
        pib="100000001",
        bank_account="160-123456-78",
        observatory_lat=Decimal("44.823300"),
        observatory_lon=Decimal("20.450300"),
        **extra,
    )


def test_contact_sections_follow_where_hours_details_legal(client):
    fill_contact()
    root = fetch(client, "/sr/kontakt/")
    found = [
        n.get("data-testid") for n in root.descendants() if n.get("data-testid") in CONTACT_ORDER
    ]
    assert found == CONTACT_ORDER
    assert all(
        root.one(t).tag == "section" for t in ["contact-where", "contact-hours", "contact-legal"]
    )


def test_contact_where_comes_first_after_the_heading(client):
    fill_contact()
    root = fetch(client, "/sr/kontakt/")
    page = root.one("page-contact")
    ids = [(n.tag, n.get("data-testid")) for n in document_order(page)]
    assert ids.index(("h1", None)) < ids.index(("section", "contact-where"))
    assert ids.index(("section", "contact-where")) < ids.index(("section", "contact-hours"))


@pytest.mark.parametrize(
    ("lang", "where", "how", "legal"),
    [
        ("sr", "Где смо", "Како доћи", "Подаци о друштву"),
        ("sr-latn", "Gde smo", "Kako doći", "Podaci o društvu"),
        ("en", "Where we are", "How to get there", "Society details"),
    ],
)
def test_contact_headings_in_three_languages(client, lang, where, how, legal):
    fill_contact()
    root = fetch(client, f"/{lang}/kontakt/")
    where_section = root.one("contact-where")
    (h2,) = [n for n in where_section.descendants() if n.tag == "h2"]
    (h3,) = [n for n in where_section.descendants() if n.tag == "h3"]
    assert (h2.text, h3.text) == (where, how)
    (legal_h2,) = [n for n in root.one("contact-legal").descendants() if n.tag == "h2"]
    assert legal_h2.text == legal


def test_contact_directions_anchor_is_the_where_section(client):
    fill_contact()
    root = fetch(client, "/sr/kontakt/")
    section = find_by_id(root, "directions")
    assert section is root.one("contact-where")


def test_contact_where_holds_address_map_link_and_directions_in_that_order(client):
    fill_contact()
    where = fetch(client, "/sr/kontakt/").one("contact-where")
    (address,) = where.find_all(tag="address")
    assert address.text == ADDRESS
    ids = [(n.tag, n.get("data-testid")) for n in document_order(where)]
    assert (
        ids.index(("address", None))
        < ids.index(("a", "map-link"))
        < ids.index(("h3", None))
        < ids.index(("div", "contact-directions"))
    )
    assert where.one("contact-directions").text == "Аутобус 31 до Калемегдана."


def test_contact_map_link_is_the_only_filled_button_of_the_section(client):
    fill_contact()
    where = fetch(client, "/sr/kontakt/").one("contact-where")
    filled = [
        n for n in where.descendants() if "btn" in classes(n) and "secondary" not in classes(n)
    ]
    assert [n.get("data-testid") for n in filled] == ["map-link"]
    assert href_of(where.one("map-link")).startswith("https://www.openstreetmap.org/")


def test_contact_with_an_address_and_no_directions_text_keeps_the_section_with_the_address_only(
    client,
):
    set_contacts(address_sr=ADDRESS, directions_sr="", directions_en="")
    root = fetch(client, "/sr/kontakt/")
    where = find_by_id(root, "directions")
    assert where.get("data-testid") == "contact-where"
    assert where.find_all(tag="address")[0].text == ADDRESS
    assert where.find_all("contact-directions") == []
    assert [n for n in where.descendants() if n.tag == "h3"] == []


def test_contact_directions_text_without_an_address_keeps_the_section_without_address_tag(client):
    set_contacts(
        address_sr="",
        address_en="",
        directions_sr="Аутобус 31 до Калемегдана.",
        observatory_lat=Decimal("0"),
        observatory_lon=Decimal("0"),
    )
    root = fetch(client, "/sr/kontakt/")
    where = find_by_id(root, "directions")
    assert where is root.one("contact-where")
    assert where.find_all(tag="address") == []
    assert where.one("contact-directions").text == "Аутобус 31 до Калемегдана."


def test_contact_coordinates_only_keep_the_section_with_the_map_link(client):
    set_contacts(
        address_sr="",
        address_en="",
        directions_sr="",
        directions_en="",
        observatory_lat=Decimal("44.823300"),
        observatory_lon=Decimal("20.450300"),
    )
    where = find_by_id(fetch(client, "/sr/kontakt/"), "directions")
    assert where.get("data-testid") == "contact-where"
    assert href_of(where.one("map-link")).startswith("https://www.openstreetmap.org/")
    assert where.find_all(tag="address") == []
    assert where.find_all("contact-directions") == []


def test_contact_without_address_directions_and_coordinates_has_no_directions_section(client):
    set_contacts(
        address_sr="",
        address_en="",
        directions_sr="",
        directions_en="",
        observatory_lat=Decimal("0"),
        observatory_lon=Decimal("0"),
    )
    root = fetch(client, "/sr/kontakt/")
    assert [n for n in root.descendants() if n.get("id") == "directions"] == []
    assert root.find_all("contact-where") == []
    assert root.find_all("map-link") == []


def test_contact_blank_directions_text_is_not_a_directions_block(client):
    set_contacts(address_sr=ADDRESS, directions_sr="  \n \n ")
    assert fetch(client, "/sr/kontakt/").find_all("contact-directions") == []


def test_contact_directions_text_is_escaped_not_executed(client):
    set_contacts(address_sr=ADDRESS, directions_sr="<script>alert(1)</script>\n\nДруги пасус")
    with time_machine.travel(T1, tick=False):
        markup = client.get("/sr/kontakt/").content.decode()
    assert "<script>alert(1)</script>" not in markup
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in markup
    block = parse(markup).one("contact-directions")
    assert block.find_all(tag="script") == []
    assert [p.text for p in block.descendants() if p.tag == "p"] == [
        "<script>alert(1)</script>",
        "Други пасус",
    ]


def test_contact_address_is_not_inside_the_details_card(client):
    fill_contact()
    details = fetch(client, "/sr/kontakt/").one("contact-details")
    assert details.find_all(tag="address") == []
    assert ADDRESS not in details.text


def test_contact_details_hold_the_phone_and_the_email_links_only(client):
    fill_contact()
    details = fetch(client, "/sr/kontakt/").one("contact-details")
    hrefs = [n.get("href") for n in details.find_all(tag="a")]
    assert hrefs == ["tel:+381113032133", "mailto:adrb@adrb.org"]
    for number in ("07033256", "100000001", "160-123456-78"):
        assert number not in details.text


def test_contact_legal_section_lists_the_three_details_in_order(client):
    fill_contact()
    legal = fetch(client, "/en/kontakt/").one("contact-legal")
    pairs = [
        (dt.text, dd.text)
        for dt, dd in zip(
            [n for n in legal.descendants() if n.tag == "dt"],
            [n for n in legal.descendants() if n.tag == "dd"],
            strict=True,
        )
    ]
    assert pairs == [
        ("Registration number", "07033256"),
        ("Tax ID (PIB)", "100000001"),
        ("Bank account", "160-123456-78"),
    ]


@pytest.mark.parametrize(
    "present",
    [
        {"registration_number": "07033256"},
        {"pib": "100000001"},
        {"bank_account": "160-123456-78"},
    ],
    ids=["registration-only", "pib-only", "account-only"],
)
def test_contact_legal_section_appears_when_any_detail_is_filled(client, present):
    set_contacts(**{"registration_number": "", "pib": "", "bank_account": "", **present})
    legal = fetch(client, "/sr/kontakt/").one("contact-legal")
    (value,) = present.values()
    assert value in legal.text


def test_contact_without_any_legal_detail_has_no_legal_section(client):
    fill_contact()
    set_contacts(registration_number="", pib="", bank_account="")
    root = fetch(client, "/sr/kontakt/")
    assert root.find_all("contact-legal") == []
    assert "Подаци о друштву" not in root.text


# --- AC-73: every "how to get there" link goes to the contact page anchor ------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    "with_text", [False, True], ids=["address-and-contact", "how-to-get-there"]
)
def test_visit_answer_directions_link_goes_to_the_contact_anchor(client, lang, with_text):
    if with_text:
        make_site_settings(directions_sr="Аутобус 31.", directions_en="Bus 31.")
    link = fetch(client, f"/{lang}/").one("visit-answer").one("visit-directions")
    assert href_of(link).removeprefix("http://testserver") == f"/{lang}/kontakt/#directions"


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(
    "with_text", [False, True], ids=["address-and-contact", "how-to-get-there"]
)
def test_event_directions_link_goes_to_the_contact_anchor(client, lang, with_text):
    if with_text:
        make_site_settings(directions_sr="Аутобус 31.", directions_en="Bus 31.")
    make_observation()
    link = fetch(client, f"/{lang}/dogadjaji/nocno-posmatranje/").one("event-directions")
    assert href_of(link).removeprefix("http://testserver") == f"/{lang}/kontakt/#directions"


@pytest.mark.parametrize(
    ("lang", "label"),
    [("sr", "Адреса и контакт"), ("sr-latn", "Adresa i kontakt"), ("en", "Address and contact")],
)
def test_directions_labels_do_not_change_with_the_anchor(client, lang, label):
    link = fetch(client, f"/{lang}/").one("visit-directions")
    assert link.text == label


def test_directions_anchor_target_exists_on_the_contact_page(client):
    set_contacts(address_sr=ADDRESS)
    link = fetch(client, "/sr/").one("visit-directions")
    anchor = href_of(link).rsplit("#", 1)[1]
    assert find_by_id(fetch(client, "/sr/kontakt/"), anchor).get("data-testid") == "contact-where"
