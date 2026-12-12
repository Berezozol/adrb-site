"""Small fixes of the N11 and N12 passes that need a page (AC-87, AC-92).

AC-87: the English footer says "Since 1934", not "From 1934" (Serbian "Од 1934." is right as it is).
AC-92: the link "Prices" on the schedule page stands on its own line, `p.link-row`, so that its
tap target is a whole line (the 44 px height itself is checked in `e2e/`).
"""

from __future__ import annotations

import pytest

from tests.html_helpers import Node, classes, parse
from tests.society_factories import make_hours, make_meeting, make_price

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_summer", "no_site_url", "forecast_mock", "isolated_media"),
]

EN_PAGES = [
    "",
    "prognoza/",
    "nebo/",
    "mars/",
    "dogadjaji/",
    "dogadjaji/arhiva/",
    "blog/",
    "raspored/",
    "cene/",
    "teleskopi/",
    "o-drustvu/",
    "kontakt/",
]


def get(client, path: str) -> str:
    response = client.get(path)
    assert response.status_code == 200
    return response.content.decode()


# --- AC-87 ------------------------------------------------------------------------------------


def test_footer_in_english_says_since_1934_and_keeps_the_rest_of_the_line(client):
    footer = parse(get(client, "/en/")).one("site-footer")
    text = footer.text
    assert "Since 1934" in text
    assert "The oldest astronomical society in the Balkans" in text
    assert text.index("Since 1934") < text.index("The oldest astronomical society in the Balkans")
    assert "From 1934" not in text


@pytest.mark.parametrize("path", EN_PAGES, ids=lambda p: p.strip("/") or "home")
def test_english_pages_never_say_from_1934(client, path):
    html = get(client, f"/en/{path}")
    assert "From 1934" not in html
    assert "Since 1934" in parse(html).one("site-footer").text


@pytest.mark.parametrize(
    ("lang", "text"),
    [("sr", "од 1934."), ("sr-latn", "od 1934.")],
)
def test_footer_in_serbian_keeps_od_1934_in_lower_case(client, lang, text):
    footer = parse(get(client, f"/{lang}/")).one("site-footer")
    assert text in footer.text
    assert "Since 1934" not in footer.text


# --- AC-92: "Prices" on the schedule page is a line of its own ------------------------------------


@pytest.fixture
def full_schedule():
    make_hours(note_sr="Проверите телефоном", note_en="Check by phone")
    make_meeting()
    make_price()


def price_links(root: Node, lang: str) -> list[Node]:
    page = root.one("page-schedule")
    return [
        n
        for n in page.descendants()
        if n.tag == "a" and (n.get("href") or "").endswith(f"/{lang}/cene/")
    ]


@pytest.mark.parametrize(("lang", "word"), [("sr", "Цене"), ("sr-latn", "Cene"), ("en", "Prices")])
def test_schedule_prices_link_stands_in_its_own_link_row_paragraph(
    client, full_schedule, lang, word
):
    root = parse(get(client, f"/{lang}/raspored/"))
    links = price_links(root, lang)
    assert links, "the schedule page has no link to the prices"
    link = links[0]
    assert word in link.text
    paragraph = link.parent
    assert paragraph is not None
    assert (paragraph.tag, "link-row" in classes(paragraph)) == ("p", True)


def test_schedule_prices_link_row_holds_only_the_link(client, full_schedule):
    """A row of its own: the paragraph is the link and nothing else (no sentence around it)."""
    root = parse(get(client, "/en/raspored/"))
    link = price_links(root, "en")[0]
    paragraph = link.parent
    assert paragraph is not None
    assert paragraph.text == link.text
    assert [c for c in paragraph.children if isinstance(c, Node)] == [link]


def test_schedule_prices_link_is_not_inside_a_running_text_paragraph(client, full_schedule):
    root = parse(get(client, "/sr/raspored/"))
    for link in price_links(root, "sr"):
        assert link.parent is not None and link.parent.tag != "dd"
        assert link.parent.tag != "li"
        assert "link-row" in classes(link.parent)
