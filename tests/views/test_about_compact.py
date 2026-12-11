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
from tests.html_helpers import Node, classes, parse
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


def test_real_about_presidents_are_compact_cards_with_the_biography_in_details(
    client, real_content
):
    cards = about(client).one("people-presidents").find_all("person-card")
    assert len(cards) == Person.objects.filter(role="president").count() > 0
    for card in cards:
        assert "person-card--compact" in classes(card)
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
    assert "person-card--compact" in classes(card)


def test_president_biography_markup_is_escaped_inside_details(client):
    make_person(name_sr="Председник", role="president", bio_sr="<script>alert(1)</script>")
    details = about(client).one("people-presidents").one("person-bio-details")
    assert details.find_all(tag="script") == []
