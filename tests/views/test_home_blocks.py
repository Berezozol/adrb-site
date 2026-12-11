"""Stage D3.2 (AC-16..AC-18): the home sections "First visit", "Membership" and "Telescopes".

The step texts come from the data (address, days, time, notes); only the fixed phrase of AC-17
is quoted. `Node.text` folds U+00A0 into a plain space. Time is frozen (winter).
"""

from __future__ import annotations

from datetime import time

import pytest

from apps.core.models import SiteSettings
from tests.html_helpers import by_class, icon_refs, parse, raw_text
from tests.society_factories import make_hours, make_price, make_telescope

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_winter"),
]

UNCONFIRMED_SR = "Износ и садржај чланарине нису потврђени."


def _home(client, lang="sr"):
    response = client.get(f"/{lang}/")
    assert response.status_code == 200
    return parse(response.content.decode())


def _site(**fields):
    settings = SiteSettings.load()
    for name, value in fields.items():
        setattr(settings, name, value)
    settings.save()


# --- AC-16: first visit -----------------------------------------------------------------------


def _full_first_visit():
    _site(address="Калемегдан, Горњи град 16, Београд")
    make_hours(
        weekdays=[5, 6],
        opens_at=time(20, 0),
        closes_at=time(22, 0),
        note_sr="Само уз ведро време",
        note_en="Only in clear weather",
    )
    make_hours(
        venue="planetarium",
        weekdays=[1, 2, 3, 4, 5],
        opens_at=time(11, 0),
        closes_at=time(15, 0),
        note_sr="Групе по договору",
        note_en="Groups by appointment",
    )
    make_price(
        category="planetarium",
        price_rsd=250,
        note_sr="Деца до 7 година не плаћају",
        note_en="Children under 7 free",
    )


def test_first_visit_sr_steps_are_numbered_and_filled_from_the_data(client):
    _full_first_visit()
    section = _home(client).one("home-first-visit")
    steps = section.find_all("first-visit-step")
    assert len(steps) == 3
    assert "Само уз ведро време" in steps[0].text
    assert "/sr/prognoza/" in {a.get("href") for a in steps[0].find_all(tag="a")}
    assert "Калемегдан, Горњи град 16, Београд" in steps[1].text
    assert "Петак и субота" in steps[1].text
    assert "20:00–22:00" in steps[1].text
    assert "Понедељак–петак" in steps[2].text
    assert "11:00–15:00" in steps[2].text
    assert "Групе по договору" in steps[2].text
    assert "Деца до 7 година не плаћају" in steps[2].text
    assert len(section.find_all("first-visit-photo-slot")) == 1


def test_first_visit_en_steps_use_english_data_and_labels(client):
    _full_first_visit()
    steps = _home(client, "en").one("home-first-visit").find_all("first-visit-step")
    assert "Only in clear weather" in steps[0].text
    assert "Friday and Saturday" in steps[1].text
    assert "Monday–Friday" in steps[2].text
    assert "Groups by appointment" in steps[2].text
    assert "Children under 7 free" in steps[2].text


def test_first_visit_without_planetarium_has_two_steps(client):
    make_hours(note_sr="Само уз ведро време")
    _site(address="Калемегдан 16")
    steps = _home(client).one("home-first-visit").find_all("first-visit-step")
    assert len(steps) == 2
    assert "Калемегдан 16" in steps[1].text


def test_first_visit_without_observatory_hours_is_not_drawn(client):
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0))
    assert _home(client).find_all("home-first-visit") == []


# --- AC-17: membership ------------------------------------------------------------------------


def _membership():
    _site(phone="011 303-2133", email="info@example.org")
    make_price(
        category="membership",
        name_sr="Редовна чланарина",
        name_en="Regular membership",
        price_rsd=1400,
        unit_sr="годишње",
        unit_en="per year",
        note_sr="Укључује билтен",
        note_en="Includes the bulletin",
    )
    make_price(category="observatory", name_sr="Посматрање за чланове", price_rsd=0, order=1)
    make_price(category="planetarium", name_sr="Планетаријум за чланове", price_rsd=0, order=2)
    make_price(category="groups", name_sr="Групе бесплатно", price_rsd=0)
    make_price(category="observatory", name_sr="Одрасли", price_rsd=100, order=0)


def test_membership_sr_shows_price_note_prices_link_and_unconfirmed_line(client):
    _membership()
    section = _home(client).one("home-membership")
    price = section.one("membership-price").text
    assert price == "Редовна чланарина: 1400\xa0дин. годишње".replace("\xa0", " ")
    assert "Укључује билтен" in section.text
    assert "/sr/cene/" in {a.get("href") for a in section.find_all(tag="a")}
    # free price rows are not only "for members": none of the price rows is listed here
    for name in ("Посматрање за чланове", "Планетаријум за чланове", "Групе бесплатно", "Одрасли"):
        assert name not in section.text
    assert section.one("membership-unconfirmed").text == UNCONFIRMED_SR


