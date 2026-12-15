"""The forecast page: an observatory evening without a forecast is a state card; the order of the
sections (N10: AC-84, AC-85, AC-86).

Conditions: H (the observatory on Fridays and Saturdays from 20:00), S (phone, e-mail) and the
moments T1 (Thursday 2026-12-10 16:00, nights 10-12 December; the evenings are Fri 11 and Sat 12),
T2 (Thursday 23:30: nights 11-13) and an own moment on Saturday 12 December. The forecast of a
night appears two days ahead: before that its absence is "not_yet", after that "unavailable".
Serbian strings are those of section 2 of the proposal; the English ones follow the msgids of the
page (the card's "arrives" sentence is checked by its fragment).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine

from apps.society.models import OpeningHours
from tests.html_helpers import (
    Node,
    by_class,
    classes,
    document_order,
    find_by_id,
    href_of,
    parse,
)
from tests.sky_factories import (
    T1,
    T2,
    make_cover,
    make_observatory_hours,
    make_site_settings,
    utc,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_site_url", "forecast_mock", "isolated_media"),
]

PAGE = "/{lang}/prognoza/"
LANGS = ["sr", "sr-latn", "en"]
THU, FRI, SAT, SUN = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 13)
SATURDAY_AFTERNOON = datetime(2026, 12, 12, 15, 0, tzinfo=UTC)  # Saturday 16:00 Belgrade
SUNDAY_AFTERNOON = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)

SESSION = {
    "sr": "Отворено ако је ведро",
    "sr-latn": "Otvoreno ako je vedro",
    "en": "Open if the sky is clear",
}
SATURDAY_NAME = {
    "sr": "Субота, 12. децембар 2026",
    "sr-latn": "Subota, 12. decembar 2026",
    "en": "Saturday, 12 December 2026",
}
UNAVAILABLE = {
    "sr": "Прогноза тренутно није доступна.",
    "sr-latn": "Prognoza trenutno nije dostupna.",
    "en": "The forecast is not available right now.",
}
PHONE_CHECK = {
    "sr": "Да ли посматрамо, питајте телефоном: 011 303-2133",
    "sr-latn": "Da li posmatramo, pitajte telefonom: 011 303-2133",
    "en": "Ask by phone whether we are observing: 011 303-2133",
}
OPEN_BUT_NO_FORECAST = {
    "sr": "Субота, 12. децембар: опсерваторија је отворена; прогноза тренутно није доступна.",
    "sr-latn": "Subota, 12. decembar: opservatorija je otvorena; prognoza trenutno nije dostupna.",
    "en": (
        "Saturday, 12 December: the observatory is open; the forecast is not available right now."
    ),
}


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def only_saturdays() -> None:
    OpeningHours.objects.all().delete()
    make_observatory_hours(weekdays=(6,))


def fetch(client, template: str, lang: str, at: datetime = T1) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(template.format(lang=lang))
    assert response.status_code == 200
    return parse(response.content.decode())


def days_section(root: Node) -> Node:
    return find_by_id(root, "days-title").parent  # type: ignore[return-value]


def day_cards(root: Node) -> dict[str | None, Node]:
    return {d.get("data-date"): d for d in root.find_all("forecast-day")}


def phones_in_days(root: Node) -> list[Node]:
    return days_section(root).find_all("phone-check")


def ancestors(node: Node) -> list[Node]:
    found: list[Node] = []
    parent = node.parent
    while parent is not None:
        found.append(parent)
        parent = parent.parent
    return found


# --- AC-84: an observatory evening without a forecast is a card in its place ---------------------


@pytest.mark.parametrize("lang", LANGS)
def test_unavailable_observatory_evening_is_a_state_card_between_the_nights_by_date(client, lang):
    make_cover([THU, FRI], now=T1)  # Saturday 12 December is the evening without data
    root = fetch(client, PAGE, lang)
    cards = day_cards(root)
    assert list(cards) == ["2026-12-10", "2026-12-11", "2026-12-12"]
    card = cards["2026-12-12"]
    assert card.tag == "li"
    assert {"forecast-day", "forecast-day-session", "forecast-day--no-data"} <= set(classes(card))
    assert card.get("data-session") == "true"
    assert card.get("data-reason") == "unavailable"
    assert card.parent is root.one("forecast-days")
    assert [
        c.get("data-date") for c in root.one("forecast-days").children if isinstance(c, Node)
    ] == [
        "2026-12-10",
        "2026-12-11",
        "2026-12-12",
    ]


@pytest.mark.parametrize("lang", LANGS)
def test_unavailable_evening_card_has_the_date_the_session_line_the_state_and_the_phone(
    client, lang
):
    make_cover([THU, FRI], now=T1)
    card = day_cards(fetch(client, PAGE, lang))["2026-12-12"]
    (name,) = by_class(card, "forecast-day-name", "h3")
    assert name.text == SATURDAY_NAME[lang]
    (session,) = by_class(card, "forecast-session", "p")
    assert session.text == SESSION[lang]
    assert [n for n in session.descendants() if n.tag == "svg"] != []  # the dome icon
    state = card.one("forecast-no-data")
    assert (state.tag, state.text) == ("p", UNAVAILABLE[lang])
    phone = card.one("phone-check")
    assert phone.text == PHONE_CHECK[lang]
    assert href_of(phone) == "tel:+381113032133"


def test_unavailable_evening_card_has_no_verdict_badge_reasons_or_closed_line(client):
    make_cover([THU, FRI], now=T1)
    card = day_cards(fetch(client, PAGE, "en"))["2026-12-12"]
    for testid in ("verdict-badge", "verdict-reason", "verdict-reasons", "forecast-closed"):
        assert card.find_all(testid) == [], testid
    assert card.get("data-verdict") in (None, "no_data")


def test_neighbour_nights_with_a_forecast_keep_their_verdict_cards(client):
    make_cover([THU, FRI], now=T1)
    cards = day_cards(fetch(client, PAGE, "en"))
    assert cards["2026-12-10"].get("data-verdict") == "go"
    assert cards["2026-12-11"].get("data-verdict") == "go"
    assert cards["2026-12-11"].find_all("verdict-badge") != []
    assert "forecast-day--no-data" not in classes(cards["2026-12-11"])


def test_unavailable_evening_card_is_the_only_phone_offer_in_the_days_section(client):
    make_cover([THU, FRI], now=T1)
    root = fetch(client, PAGE, "sr")
    (phone,) = phones_in_days(root)
    assert day_cards(root)["2026-12-12"] in ancestors(phone)
    assert len(root.find_all("phone-check")) == 1


def test_state_card_reason_does_not_depend_on_the_language(client):
    make_cover([THU, FRI], now=T1)
    reasons = {
        lang: day_cards(fetch(client, PAGE, lang))["2026-12-12"].get("data-reason")
        for lang in LANGS
    }
    assert reasons == dict.fromkeys(LANGS, "unavailable")


# --- AC-85: an ordinary night stays a grey line; the phone is offered once ------------------------


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Петак, 11. децембар 2026: прогноза тренутно није доступна."),
        ("en", "Friday, 11 December 2026: the forecast is not available right now."),
    ],
)
def test_unavailable_ordinary_night_stays_a_line_below_the_list(client, lang, text):
    only_saturdays()  # Friday 11 is an ordinary night
    make_cover([THU, SAT], now=T1)
    root = fetch(client, PAGE, lang)
    (line,) = root.find_all("forecast-no-data")
    assert (line.get("data-date"), line.get("data-reason"), line.text) == (
        "2026-12-11",
        "unavailable",
        text,
    )
    assert root.one("forecast-days") not in ancestors(line)
    assert "forecast-day" not in classes(line)
    assert "forecast-day--no-data" not in {c for n in root.descendants() for c in classes(n)}
    assert list(day_cards(root)) == ["2026-12-10", "2026-12-12"]  # the evening has its verdict
    order = [n.get("data-testid") for n in document_order(days_section(root))]
    assert order.index("forecast-days") < order.index("forecast-no-data")
    assert len(phones_in_days(root)) == 1
    assert order.index("forecast-no-data") < order.index("phone-check")


def test_ordinary_night_without_a_forecast_beside_a_session_card_has_one_phone_offer(client):
    """Saturday (evening) and Friday (ordinary) both lack data: one phone offer, in the card."""
    only_saturdays()
    make_cover([THU], now=T1)
    root = fetch(client, PAGE, "sr")
    cards = day_cards(root)
    assert list(cards) == ["2026-12-10", "2026-12-12"]
    assert cards["2026-12-12"].get("data-reason") == "unavailable"
    (line,) = [n for n in root.find_all("forecast-no-data") if n.get("data-date")]
    assert line.get("data-date") == "2026-12-11"
    assert root.one("forecast-days") not in ancestors(line)
    (phone,) = phones_in_days(root)
    assert cards["2026-12-12"] in ancestors(phone)


def test_ordinary_night_not_yet_stays_a_line_and_has_no_phone_offer(client):
    make_cover([FRI, SAT], now=T2)  # Sunday 13 December is an ordinary night, too early
    root = fetch(client, PAGE, "en", at=T2)
    (line,) = root.find_all("forecast-no-data")
    assert (line.get("data-date"), line.get("data-reason")) == ("2026-12-13", "not_yet")
    assert root.one("forecast-days") not in ancestors(line)
    assert "forecast-day--no-data" not in {c for n in root.descendants() for c in classes(n)}
    assert root.find_all("phone-check") == []


def test_two_unavailable_evenings_share_one_phone_check_in_the_first_card(client):
    """AC-84 x AC-85 (spec §11): one phone-check per days section, inside the first card."""
    make_cover([THU], now=T1)  # Friday 11 and Saturday 12 are both evenings without data
    root = fetch(client, PAGE, "sr")
    cards = day_cards(root)
    assert [cards[d].get("data-reason") for d in ("2026-12-11", "2026-12-12")] == [
        "unavailable",
        "unavailable",
    ]
    (phone,) = phones_in_days(root)
    assert cards["2026-12-11"] in ancestors(phone)
    assert cards["2026-12-12"].find_all("phone-check") == []


def test_two_unavailable_evenings_are_cards_and_the_section_has_a_phone_offer(client):
    make_cover([THU], now=T1)
    root = fetch(client, PAGE, "sr")
    cards = day_cards(root)
    assert list(cards) == ["2026-12-10", "2026-12-11", "2026-12-12"]
    assert [cards[d].get("data-reason") for d in ("2026-12-11", "2026-12-12")] == [
        "unavailable",
        "unavailable",
    ]
    assert cards["2026-12-10"].get("data-reason") is None
    assert phones_in_days(root) != []


# --- AC-85: every shown night is unavailable ---------------------------------------------------


def nothing_covered() -> None:
    """Snapshots exist (fetched on 6 December), their points end on 9 December."""
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))


def all_unavailable_block(root: Node) -> Node:
    """R-1: one dashed block `div.empty.forecast-all-unavailable` replaces three lines."""
    (block,) = root.find_all("forecast-no-data")
    assert block.tag == "div"
    assert {"empty", "forecast-all-unavailable"} <= set(classes(block))
    assert block.get("data-reason") == "unavailable"
    assert block.get("data-date") is None
    return block


@pytest.mark.parametrize("lang", LANGS)
def test_all_nights_unavailable_with_an_open_evening_is_one_block_naming_its_date(client, lang):
    nothing_covered()
    root = fetch(client, PAGE, lang, at=SATURDAY_AFTERNOON)  # nights 12 (evening), 13, 14
    block = all_unavailable_block(root)
    assert root.find_all("forecast-day") == []
    (session,) = by_class(block, "forecast-empty-session", "p")
    assert session.text == OPEN_BUT_NO_FORECAST[lang]
    assert [n for n in session.descendants() if n.tag == "svg"] != []  # the dome icon
    assert UNAVAILABLE[lang] not in [p.text for p in block.find_all(tag="p")]  # no second line
    (phone,) = block.find_all("phone-check")
    assert phone.text == PHONE_CHECK[lang]
    assert phones_in_days(root) == [phone]
    nodes = document_order(block)
    assert nodes.index(session) < nodes.index(phone)


@pytest.mark.parametrize("lang", LANGS)
def test_all_nights_unavailable_without_an_open_evening_is_one_block_with_the_plain_line(
    client, lang
):
    nothing_covered()
    root = fetch(client, PAGE, lang, at=SUNDAY_AFTERNOON)  # nights 13, 14, 15: no evening
    block = all_unavailable_block(root)
    assert by_class(block, "forecast-empty-session") == []
    assert next(p.text for p in block.find_all(tag="p")) == UNAVAILABLE[lang]
    assert "observatory is open" not in block.text
    (phone,) = block.find_all("phone-check")
    assert phone.text == PHONE_CHECK[lang]
    assert phones_in_days(root) == [phone]


# --- R-2: no stale note when no verdict is shown -----------------------------------------------


@pytest.mark.parametrize("page", ["/{lang}/prognoza/", "/{lang}/"], ids=["page", "home"])
def test_all_nights_unavailable_has_no_stale_note_although_the_snapshots_are_old(client, page):
    nothing_covered()  # snapshots are six days old: both sources are stale
    root = fetch(client, page, "en", at=SATURDAY_AFTERNOON)
    if page.endswith("/prognoza/"):
        assert root.find_all("forecast-day") == []
    else:
        # home shows two observatory evenings; one is not_yet, so not "all unavailable" (6.3)
        cards = root.find_all("forecast-day")
        assert [(c.get("data-date"), c.get("data-reason")) for c in cards] == [
            ("2026-12-12", "unavailable"),
            ("2026-12-18", "not_yet"),
        ]
        assert {c.get("data-verdict") for c in cards} == {"no_data"}
    assert root.find_all("forecast-stale") == []
    states = {n.get("data-source"): n.get("data-state") for n in root.find_all("source-updated")}
    if page.endswith("/prognoza/"):
        assert states == {"7timer": "stale", "open-meteo": "stale"}  # the word stays in the sources
    else:
        # owner's decision 2026-12-15 (F3, AC-6): no verdict on the home page -> one muted line
        assert states == {}
        assert root.one("forecast-updated").text.startswith("Data from ")


def test_ordinary_staleness_with_verdicts_still_has_the_stale_note(client):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    assert len(fetch(client, PAGE, "en").find_all("forecast-stale")) == 1


# --- AC-86: the order of the sections --------------------------------------------------------


def order_of(root: Node) -> dict[str, int]:
    nodes = document_order(root)
    found = {
        "days": days_section(root),
        "next-visit": root.one("next-visit"),
        "forecast-sources": root.one("forecast-sources"),
    }
    return {name: nodes.index(node) for name, node in found.items()}


@pytest.mark.parametrize("lang", LANGS)
def test_forecast_page_sections_go_days_then_next_visit_then_sources(client, lang):
    make_cover([THU, FRI, SAT], now=T1)
    root = fetch(client, PAGE, lang)
    position = order_of(root)
    assert position["days"] < position["next-visit"] < position["forecast-sources"]
    assert root.one("next-visit") not in ancestors(root.one("forecast-sources"))
    assert days_section(root) not in ancestors(root.one("next-visit"))


def test_forecast_page_lead_comes_before_the_days_and_the_stale_note_stays_inside_them(client):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    root = fetch(client, PAGE, "en")
    nodes = document_order(root)
    (lead,) = [n for n in nodes if "lead" in classes(n)]
    section = days_section(root)
    assert nodes.index(lead) < nodes.index(section)
    assert section.one("forecast-stale")
    assert nodes.index(section.one("forecast-stale")) < nodes.index(section.one("forecast-days"))


def test_forecast_page_phone_offer_stays_in_the_days_section_before_the_invitation(client):
    only_saturdays()
    make_cover([THU, SAT], now=T1)
    root = fetch(client, PAGE, "sr")
    nodes = document_order(root)
    assert nodes.index(root.one("phone-check")) < nodes.index(root.one("next-visit"))


def test_forecast_page_without_any_snapshot_keeps_the_same_order(client):
    root = fetch(client, PAGE, "sr")
    position = order_of(root)
    assert position["days"] < position["next-visit"] < position["forecast-sources"]


@pytest.mark.parametrize("lang", LANGS)
def test_forecast_page_next_visit_has_no_verdict_line(client, lang):
    make_cover([THU, FRI, SAT], now=T1)
    block = fetch(client, PAGE, lang).one("next-visit")
    assert block.find_all("next-visit-verdict") == []
    assert block.find_all("verdict-badge") == []
    assert block.one("next-visit-when").text  # the invitation itself stays
    assert block.find_all("next-visit-directions")


@pytest.mark.parametrize(
    "case", ["covered", "nothing-covered", "no-snapshots", "unavailable-evening", "stale"]
)
def test_forecast_page_next_visit_never_repeats_the_verdict_in_any_state(client, case):
    if case == "covered":
        make_cover([THU, FRI, SAT], now=T1)
    elif case == "nothing-covered":
        nothing_covered()
    elif case == "unavailable-evening":
        make_cover([THU, FRI], now=T1)
    elif case == "stale":
        make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    root = fetch(client, PAGE, "en")
    assert root.find_all("next-visit-verdict") == []


def test_forecast_page_has_no_second_line_about_the_saturday_forecast_beside_the_card(client):
    make_cover([THU, FRI], now=T1)
    root = fetch(client, PAGE, "en")
    sentence = "Saturday, 12 December 2026: the forecast is not available right now."
    assert sentence not in root.text
    assert "The forecast for Saturday" not in root.one("next-visit").text
    assert "forecast for Friday" not in root.one("next-visit").text


@pytest.mark.parametrize("name", ["nebo", "mars"])
def test_sky_and_mars_pages_keep_next_visit_last_with_the_verdict(client, name):
    make_cover([THU, FRI, SAT], now=T1)
    root = fetch(client, f"/{{lang}}/{name}/", "sr")
    sections = [n for n in find_by_id(root, "main").descendants() if n.tag == "section"]
    assert sections[-1] is root.one("next-visit")
    verdict = root.one("next-visit-verdict")
    assert verdict.text == "Посматрамо за петак"
    assert verdict.one("verdict-badge").text == "Посматрамо"
