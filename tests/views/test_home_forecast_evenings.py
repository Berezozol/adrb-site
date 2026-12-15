"""F1, F15 (AC-1 .. AC-4, AC-29, AC-30): the forecast block of the home page shows the evenings of
the observatory; the forecast page keeps its three nights.

Spec 2026-12-14. Conditions: the observatory is open on Fridays and Saturdays from 20:00 without a
closing time (window 20:00-23:00 Belgrade), the society has a phone. 2026-12-14 is a Monday, so the
evenings are Fri 2026-12-18 and Sat 2026-12-19. "The snapshots cover a night" is
`tests.sky_factories.make_cover` (both sources have every point of the whole UTC day).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine

from tests.html_helpers import Node, href_of, parse
from tests.sky_factories import make_cover, make_observatory_hours, make_site_settings

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_site_url", "forecast_mock", "isolated_media"),
]

LANGS = ["sr", "sr-latn", "en"]
MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
THU = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)  # Thursday 12:00
FRI = datetime(2026, 12, 18, 11, 0, tzinfo=UTC)  # Friday 12:00
D = {n: date(2026, 12, n) for n in range(14, 21)}

OTHER_NIGHTS = {
    "sr": "Прогноза за вечери када је опсерваторија затворена",
    "en": "Forecast for the evenings when the observatory is closed",
}


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def fetch(client, path: str, at: datetime) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


def cards(scope: Node) -> dict[str | None, Node]:
    return {d.get("data-date"): d for d in scope.find_all("forecast-day")}


def cover(days, at: datetime, **kwargs) -> None:
    make_cover([D[n] for n in days], now=at, **kwargs)


# --- AC-1: Monday, the evenings are four days away ------------------------------------------------


def test_home_monday_replaces_the_two_not_yet_cards_with_one_pending_line(client):
    """Owner's decision of 2026-12-15 (F3): no cards while no shown evening has a verdict."""
    cover([14, 15, 16], MON)
    widget = fetch(client, "/sr/", MON).one("forecast-verdict")
    assert cards(widget) == {}
    assert widget.find_all("forecast-day") == []
    assert widget.find_all("forecast-closed") == []
    assert widget.one("forecast-pending").text == "Прогноза за петак стиже у среду, 16. децембра."


def test_home_monday_links_the_closed_nights_to_the_forecast_page_in_one_line(client):
    cover([14, 15, 16], MON)
    widget = fetch(client, "/sr/", MON).one("forecast-verdict")
    line = widget.one("forecast-other-nights")
    assert line.tag == "p"
    assert OTHER_NIGHTS["sr"] in line.text
    assert href_of(line).removeprefix("http://testserver") == "/sr/prognoza/"


def test_home_monday_other_nights_line_in_english(client):
    cover([14, 15, 16], MON)
    line = fetch(client, "/en/", MON).one("forecast-other-nights")
    assert OTHER_NIGHTS["en"] in line.text
    assert href_of(line).removeprefix("http://testserver") == "/en/prognoza/"


# --- AC-2, AC-3: Thursday and Friday -------------------------------------------------------


def test_home_thursday_shows_the_two_evenings_with_verdicts_and_a_line_for_the_closed_night(client):
    cover([17, 18, 19], THU)
    widget = fetch(client, "/sr/", THU).one("forecast-verdict")
    shown = cards(widget)
    assert list(shown) == ["2026-12-18", "2026-12-19"]
    for card in shown.values():
        assert card.get("data-session") == "true"
        assert card.one("verdict-badge").text
    assert shown["2026-12-18"].get("data-verdict") == "go"
    assert widget.one("forecast-other-nights") is not None  # Thursday is closed


def test_home_friday_shows_tonight_and_tomorrow_and_no_ordinary_night_card(client):
    cover([18, 19, 20], FRI)
    widget = fetch(client, "/sr/", FRI).one("forecast-verdict")
    shown = cards(widget)
    assert list(shown) == ["2026-12-18", "2026-12-19"]
    assert shown["2026-12-18"].get("data-verdict") == "go"
    assert shown["2026-12-18"].one("verdict-badge").text
    assert [c.get("data-session") for c in shown.values()] == ["true", "true"]
    assert [c for c in shown.values() if c.get("data-session") == "false"] == []
    assert widget.find_all("forecast-closed") == []


def test_home_forecast_cards_are_in_date_order_and_each_has_its_name_and_window(client):
    cover([17, 18, 19], THU)
    widget = fetch(client, "/en/", THU).one("forecast-verdict")
    shown = cards(widget)
    assert [c.one("forecast-day-name").text for c in shown.values()] == [
        "Friday, 18 December 2026",
        "Saturday, 19 December 2026",
    ]
    assert [c.one("forecast-window").text for c in shown.values()] == [
        "Forecast for 20:00–23:00"
    ] * 2


# --- AC-4: the page keeps its three nights -------------------------------------------------


