"""The sky page after the polish (critique fixes, stage E3: AC-51, AC-63 and the date button).

Time is frozen at 2026-12-04 15:00Z (`freeze_sky_now`); the nights of 4 and 10 December exist.
Belgrade is UTC+1, so 16:12Z is 17:12 and 04:43Z is 05:43.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from tests.html_helpers import Node, classes, document_order, parse
from tests.sky_factories import make_night

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_sky_now", "no_site_url"),
]

PAGE = "/{lang}/nebo/"
DUSK = datetime(2026, 12, 10, 16, 12, tzinfo=UTC)
DAWN = datetime(2026, 12, 11, 4, 43, tzinfo=UTC)


def fetch(client, lang: str = "sr", **params) -> Node:
    response = client.get(PAGE.format(lang=lang), params)
    assert response.status_code == 200
    return parse(response.content.decode())


def night_of_10th(**overrides):
    fields = {"astronomical_dusk": DUSK, "astronomical_dawn": DAWN, **overrides}
    return make_night(date(2026, 12, 10), **fields)


# --- AC-51: the darkness summary and the details --------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "summary", "details"),
    [
        ("sr", "Потпуни мрак од 17:12 до 05:43.", "Сви тренуци сумрака"),
        ("sr-latn", "Potpuni mrak od 17:12 do 05:43.", "Svi trenuci sumraka"),
        ("en", "Full darkness from 17:12 to 05:43.", "All twilight times"),
    ],
)
def test_darkness_summary_names_the_dark_hours_and_the_details_are_titled(
    client, lang, summary, details
):
    night_of_10th()
    twilight = fetch(client, lang, datum="2026-12-10").one("sky-twilight")
    line = twilight.one("sky-darkness-summary")
    assert (line.tag, line.text) == ("p", summary)
    box = twilight.one("sky-twilight-details")
    assert box.tag == "details"
    assert box.find_all(tag="summary")[0].text == details


def test_darkness_summary_comes_before_the_details(client):
    night_of_10th()
    twilight = fetch(client, datum="2026-12-10").one("sky-twilight")
    order = document_order(twilight)
    assert order.index(twilight.one("sky-darkness-summary")) < order.index(
        twilight.one("sky-twilight-details")
    )
    assert (
        twilight.one("sky-darkness-summary")
        not in twilight.one("sky-twilight-details").descendants()
    )


def test_twilight_details_are_closed_by_default(client):
    night_of_10th()
    box = fetch(client, datum="2026-12-10").one("sky-twilight-details")
    assert box.get("open") is None


def test_both_twilight_tables_with_all_eight_events_are_inside_the_details(client):
    night_of_10th()
    twilight = fetch(client, datum="2026-12-10").one("sky-twilight")
    inside = set(map(id, twilight.one("sky-twilight-details").descendants()))
    events = twilight.find_all("sky-event")
    assert len(events) == 8
    assert all(id(e) in inside for e in events)
    headings = [h.text for h in twilight.one("sky-twilight-details").find_all(tag="h3")]
    assert headings == ["Вече", "Јутро"]


@pytest.mark.parametrize("missing", ["astronomical_dusk", "astronomical_dawn"])
@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("sr", "Ове ноћи нема потпуног мрака."),
        ("en", "There is no full darkness this night."),
    ],
)
def test_darkness_summary_without_dusk_or_dawn_says_there_is_no_full_darkness(
    client, missing, lang, expected
):
    night_of_10th(**{missing: None})
    line = fetch(client, lang, datum="2026-12-10").one("sky-twilight").one("sky-darkness-summary")
    assert line.text == expected


def test_darkness_summary_for_the_default_night_uses_the_stored_times(client):
    make_night(date(2026, 12, 4))  # N1: dusk 17:22:40Z, dawn 04:58:00Z the next morning
    line = fetch(client).one("sky-darkness-summary")
    assert line.text == "Потпуни мрак од 18:23 до 05:58."


# --- AC-63: the date form is the last block before the notes --------------------------------------


def test_date_form_follows_the_planets_and_precedes_the_note(client):
    make_night(date(2026, 12, 4))
    root = fetch(client)
    order = document_order(root)
    assert (
        order.index(root.one("sky-planets"))
        < order.index(root.one("sky-date-form"))
        < order.index(root.one("sky-note"))
    )


def test_date_form_follows_every_content_block_of_the_night(client):
    make_night(date(2026, 12, 4))
    root = fetch(client)
    order = document_order(root)
    form = order.index(root.one("sky-date-form"))
    for testid in ("sky-twilight", "sky-moon", "sky-planets"):
        assert order.index(root.one(testid)) < form, testid


def test_date_form_without_a_night_follows_the_empty_state(client):
    root = fetch(client, datum="2026-12-10")
    order = document_order(root)
    assert order.index(root.one("sky-empty")) < order.index(root.one("sky-date-form"))


def test_invalid_date_notice_stays_above_the_content(client):
    make_night(date(2026, 12, 4))
    root = fetch(client, datum="1999-01-01")
    order = document_order(root)
    assert order.index(root.one("sky-date-invalid")) < order.index(root.one("sky-twilight"))
    assert order.index(root.one("sky-date-invalid")) < order.index(root.one("sky-date-form"))


def test_date_form_has_a_date_input_named_datum_and_a_submit_labelled_show(client):
    make_night(date(2026, 12, 4))
    form = fetch(client).one("sky-date-form")
    assert form.one("sky-date-input").get("name") == "datum"
    assert form.one("sky-date-submit").text == "Прикажи"


# --- the submit button is secondary ---------------------------------------------------------------


def test_date_form_submit_is_a_secondary_button(client):
    make_night(date(2026, 12, 4))
    button = fetch(client).one("sky-date-submit")
    assert {"btn", "secondary"} <= set(classes(button))


def test_the_page_has_one_filled_button_and_it_is_the_invitation(client):
    make_night(date(2026, 12, 4))
    from tests.sky_factories import make_observatory_hours, make_site_settings

    make_observatory_hours()
    make_site_settings()
    root = fetch(client)
    filled = [
        n
        for n in root.descendants()
        if "btn" in classes(n)
        and "secondary" not in classes(n)
        and n.tag in {"a", "button"}
        and "site-header" not in _ancestors_testids(n)
    ]
    assert [n.get("data-testid") for n in filled] == ["next-visit-directions"]


def _ancestors_testids(node: Node) -> set[str]:
    found = set()
    parent = node.parent
    while parent is not None:
        if parent.get("data-testid"):
            found.add(parent.get("data-testid"))
        parent = parent.parent
    return found


# --- the order of the whole page ---------------------------------------------------------


def _first_by_class(root: Node, name: str) -> Node:
    found = [n for n in root.descendants() if name in classes(n)]
    assert found, f"no element with class {name!r}"
    return found[0]


def test_neighbour_night_links_come_before_the_darkness_summary_and_outside_the_date_form(client):
    make_night(date(2026, 12, 4))
    root = fetch(client)
    nav = _first_by_class(root, "sky-nav")
    order = document_order(root)
    assert order.index(nav) < order.index(root.one("sky-darkness-summary"))
    assert nav not in root.one("sky-date-form").descendants()
    assert root.one("sky-date-form") not in nav.descendants()
    assert root.one("sky-next") in nav.descendants()


def test_page_blocks_follow_the_agreed_order_with_observation_records(client):
    from tests.observation_factories import make_observation
    from tests.sky_factories import make_observatory_hours, make_site_settings

    make_observatory_hours()
    make_site_settings()
    make_night(date(2026, 12, 4))
    make_observation(date(2026, 12, 4), slug="zapis")
    root = fetch(client)
    order = document_order(root)
    wanted = [
        _first_by_class(root, "page-head"),
        _first_by_class(root, "sky-nav"),
        root.one("sky-twilight"),
        root.one("sky-moon"),
        root.one("sky-planets"),
        root.one("sky-observations"),
        root.one("sky-date-form"),
        root.one("sky-note"),
        root.one("next-visit"),
    ]
    positions = [order.index(n) for n in wanted]
    assert positions == sorted(positions)
