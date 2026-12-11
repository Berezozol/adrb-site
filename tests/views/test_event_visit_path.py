"""The observing event tells the visitor what to do (critique fixes, stage E2: AC-28 .. AC-32).

An observing event ("observation") shows the admission from the price list when the event has no
price of its own, the phone, the way to the contact page, the forecast of its own night; a
cancelled event says so in a block. Conditions: H, S, the moment T1 (Thursday 2026-12-10 16:00),
the event on Friday 2026-12-11 20:00 Belgrade. Serbian strings are those of section 6.8.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

import pytest
import time_machine

from tests.events_factories import bg, make_event
from tests.html_helpers import Node, classes, href_of, icon_refs, jsonld_of_type, parse, raw_text
from tests.sky_factories import (
    PHONE_HREF,
    T1,
    make_cover,
    make_observatory_hours,
    make_site_settings,
)
from tests.society_factories import make_price

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

SLUG = "nocno-posmatranje"
PAGE = "/{lang}/dogadjaji/{slug}/"
THU, FRI, SAT = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)
CONFIRM_SR = "Цена није потврђена — проверите телефоном."
CONFIRM_EN = "Price not confirmed — check by phone."


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def observation(**kwargs):
    fields = {
        "title_sr": "Посматрање неба",
        "title_en": "Sky observing",
        "slug": SLUG,
        "kind": "observation",
        "starts_at": datetime(2026, 12, 11, 19, 0, tzinfo=UTC),
        "ends_at": datetime(2026, 12, 11, 22, 0, tzinfo=UTC),
        "price_rsd": None,
    }
    return make_event(**{**fields, **kwargs})


def price_list():
    """Free admission comes first in the list (it must be skipped), then 400 dinars."""
    make_price(category="observatory", price_rsd=0, order=0, name_sr="Деца", name_en="Children")
    make_price(
        category="observatory",
        price_rsd=400,
        order=1,
        unit_sr="по особи",
        unit_en="per person",
        note_sr=CONFIRM_SR,
        note_en=CONFIRM_EN,
    )


def fetch(client, lang: str = "sr", slug: str = SLUG, at: datetime = T1) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(PAGE.format(lang=lang, slug=slug))
    assert response.status_code == 200
    return parse(response.content.decode())


def get_markup(client, lang: str = "sr", slug: str = SLUG, at: datetime = T1) -> str:
    with time_machine.travel(at, tick=False):
        return client.get(PAGE.format(lang=lang, slug=slug)).content.decode()


def row_of(node: Node) -> tuple[str, Node]:
    """The `dt` label and the `dd` of the row that holds `node`."""
    dd = node
    while dd.tag != "dd":
        assert dd.parent is not None
        dd = dd.parent
    assert dd.parent is not None
    (dt,) = [c for c in dd.parent.children if isinstance(c, Node) and c.tag == "dt"]
    return dt.text, dd


def path_of(href: str) -> str:
    return href.removeprefix("http://testserver")


# --- AC-28: the admission comes from the price list --------------------------------------------


@pytest.mark.parametrize(
    ("lang", "label", "amount", "note"),
    [
        ("sr", "Улаз", "400 дин. по особи", CONFIRM_SR),
        ("sr-latn", "Ulaz", "400 din. po osobi", "Cena nije potvrđena — proverite telefonom."),
        ("en", "Admission", "400 RSD per person", CONFIRM_EN),
    ],
)
def test_observation_without_price_shows_admission_from_the_price_list(
    client, lang, label, amount, note
):
    price_list()
    observation()
    price = fetch(client, lang).one("event-price")
    assert price.tag == "dd"
    assert price.get("data-source") == "price-list"
    assert row_of(price)[0] == label
    assert price.text.removesuffix(note).strip() == amount
    (note_node,) = [n for n in price.descendants() if n.tag == "span" and "note" in classes(n)]
    assert note_node.text == note


def test_observation_with_free_price_of_its_own_keeps_the_price_row(client):
    price_list()
    observation(price_rsd=0)
    price = fetch(client).one("event-price")
    assert price.get("data-source") == "event"
    label, _dd = row_of(price)
    assert label == "Цена"
    assert "бесплатно" in price.text
    assert "400" not in price.text


def test_observation_with_a_price_of_its_own_ignores_the_price_list(client):
    price_list()
    observation(price_rsd=250)
    price = fetch(client, "en").one("event-price")
    assert price.get("data-source") == "event"
    assert row_of(price)[0] == "Price"
    assert price.text.startswith("250 RSD")


def test_event_of_another_kind_without_price_has_no_price_row_even_with_a_price_list(client):
    price_list()
    observation(kind="lecture")
    assert fetch(client).find_all("event-price") == []


def test_observation_without_price_and_without_observatory_prices_has_no_price_row(client):
    make_price(category="planetarium", price_rsd=300)
    make_price(category="observatory", price_rsd=0)
    observation()
    assert fetch(client).find_all("event-price") == []


def test_observation_price_is_the_first_active_price_by_order(client):
    make_price(
        category="observatory",
        price_rsd=900,
        order=0,
        name_sr="Истекла",
        valid_until=date(2026, 12, 10),
    )
    make_price(category="observatory", price_rsd=500, order=1, name_sr="Важећа")
    make_price(category="observatory", price_rsd=700, order=2, name_sr="Друга")
    observation()
    assert fetch(client).one("event-price").text.startswith("500 дин.")


def test_observation_price_valid_from_the_day_of_the_event_counts(client):
    make_price(category="observatory", price_rsd=300, valid_from=date(2026, 12, 11))
    observation()
    assert fetch(client).one("event-price").text.startswith("300 дин.")


def test_observation_price_valid_only_after_the_event_is_not_shown(client):
    make_price(category="observatory", price_rsd=300, valid_from=date(2026, 12, 12))
    observation()
    assert fetch(client).find_all("event-price") == []


def test_observation_jsonld_offers_do_not_take_the_price_list(client):
    price_list()
    observation()
    (data,) = jsonld_of_type(fetch(client), "Event")
    assert "offers" not in data
    assert "isAccessibleForFree" not in data


# --- AC-29: the phone and the way to the contact page -------------------------------------------


@pytest.mark.parametrize(
    ("lang", "label"), [("sr", "Телефон"), ("sr-latn", "Telefon"), ("en", "Phone")]
)
def test_observation_shows_the_phone_as_a_tel_link(client, lang, label):
    observation()
    link = fetch(client, lang).one("event-phone")
    assert link.tag == "a"
    assert href_of(link) == PHONE_HREF
    assert link.text == "011 303-2133"
    assert row_of(link)[0] == label


@pytest.mark.parametrize(
    ("lang", "text"), [("sr", "Адреса и контакт"), ("en", "Address and contact")]
)
def test_observation_directions_link_goes_to_the_contact_page(client, lang, text):
    observation()
    link = fetch(client, lang).one("event-directions")
    assert link.tag == "a"
    assert link.text == text
    assert path_of(href_of(link)) == f"/{lang}/kontakt/#directions"


def test_observation_directions_link_with_directions_text_leads_to_the_anchor(client):
    make_site_settings(directions_sr="Аутобус 31 до Калемегдана.")
    observation()
    link = fetch(client).one("event-directions")
    assert link.text == "Како доћи"
    assert path_of(href_of(link)) == "/sr/kontakt/#directions"


def test_observation_without_a_society_phone_has_no_phone_row(client):
    make_site_settings(phone="")
    observation()
    root = fetch(client)
    assert root.find_all("event-phone") == []
    assert root.find_all("event-directions") != []


def test_other_kinds_of_event_have_no_phone_and_no_directions(client):
    observation(kind="lecture")
    root = fetch(client)
    assert root.find_all("event-phone") == []
    assert root.find_all("event-directions") == []


@pytest.mark.parametrize(
    "fields",
    [
        {"status": "cancelled"},
        {
            "starts_at": datetime(2026, 12, 3, 19, 0, tzinfo=UTC),
            "ends_at": datetime(2026, 12, 3, 22, 0, tzinfo=UTC),
        },
    ],
    ids=["cancelled", "past"],
)
def test_cancelled_and_past_observation_have_neither_phone_nor_directions(client, fields):
    observation(**fields)
    root = fetch(client)
    assert root.find_all("event-phone") == []
    assert root.find_all("event-directions") == []


# --- AC-30, AC-31: the forecast of the night of the event ---------------------------------------


def test_observation_shows_the_forecast_of_its_night_like_the_forecast_page(client):
    make_cover([THU, FRI, SAT], now=T1, clouds={FRI: (5, 51)})  # the sources disagree on Friday
    observation()
    root = fetch(client)
    (section,) = root.find_all("event-forecast")
    assert section.tag == "section"
    (heading,) = [n for n in section.descendants() if n.tag == "h2"]
    assert heading.text == "Прогноза за ово вече"

    with time_machine.travel(T1, tick=False):
        page = parse(client.get("/sr/prognoza/").content.decode())
    card = {d.get("data-date"): d for d in page.find_all("forecast-day")}["2026-12-11"]
    assert card.get("data-verdict") == "maybe"

    badge = section.one("verdict-badge")
    assert badge.text == card.one("verdict-badge").text == "Под знаком питања"
    assert icon_refs(badge) == icon_refs(card.one("verdict-badge")) == ["#i-maybe"]
    assert section.one("forecast-window").text == card.one("forecast-window").text
    reasons = [r.text for r in section.find_all("verdict-reason")]
    assert reasons == [r.text for r in card.find_all("verdict-reason")]
    assert reasons and reasons[0].startswith("Делимично облачно: 51% неба (7Timer), 5%")


def test_observation_forecast_links_to_the_detailed_forecast(client):
    make_cover([THU, FRI, SAT], now=T1)
    observation()
    link = fetch(client).one("event-forecast-link")
    assert link.tag == "a"
    assert link.text == "Детаљна прогноза"
    assert path_of(href_of(link)) == "/sr/prognoza/"


def test_observation_forecast_in_english(client):
    make_cover([THU, FRI, SAT], now=T1)
    observation()
    root = fetch(client, "en")
    (heading,) = [n for n in root.one("event-forecast").descendants() if n.tag == "h2"]
    assert heading.text == "Forecast for this evening"
    assert root.one("event-forecast-link").text == "Detailed forecast"


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Прогноза за суботу стиже два дана раније (четвртак, 17. децембар)."),
        ("en", "The forecast for Saturday arrives two days earlier (Thursday, 17 December)."),
    ],
)
def test_observation_beyond_the_forecast_says_when_it_arrives(client, lang, text):
    make_cover([THU, FRI, SAT], now=T1)
    observation(
        slug="subota-19",
        starts_at=datetime(2026, 12, 19, 19, 0, tzinfo=UTC),
        ends_at=datetime(2026, 12, 19, 22, 0, tzinfo=UTC),
    )
    root = fetch(client, lang, "subota-19")
    section = root.one("event-forecast")
    assert section.find_all("verdict-badge") == []
    assert section.one("event-forecast-note").text == text


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Прогноза за петак тренутно није доступна."),
        ("en", "The forecast for Friday is not available right now."),
    ],
)
def test_observation_without_data_says_the_forecast_is_not_available(client, lang, text):
    observation()
    section = fetch(client, lang).one("event-forecast")
    assert section.find_all("verdict-badge") == []
    assert section.one("event-forecast-note").text == text


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "lecture"},
        {"status": "cancelled"},
        {
            "starts_at": datetime(2026, 12, 3, 19, 0, tzinfo=UTC),
            "ends_at": datetime(2026, 12, 3, 22, 0, tzinfo=UTC),
        },
    ],
    ids=["other-kind", "cancelled", "past"],
)
def test_event_other_than_an_upcoming_observation_has_no_forecast(client, fields):
    make_cover([THU, FRI, SAT], now=T1)
    observation(**fields)
    root = fetch(client)
    assert root.find_all("event-forecast") == []
    assert root.find_all("event-forecast-note") == []
    assert root.find_all("event-forecast-link") == []


# --- AC-32: a cancelled event says so in a block ------------------------------------------------

CANCELLED = {
    "sr": "Отказано. Овај догађај је отказан. Погледајте предстојеће догађаје.",
    "en": "Cancelled. This event has been cancelled. See the upcoming events.",
}
PAST = {
    "starts_at": datetime(2026, 12, 3, 19, 0, tzinfo=UTC),
    "ends_at": datetime(2026, 12, 3, 22, 0, tzinfo=UTC),
}


@pytest.mark.parametrize("fields", [{}, PAST], ids=["future", "past"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_cancelled_event_shows_the_cancelled_state_block(client, lang, fields):
    observation(status="cancelled", registration_url="https://example.org/prijava", **fields)
    root = fetch(client, lang)
    state = root.one("event-cancelled-state")
    assert (state.tag, "state" in classes(state)) == ("div", True)
    assert icon_refs(state) == ["#i-no"]
    assert re.sub(r"\s+", " ", raw_text(state)).strip() == CANCELLED[lang]
    assert path_of(href_of(state)) == f"/{lang}/dogadjaji/"
    assert root.find_all("event-held") == []


@pytest.mark.parametrize("fields", [{}, PAST], ids=["future", "past"])
def test_cancelled_event_has_no_calendar_buttons_and_no_registration(client, fields):
    observation(status="cancelled", registration_url="https://example.org/prijava", **fields)
    root = fetch(client)
    for testid in ("event-google-link", "event-ics-link", "event-registration"):
        assert root.find_all(testid) == []


def test_held_event_keeps_its_held_state_and_has_no_cancelled_block(client):
    observation(**PAST)
    root = fetch(client)
    assert root.find_all("event-held") != []
    assert root.find_all("event-cancelled-state") == []


def test_upcoming_event_has_no_state_block(client):
    observation()
    root = fetch(client)
    assert root.find_all("event-held") == []
    assert root.find_all("event-cancelled-state") == []


def test_observation_after_midnight_belgrade_takes_the_forecast_of_the_belgrade_date(client):
    """00:30 Belgrade on Saturday is 23:30 UTC on Friday: the night is the Belgrade date."""
    make_cover([THU, FRI, SAT], now=T1, clouds={SAT: (85, 88)})
    observation(starts_at=bg(2026, 12, 12, 0, 30), ends_at=bg(2026, 12, 12, 2, 0))
    badge = fetch(client).one("event-forecast").one("verdict-badge")
    assert badge.text == "Не посматрамо"


@pytest.mark.parametrize(
    "fields",
    [{"status": "cancelled"}, PAST],
    ids=["cancelled", "past"],
)
def test_cancelled_and_past_observation_without_price_have_no_admission_row(client, fields):
    price_list()
    observation(**fields)
    assert fetch(client).find_all("event-price") == []


def test_phone_without_digits_gives_no_phone_row_and_no_empty_href(client):
    make_site_settings(phone="по договору")
    observation()
    markup = get_markup(client)
    root = parse(markup)
    assert root.find_all("event-phone") == []
    assert 'href=""' not in markup
