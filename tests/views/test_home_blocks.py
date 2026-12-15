"""Stage D3.2 (AC-16..AC-18): the home sections "First visit", "Membership" and "Telescopes".

The step texts come from the data (address, days, time, notes); only the fixed phrase of AC-17
is quoted. `Node.text` folds U+00A0 into a plain space. Time is frozen (winter).
"""

from __future__ import annotations

from datetime import time

import pytest

from apps.core.models import SiteSettings
from tests.html_helpers import parse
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


def _public_telescopes():
    make_telescope(
        name_sr="Цајс 110/2030", name_en="Zeiss 110/2030", kind="refractor", is_public=True, order=1
    )
    make_telescope(name_sr="ТАЛ 200 K", name_en="TAL 200 K", kind="other", is_public=True, order=0)
    make_telescope(name_sr="Отвеј 100/1600", name_en="Otvej", is_public=False, order=2)


def test_first_visit_sr_steps_are_the_path_check_come_look_and_filled_from_the_data(client):
    """F5 (AC-13): check the evening, come, look through the telescope (planetarium: no step)."""
    _full_first_visit()
    _public_telescopes()
    section = _home(client).one("home-first-visit")
    steps = section.find_all("first-visit-step")
    assert len(steps) == 3
    assert [s.find_all(tag="b")[0].text for s in steps] == [
        "Проверите вече",
        "Дођите у Калемегдан, Горњи град 16, Београд",
        "Погледајте кроз телескоп",
    ]
    assert "Само уз ведро време" in steps[0].text
    assert "/sr/prognoza/" in {a.get("href") for a in steps[0].find_all(tag="a")}
    # owner decision 2026-12-15 (F2): the second step names the place only, not the time
    assert "Петак и субота" not in steps[1].text
    assert "20:00" not in steps[1].text
    # the planetarium has its own line outside the numbered list, with its hours, note and price
    (planetarium,) = section.find_all("first-visit-planetarium")
    assert planetarium not in [n for step in steps for n in [step, *step.descendants()]]
    assert "Понедељак–петак" in planetarium.text
    assert "11:00–15:00" in planetarium.text
    assert "Групе по договору" in planetarium.text
    assert "Деца до 7 година не плаћају" in planetarium.text
    # no photo frame any more (F6); the illustration stays
    assert section.find_all("first-visit-photo-slot") == []
    assert len(section.find_all("first-visit-art")) == 1


def test_first_visit_en_steps_use_english_data_and_labels(client):
    _full_first_visit()
    _public_telescopes()
    section = _home(client, "en").one("home-first-visit")
    steps = section.find_all("first-visit-step")
    assert [s.find_all(tag="b")[0].text for s in steps][0::2] == [
        "Check the evening",
        "Look through the telescope",
    ]
    assert "Only in clear weather" in steps[0].text
    assert "Friday and Saturday" not in steps[1].text  # F2 of 2026-12-15: place only
    planetarium = section.one("first-visit-planetarium")
    assert "Monday–Friday" in planetarium.text
    assert "Groups by appointment" in planetarium.text
    assert "Children under 7 free" in planetarium.text


def test_first_visit_without_planetarium_has_three_steps_and_no_planetarium_line(client):
    make_hours(note_sr="Само уз ведро време")
    make_telescope(name_sr="Рефрактор", is_public=True)
    _site(address="Калемегдан 16")
    section = _home(client).one("home-first-visit")
    steps = section.find_all("first-visit-step")
    assert len(steps) == 3
    assert "Калемегдан 16" in steps[1].text
    assert section.find_all("first-visit-planetarium") == []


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
        ("sr", "Питајте нас о чланарини", "Пишите нам: info@example.org"),
        ("en", "Ask us about membership", "Write to us: info@example.org"),
    ],
)
def test_membership_ask_button_links_the_contact_page_and_the_email_has_its_own_link(
    client, lang, ask_text, email_text
):
    """F20 (AC-28), changed by the owner decision of 2026-12-15 (F4): contact page, not `tel:`."""
    _membership()
    section = _home(client, lang).one("home-membership")
    ask = section.one("membership-ask")
    assert (ask.tag, ask.get("href"), ask.text) == ("a", f"/{lang}/kontakt/", ask_text)
    assert "btn" in (ask.get("class") or "").split()
    assert "@" not in ask.text
    assert "303-2133" not in ask.text
    email = section.one("membership-email")
    assert (email.tag, email.get("href"), email.text) == (
        "a",
        "mailto:info@example.org",
        email_text,
    )