def test_forecast_page_monday_still_shows_three_nights_each_closed(client):
    cover([14, 15, 16], MON)
    root = fetch(client, "/sr/prognoza/", MON)
    shown = cards(root)
    assert list(shown) == ["2026-12-14", "2026-12-15", "2026-12-16"]
    assert [c.get("data-session") for c in shown.values()] == ["false"] * 3
    assert len(root.find_all("forecast-closed")) == 3
    assert root.find_all("forecast-other-nights") == []


def test_forecast_page_monday_names_the_next_evening_and_when_its_forecast_arrives(client):
    cover([14, 15, 16], MON)
    note = fetch(client, "/sr/prognoza/", MON).one("forecast-next-session")
    assert note.text == (
        "Следеће јавно посматрање на опсерваторији: петак, 18. децембар 2026. "
        "Прогноза за њега стиже два дана раније (среда, 16. децембар)."
    )


# --- AC-29: the stale notice names the stale source ----------------------------------------

STALE = {
    "sr": "Застарели подаци: {names}; приказани су последњи примљени подаци.",
    "en": "Out of date: {names}; the latest received data is shown.",
}
PAGES = {"home": "/{lang}/", "page": "/{lang}/prognoza/"}


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_notice_names_7timer_when_only_it_is_out_of_date(client, page, lang):
    cover([17, 18, 19], THU, seventimer_age=timedelta(hours=10))
    note = fetch(client, PAGES[page].format(lang=lang), THU).one("forecast-stale")
    assert note.text == STALE[lang].format(names="7Timer")


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_notice_names_open_meteo_when_only_it_is_out_of_date(client, page):
    cover([17, 18, 19], THU, open_meteo_age=timedelta(hours=4))
    note = fetch(client, PAGES[page].format(lang="en"), THU).one("forecast-stale")
    assert note.text == STALE["en"].format(names="Open-Meteo")


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_stale_notice_lists_both_sources_in_the_order_of_the_sources_block(client, page, lang):
    cover(
        [17, 18, 19],
        THU,
        seventimer_age=timedelta(hours=10),
        open_meteo_age=timedelta(hours=4),
    )
    note = fetch(client, PAGES[page].format(lang=lang), THU).one("forecast-stale")
    assert note.text == STALE[lang].format(names="7Timer, Open-Meteo")


@pytest.mark.parametrize("page", PAGES, ids=list(PAGES))
def test_fresh_sources_have_no_stale_notice_and_no_stale_mark(client, page):
    cover([17, 18, 19], THU)
    root = fetch(client, PAGES[page].format(lang="sr"), THU)
    assert root.find_all("forecast-stale") == []
    assert root.find_all("verdict-stale") == []


# --- AC-30: each verdict card says it rests on stale data ----------------------------------

VERDICT_STALE = {
    "sr": "по застарелим подацима",
    "sr-latn": "po zastarelim podacima",
    "en": "based on out-of-date data",
}


def assert_stale_right_after_the_badge(card: Node, text: str) -> None:
    badge, stale = card.one("verdict-badge"), card.one("verdict-stale")
    siblings = [c for c in badge.parent.children if isinstance(c, Node)]  # type: ignore[union-attr]
    assert stale.parent is badge.parent
    assert siblings[siblings.index(badge) + 1] is stale
    assert stale.text == text


@pytest.mark.parametrize("lang", LANGS)
def test_home_stale_data_marks_every_card_with_a_verdict(client, lang):
    cover([17, 18, 19], THU, seventimer_age=timedelta(hours=10))
    shown = cards(fetch(client, f"/{lang}/", THU).one("forecast-verdict"))
    assert list(shown) == ["2026-12-18", "2026-12-19"]
    for card in shown.values():
        assert_stale_right_after_the_badge(card, VERDICT_STALE[lang])


@pytest.mark.parametrize("lang", LANGS)
def test_forecast_page_stale_data_marks_every_night_with_a_verdict(client, lang):
    cover([17, 18, 19], THU, seventimer_age=timedelta(hours=10))
    shown = cards(fetch(client, f"/{lang}/prognoza/", THU))
    assert list(shown) == ["2026-12-17", "2026-12-18", "2026-12-19"]
    for card in shown.values():
        assert_stale_right_after_the_badge(card, VERDICT_STALE[lang])


def test_card_without_a_verdict_has_no_stale_mark_although_the_data_is_old(client):
    """Friday has a verdict, Saturday is not covered: only the first card carries the mark."""
    cover([17, 18], THU, seventimer_age=timedelta(hours=10))
    shown = cards(fetch(client, "/sr/", THU).one("forecast-verdict"))
    assert len(shown["2026-12-18"].find_all("verdict-stale")) == 1
    assert shown["2026-12-19"].find_all("verdict-stale") == []
    assert shown["2026-12-19"].find_all("verdict-badge") == []