@pytest.mark.parametrize(
    ("lang", "ask_text", "email_text"),
    [
        ("sr", "Питајте нас: 011 303-2133", "Пишите нам: info@example.org"),
        ("en", "Ask us: 011 303-2133", "Write to us: info@example.org"),
    ],
)
def test_membership_ask_button_links_the_phone_and_the_email_has_its_own_link(
    client, lang, ask_text, email_text
):
    _membership()
    section = _home(client, lang).one("home-membership")
    ask = section.one("membership-ask")
    assert (ask.tag, ask.get("href"), ask.text) == ("a", "tel:+381113032133", ask_text)
    assert "btn" in (ask.get("class") or "").split()
    assert "@" not in ask.text
    email = section.one("membership-email")
    assert (email.tag, email.get("href"), email.text) == (
        "a",
        "mailto:info@example.org",
        email_text,
    )


def test_membership_email_link_is_not_nested_in_the_phone_button(client):
    _membership()
    section = _home(client).one("home-membership")
    ask, email = section.one("membership-ask"), section.one("membership-email")
    assert email not in ask.descendants()
    assert ask not in email.descendants()


def test_membership_without_email_has_the_phone_button_and_no_email_link(client):
    _membership()
    _site(email="")
    section = _home(client).one("home-membership")
    assert section.one("membership-ask").text == "Питајте нас: 011 303-2133"
    assert section.find_all("membership-email") == []
    assert [
        a.get("href") for a in section.find_all(tag="a") if "mailto" in (a.get("href") or "")
    ] == []


def test_membership_actions_follow_the_prices_link_in_document_order(client):
    _membership()
    section = _home(client).one("home-membership")
    hrefs = [a.get("href") for a in section.find_all(tag="a")]
    assert hrefs.index("tel:+381113032133") < hrefs.index("mailto:info@example.org")
    assert "/sr/cene/" in hrefs


def test_membership_en_shows_english_price_and_note(client):
    _membership()
    section = _home(client, "en").one("home-membership")
    assert section.one("membership-price").text.startswith("Regular membership: 1400")
    assert "per year" in section.one("membership-price").text
    assert "Includes the bulletin" in section.text
    assert len(section.find_all("membership-unconfirmed")) == 1


def test_membership_without_a_membership_price_is_not_drawn(client):
    make_price(category="observatory", name_sr="Посматрање за чланове", price_rsd=0)
    root = _home(client)
    assert root.find_all("home-membership") == []
    assert root.find_all("membership-unconfirmed") == []


# --- AC-18: telescopes ------------------------------------------------------------------------


def _three_telescopes():
    make_telescope(name_sr="Трећи телескоп", name_en="Third", order=2)
    make_telescope(name_sr="Први телескоп", name_en="First", order=0)
    make_telescope(name_sr="Други телескоп", name_en="Second", order=1)


def test_home_telescopes_lists_names_in_page_order_with_a_link_to_the_page(client):
    _three_telescopes()
    section = _home(client).one("home-telescopes")
    assert [n.text for n in section.find_all("home-telescope")] == [
        "Први телескоп",
        "Други телескоп",
        "Трећи телескоп",
    ]
    assert "/sr/teleskopi/" in {a.get("href") for a in section.find_all(tag="a")}


def test_home_telescopes_are_one_line_with_names_in_spans_joined_by_commas(client):
    _three_telescopes()
    section = _home(client).one("home-telescopes")
    (line,) = by_class(section, "scopes-line", "p")
    names = line.find_all("home-telescope")
    assert [n.tag for n in names] == ["span"] * 3
    assert raw_text(line) == "Први телескоп, Други телескоп, Трећи телескоп"
    assert section.find_all(tag="li") == []


def test_home_telescopes_draw_the_scope_icon_once_not_per_telescope(client):
    _three_telescopes()
    section = _home(client).one("home-telescopes")
    assert icon_refs(section).count("#i-scope") == 1


def test_home_telescopes_keep_the_link_to_the_telescopes_page_with_its_label(client):
    _three_telescopes()
    section = _home(client).one("home-telescopes")
    links = {a.get("href"): a.text for a in section.find_all(tag="a")}
    assert links["/sr/teleskopi/"] == "Телескопи"


def test_home_telescopes_en_uses_english_names(client):
    make_telescope(name_sr="Први телескоп", name_en="First telescope")
    section = _home(client, "en").one("home-telescopes")
    assert [n.text for n in section.find_all("home-telescope")] == ["First telescope"]
    assert "/en/teleskopi/" in {a.get("href") for a in section.find_all(tag="a")}


def test_home_telescopes_without_telescopes_is_not_drawn(client):
    root = _home(client)
    assert root.find_all("home-telescopes") == []
    assert root.find_all("home-telescope") == []
