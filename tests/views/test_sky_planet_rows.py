"""Visible planets on `/nebo/` are rows of a list, not cards (N8, AC-80).

`li[data-testid=sky-planet][data-visible=true]` has no class `card`; its testids `planet-when`,
`planet-altitude` and `planet-direction` and the `dl` with captions stay. With 720 px the page
shows one row of captions above the list (`aria-hidden`; the `dt` stay for the screen reader).
Planets under the horizon stay pills; their frame is not dashed (a dash means "no data"), which is
CSS and is checked in `e2e/`. Time is frozen at 2026-12-04 16:00 Belgrade, the set N1 is the night.
"""

from __future__ import annotations

from datetime import date

import pytest

from tests.html_helpers import Node, classes, parse
from tests.sky_factories import ALL_PLANETS_VISIBLE, NO_PLANETS_VISIBLE, make_night

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_sky_now", "no_site_url"),
]

PAGE = "/{lang}/nebo/"
LANGS = ["sr", "sr-latn", "en"]
HEADERS = {
    "sr": ["Планета", "Када", "Највише", "Правац"],
    "sr-latn": ["Planeta", "Kada", "Najviše", "Pravac"],
    "en": ["Planet", "When", "Highest", "Direction"],
}


def sky(client, lang: str = "sr") -> Node:
    response = client.get(PAGE.format(lang=lang))
    assert response.status_code == 200
    return parse(response.content.decode())


def visible(root: Node) -> list[Node]:
    return [p for p in root.find_all("sky-planet") if p.get("data-visible") == "true"]


@pytest.fixture
def n1():
    return make_night(date(2026, 12, 4))


@pytest.mark.parametrize("lang", LANGS)
def test_visible_planets_are_list_rows_without_the_card_class(client, n1, lang):
    root = sky(client, lang)
    rows = visible(root)
    assert [p.get("data-body") for p in rows] == ["venus", "saturn", "jupiter"]
    (listing,) = [
        n
        for n in root.one("sky-planets").descendants()
        if n.tag == "ul" and "sky-planets" in classes(n)
    ]
    for row in rows:
        assert row.tag == "li"
        assert row.parent is listing
        assert "card" not in classes(row)


def test_visible_planet_row_keeps_the_three_values_and_the_captions(client, n1):
    venus = visible(sky(client, "sr"))[0]
    assert venus.get("data-body") == "venus"
    assert venus.find_all(tag="h3")[0].text == "Венера"
    assert "од сумрака" in venus.one("planet-when").text
    assert "18:40" in venus.one("planet-when").text
    assert "18°" in venus.one("planet-altitude").text
    assert venus.one("planet-direction").text == "југозапад"
    (dl,) = venus.find_all(tag="dl")
    assert [dt.text for dt in dl.find_all(tag="dt")] == ["Када", "Највише", "Правац"]
    assert [dd.get("data-testid") for dd in dl.find_all(tag="dd")] == [
        "planet-when",
        "planet-altitude",
        "planet-direction",
    ]


def test_visible_planet_row_keeps_the_period_badge(client, n1):
    venus = visible(sky(client, "en"))[0]
    assert venus.get("data-period") == "evening"
    badges = [n for n in venus.descendants() if "badge" in classes(n)]
    assert len(badges) == 1
    assert badges[0].text


@pytest.mark.parametrize("lang", LANGS)
def test_planets_have_one_hidden_row_of_column_captions_above_the_list(client, n1, lang):
    root = sky(client, lang)
    section = root.one("sky-planets")
    order = list(section.descendants())
    (listing,) = [n for n in order if n.tag == "ul" and "sky-planets" in classes(n)]
    heads = [
        n
        for n in order[: order.index(listing)]
        if n.get("aria-hidden") == "true" and all(w in n.text for w in HEADERS[lang])
    ]
    assert heads, "no aria-hidden row of captions before the list"
    caption_row = heads[-1]  # the innermost node that holds all four captions
    positions = [caption_row.text.index(w) for w in HEADERS[lang]]
    assert positions == sorted(positions)
    assert listing not in caption_row.descendants()


def test_the_captions_of_the_rows_stay_for_the_screen_reader(client, n1):
    for row in visible(sky(client, "en")):
        assert [dt.text for dt in row.find_all(tag="dt")] == ["When", "Highest", "Direction"]
        assert [n for n in row.descendants() if n.tag == "dt" and n.get("aria-hidden")] == []


def test_planets_under_the_horizon_are_pills_with_data_and_no_values(client, n1):
    root = sky(client, "sr")
    hidden = [p for p in root.find_all("sky-planet") if p.get("data-visible") == "false"]
    assert [p.get("data-body") for p in hidden] == ["mercury", "mars"]
    assert [p.text for p in hidden] == ["Меркур", "Марс"]
    for pill in hidden:
        assert "card" not in classes(pill)
        assert pill.find_all("planet-when") == []
        assert pill.find_all("planet-altitude") == []
        assert pill.find_all("planet-direction") == []


def test_all_five_planets_visible_make_five_rows_by_start_time(client):
    make_night(date(2026, 12, 4), planets=ALL_PLANETS_VISIBLE)
    root = sky(client, "en")
    rows = visible(root)
    assert len(rows) == 5
    assert all("card" not in classes(r) for r in rows)
    assert [p for p in root.find_all("sky-planet") if p.get("data-visible") == "false"] == []


def test_no_visible_planets_has_no_list_and_no_caption_row(client):
    make_night(date(2026, 12, 4), planets=NO_PLANETS_VISIBLE)
    root = sky(client, "en")
    assert visible(root) == []
    assert [n for n in root.descendants() if n.tag == "ul" and "sky-planets" in classes(n)] == []
    assert [
        n
        for n in root.one("sky-planets").descendants()
        if n.get("aria-hidden") == "true" and "Planet" in n.text
    ] == []
