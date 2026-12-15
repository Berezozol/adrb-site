"""The page "About the society" (critique fixes, stage E3: AC-59).

The first history section is called like the page ("О друштву") and must not repeat it as an `h2`;
presidents are compact cards with the biography inside `<details>`; founders and board members
show the biography at once. The real `content/founders.json` is loaded.
"""

from __future__ import annotations

from io import StringIO

import pytest
from django.core.management import call_command

from apps.society.models import Person
from tests.html_helpers import CYRILLIC, Node, classes, parse
from tests.society_factories import make_person, make_section

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_summer"),
]

PAGE_TITLE = {"sr": "О друштву", "en": "About the society"}
BIOGRAPHY = {"sr": "Биографија", "en": "Biography"}


def about(client, lang: str = "sr") -> Node:
    response = client.get(f"/{lang}/o-drustvu/")
    assert response.status_code == 200
    return parse(response.content.decode())


@pytest.fixture
def real_content():
    call_command("load_content", stdout=StringIO())


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_real_about_has_no_h2_equal_to_the_page_title(client, real_content, lang):
    root = about(client, lang)
    (h1,) = root.find_all(tag="h1")
    assert h1.text == PAGE_TITLE[lang]
    assert PAGE_TITLE[lang] not in [h.text for h in root.find_all(tag="h2")]


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_real_about_keeps_four_history_sections_the_first_labelled_by_the_page_title(
    client, real_content, lang
):
    sections = about(client, lang).find_all("history-section")
    assert len(sections) == 4
    assert sections[0].get("aria-label") == PAGE_TITLE[lang]
    assert sections[0].find_all(tag="h2") == []
    assert sections[0].text  # the body is still there


def test_real_about_other_history_sections_keep_their_h2(client, real_content):
    sections = about(client).find_all("history-section")
    assert [s.find_all(tag="h2")[0].text for s in sections[1:]] == [
        "Оснивање и предратне године",
        "Обнова и Народна опсерваторија",
        "Посматрања кроз деценије",
    ]


def test_real_about_presidents_are_rows_of_a_roll_with_the_biography_in_details(
    client, real_content
):
    """N7, AC-76: presidents are `li` rows of `ol.people-roll`, not cards."""
    cards = about(client).one("people-presidents").find_all("person-card")
    assert len(cards) == Person.objects.filter(role="president").count() > 0
    for card in cards:
        assert card.tag == "li"
        assert "card" not in classes(card)
        assert "person-card--compact" not in classes(card)
        (details,) = card.find_all("person-bio-details")
        assert details.tag == "details"
        assert details.find_all(tag="summary")[0].text == BIOGRAPHY["sr"]
        assert details.get("open") is None


def test_real_about_presidents_biography_summary_in_english(client, real_content):
    card = about(client, "en").one("people-presidents").find_all("person-card")[0]
    assert card.one("person-bio-details").find_all(tag="summary")[0].text == BIOGRAPHY["en"]


def test_real_about_founders_show_the_biography_at_once(client, real_content):
    founders = about(client).one("people-founders")
    cards = founders.find_all("person-card")
    assert len(cards) == 2
    assert founders.find_all("person-bio-details") == []
    assert founders.find_all(tag="details") == []
    for card in cards:
        assert "person-card--compact" not in classes(card)
        assert "card" in classes(card)  # founders keep the card (AC-76: only presidents change)
        assert "bio" in {c for n in card.descendants() for c in classes(n)}


def test_real_about_presidents_names_and_years_stay_visible_outside_details(client, real_content):
    card = about(client).one("people-presidents").find_all("person-card")[0]
    details = card.one("person-bio-details")
    assert card.find_all(tag="h3")[0].text
    assert card.find_all(tag="h3")[0] not in details.descendants()
    assert card.one("person-years") not in details.descendants()


# --- synthetic data -----------------------------------------------------------------------------


def test_history_section_titled_like_the_page_has_no_heading_but_another_one_has(client):
    make_section(title_sr="О друштву", title_en="About the society", body_sr="Увод", order=1)
    make_section(title_sr="Почеци", body_sr="Тело", order=2)
    first, second = about(client).find_all("history-section")
    assert first.find_all(tag="h2") == []
    assert first.get("aria-label") == "О друштву"
    assert [h.text for h in second.find_all(tag="h2")] == ["Почеци"]


def test_board_member_biography_is_visible_at_once(client):
    make_person(name_sr="Члан", role="board", bio_sr="Биографија члана")
    board = about(client).one("people-board")
    assert board.find_all(tag="details") == []
    assert "Биографија члана" in board.text


def test_president_without_a_biography_has_no_empty_details(client):
    make_person(name_sr="Председник", role="president")
    card = about(client).one("people-presidents").one("person-card")
    assert card.find_all("person-bio-details") == []
    assert card.tag == "li"
    assert "card" not in classes(card)


def test_president_biography_markup_is_escaped_inside_details(client):
    make_person(name_sr="Председник", role="president", bio_sr="<script>alert(1)</script>")
    details = about(client).one("people-presidents").one("person-bio-details")
    assert details.find_all(tag="script") == []


# --- N7, AC-76: the presidents are a roll (an ordered list), the founders are cards ---------------