def test_membership_email_link_is_not_nested_in_the_ask_button(client):
    _membership()
    section = _home(client).one("home-membership")
    ask, email = section.one("membership-ask"), section.one("membership-email")
    assert email not in ask.descendants()
    assert ask not in email.descendants()


def test_membership_without_email_has_the_contact_button_and_no_email_link(client):
    _membership()
    _site(email="")
    section = _home(client).one("home-membership")
    assert section.one("membership-ask").text == "Питајте нас о чланарини"
    assert section.find_all("membership-email") == []
    assert [
        a.get("href") for a in section.find_all(tag="a") if "mailto" in (a.get("href") or "")
    ] == []


def test_membership_actions_follow_the_prices_link_in_document_order(client):
    _membership()
    section = _home(client).one("home-membership")
    hrefs = [a.get("href") for a in section.find_all(tag="a")]
    assert hrefs.index("/sr/kontakt/") < hrefs.index("mailto:info@example.org")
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


# --- AC-13 (F5): the telescopes are the third step of "First visit" ----------------------------
# The separate "Telescopes" section of the home page is gone (AC-6).


def _step3(client, lang="sr"):
    section = _home(client, lang).one("home-first-visit")
    return section, section.find_all("first-visit-step")


def test_home_has_no_telescopes_section_any_more(client):
    make_hours()
    _public_telescopes()
    root = _home(client)
    assert root.find_all("home-telescopes") == []
    assert root.find_all("home-telescope") == []


def test_first_visit_step_three_lists_only_public_telescopes_in_page_order_with_the_type(client):
    make_hours()
    _public_telescopes()  # TAL (other, order 0), Zeiss (refractor, order 1), Otvej (not public)
    _, steps = _step3(client)
    assert len(steps) == 3
    names = [n.text for n in steps[2].find_all("first-visit-telescope")]
    assert names == ["ТАЛ 200 K", "Цајс 110/2030 (рефрактор)"]
    assert all(n.tag == "span" for n in steps[2].find_all("first-visit-telescope"))
    assert "Отвеј" not in steps[2].text


def test_first_visit_step_three_en_uses_english_names_and_type(client):
    make_hours()
    _public_telescopes()
    _, steps = _step3(client, "en")
    assert [n.text for n in steps[2].find_all("first-visit-telescope")] == [
        "TAL 200 K",
        "Zeiss 110/2030 (refractor)",
    ]


def test_first_visit_step_three_other_type_has_no_brackets(client):
    make_hours()
    make_telescope(name_sr="Неко", name_en="Some scope", kind="other", is_public=True)
    _, steps = _step3(client)
    (name,) = steps[2].find_all("first-visit-telescope")
    assert name.text == "Неко"
    assert "(" not in name.text


def test_first_visit_step_three_links_to_the_telescopes_page(client):
    make_hours()
    _public_telescopes()
    _, steps = _step3(client)
    links = {a.get("href"): a.text for a in steps[2].find_all(tag="a")}
    assert links["/sr/teleskopi/"] == "Телескопи"


def test_first_visit_without_public_telescopes_has_two_steps(client):
    make_hours()
    make_telescope(name_sr="Отвеј 100/1600", is_public=False)
    section, steps = _step3(client)
    assert len(steps) == 2
    assert section.find_all("first-visit-telescope") == []