def roll_of(root: Node) -> Node:
    (roll,) = [
        n
        for n in root.one("people-presidents").descendants()
        if n.tag == "ol" and "people-roll" in classes(n)
    ]
    return roll


def make_presidents() -> None:
    make_person(
        name_sr="Милан Јовановић",
        name_en="Milan Jovanović",
        role="president",
        year_from=1934,
        year_to=1946,
        order=1,
        bio_sr="Први председник.",
        bio_en="The first one.",
    )
    make_person(
        name_sr="Петар Петровић",
        name_en="Petar Petrović",
        role="president",
        year_from=1946,
        year_to=1960,
        order=2,
    )
    make_person(name_sr="Ана Анић", name_en="Ana Anić", role="president", year_from=2020, order=3)


def test_presidents_are_an_ordered_list_with_one_row_per_person_in_the_order_field(client):
    make_presidents()
    root = about(client)
    roll = roll_of(root)
    rows = [c for c in roll.children if isinstance(c, Node)]
    assert [r.tag for r in rows] == ["li", "li", "li"]
    assert [r.get("data-testid") for r in rows] == ["person-card"] * 3
    assert [r.find_all(tag="h3")[0].text for r in rows] == [
        "Милан Јовановић",
        "Петар Петровић",
        "Ана Анић",
    ]
    assert roll.find_all("person-card") == rows


def test_presidents_order_follows_the_order_field_not_the_creation_order(client):
    make_person(name_sr="Други", role="president", order=2)
    make_person(name_sr="Први", role="president", order=1)
    rows = roll_of(about(client)).find_all("person-card")
    assert [r.find_all(tag="h3")[0].text for r in rows] == ["Први", "Други"]


def test_presidents_section_has_no_card_at_all(client):
    make_presidents()
    section = about(client).one("people-presidents")
    assert [n for n in section.descendants() if "card" in classes(n)] == []
    assert [n for n in section.descendants() if "person-card--compact" in classes(n)] == []
    assert [n for n in section.descendants() if n.tag == "article"] == []


def test_presidents_row_shows_the_name_and_the_years_and_no_photo(client):
    make_presidents()
    first, second, third = roll_of(about(client)).find_all("person-card")
    assert first.one("person-years").text == "1934–1946"
    assert second.one("person-years").text == "1946–1960"
    assert third.one("person-years").text == "од 2020."
    assert [n for n in first.descendants() if n.tag == "img"] == []


def test_presidents_biography_is_in_details_under_the_row_only_when_there_is_one(client):
    make_presidents()
    first, second, third = roll_of(about(client)).find_all("person-card")
    (details,) = first.find_all("person-bio-details")
    assert details.tag == "details"
    assert details.get("open") is None
    assert details.find_all(tag="summary")[0].text == BIOGRAPHY["sr"]
    assert "Први председник." in details.text
    assert "Први председник." not in first.find_all(tag="h3")[0].text
    assert second.find_all("person-bio-details") == []
    assert third.find_all("person-bio-details") == []


def test_presidents_row_with_a_photo_shows_the_portrait_64_by_80_with_its_credit(client):
    """AC-5 (demo content spec): a roll row shows the portrait 64x80 and the credit line."""
    from django.core.files.base import ContentFile

    from tests.society_factories import image_bytes

    person = make_person(name_sr="Са сликом", role="president", order=1, photo_credit="Jane Doe")
    person.photo.save("p.png", ContentFile(image_bytes("PNG", (10, 8))), save=True)
    row = roll_of(about(client)).one("person-card")
    images = [n for n in row.descendants() if n.tag == "img"]
    assert len(images) == 1
    assert (images[0].get("width"), images[0].get("height")) == ("64", "80")
    assert row.one("person-photo") is images[0]
    assert row.one("photo-credit").text.startswith("Фото: Jane Doe")


@pytest.mark.parametrize(
    ("lang", "biography", "years"),
    [("sr", "Биографија", "1934–1946"), ("en", "Biography", "1934–1946")],
)
def test_presidents_roll_in_the_language_of_the_page(client, lang, biography, years):
    make_presidents()
    name = {"sr": "Милан Јовановић", "en": "Milan Jovanović"}[lang]
    first = roll_of(about(client, lang)).find_all("person-card")[0]
    assert first.find_all(tag="h3")[0].text == name
    assert first.one("person-years").text == years
    assert first.find_all(tag="summary")[0].text == biography


def test_presidents_roll_in_latin_script_has_no_cyrillic(client):
    make_presidents()
    root = about(client, "sr-latn")
    assert CYRILLIC.search(root.one("people-presidents").text) is None
    first = roll_of(root).find_all("person-card")[0]
    assert first.find_all(tag="h3")[0].text == "Milan Jovanović"


def test_founders_and_board_are_not_rolls(client):
    make_person(name_sr="Основач", role="founder", order=1)
    make_person(name_sr="Члан", role="board", order=1)
    root = about(client)
    assert [n for n in root.descendants() if "people-roll" in classes(n)] == []
    assert "card" in classes(root.one("people-founders").one("person-card"))
    assert "card" in classes(root.one("people-board").one("person-card"))
