"""The home page after the second round of the critique of 2026-12-15 (F2, F3, F4, F7, F9, F10).

AC-2 .. AC-7, AC-10 .. AC-12 of docs/proposals/2026-12-15-home-critique-2.md and the section
"Второй круг по критике 2026-12-15 (F1-F14)" of design/README.md. The tests follow the documents,
not the code. Decisions of the team lead that refine the spec:

- in the state "no forecast yet" the answer card has no `visit-verdict` line ("arrives ...");
- `forecast-updated` is shown on the home page while `not forecast.has_forecast`;
- `forecast-pending` only when the first shown evening is still waiting for its forecast (not
  `unavailable`); otherwise the cards stay as before.

Time is frozen at Monday 2026-12-14 12:00 Belgrade; the observatory is open on Fridays and
Saturdays from 20:00 without a closing time (the evenings are Fri 18 and Sat 19 December; the
forecast of Friday arrives on Wednesday 16 December, two days earlier).
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
import time_machine

from apps.core.models import SiteSettings
from tests.html_helpers import CYRILLIC, Node, document_order, find_by_id, href_of, parse
from tests.mars_factories import make_m1
from tests.sky_factories import make_cover, make_night, make_observatory_hours
from tests.society_factories import make_hours, make_price, make_telescope

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
WED = datetime(2026, 12, 16, 11, 0, tzinfo=UTC)  # Wednesday 12:00: Friday's forecast is due
THU = datetime(2026, 12, 17, 11, 0, tzinfo=UTC)  # Thursday 12:00
LANGS = ["sr", "sr-latn", "en"]
D = {n: date(2026, 12, n) for n in range(14, 21)}
SCHEDULE = Path(__file__).resolve().parents[2] / "content" / "schedule.json"


def fetch(client, path: str, at: datetime = MON) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


def home(client, lang: str = "sr", at: datetime = MON) -> Node:
    return fetch(client, f"/{lang}/", at)


def main_of(root: Node) -> Node:
    return find_by_id(root, "main")


def cover(days, at: datetime = MON, **kwargs) -> None:
    make_cover([D[n] for n in days], now=at, **kwargs)


@pytest.fixture
def hours():
    return make_observatory_hours()


# --- AC-2 (F2): the page ends with the membership band, one "Address and contact" ----------------


@pytest.mark.parametrize("lang", LANGS)
def test_home_main_has_no_next_visit_and_ends_with_the_membership_band(client, hours, lang):
    make_price(category="membership", price_rsd=1400)
    make_night(D[14])
    main = main_of(home(client, lang))
    assert main.find_all("next-visit") == []
    sections = [n for n in main.descendants() if n.tag == "section"]
    assert sections[-1].get("data-testid") == "home-membership"


@pytest.mark.parametrize(
    ("lang", "label"),
    [("sr", "Адреса и контакт"), ("sr-latn", "Adresa i kontakt"), ("en", "Address and contact")],
)
def test_address_and_contact_button_appears_once_in_main(client, hours, lang, label):
    make_price(category="membership", price_rsd=1400)
    main = main_of(home(client, lang))
    buttons = [a for a in main.find_all(tag="a") if a.text == label]
    assert [a.get("data-testid") for a in buttons] == ["visit-directions"]


@pytest.mark.parametrize(
    ("lang", "address"),
    [("sr", "Калемегдан 16"), ("en", "Kalemegdan 16")],
)
def test_first_visit_step_two_names_the_place_and_not_the_time(client, hours, lang, address):
    row = SiteSettings.load()
    row.address_sr, row.address_en = "Калемегдан 16", "Kalemegdan 16"
    row.save()
    steps = home(client, lang).one("home-first-visit").find_all("first-visit-step")
    step = steps[1]
    assert address in step.text
    assert "20:00" not in step.text
    assert not re.search(r"Петак|Субота|Friday|Saturday|Petak|Subota", step.text)


# --- AC-3 (F3): no verdicts yet -> one pending line, no cards -----------------------------------

PENDING = {
    "sr": "Прогноза за петак стиже у среду, 16. децембра.",
    "sr-latn": "Prognoza za petak stiže u sredu, 16. decembra.",
    "en": "The forecast for Friday arrives on Wednesday, 16 December.",
}


@pytest.mark.parametrize("lang", LANGS)
def test_home_without_verdicts_shows_one_pending_line_and_no_cards(client, hours, lang):
    cover([14, 15, 16])
    widget = home(client, lang).one("forecast-verdict")
    line = widget.one("forecast-pending")
    assert line.tag == "p"
    assert line.text == PENDING[lang]
    assert len(widget.find_all("forecast-pending")) == 1
    assert widget.find_all("forecast-day") == []
    assert widget.find_all("forecast-days") == []
    if lang == "sr-latn":
        assert CYRILLIC.findall(line.text) == []


def test_home_pending_line_keeps_the_link_to_the_forecast_and_the_other_nights_line(client, hours):
    cover([14, 15, 16])
    widget = home(client).one("forecast-verdict")
    assert href_of(widget.one("forecast-link")).removeprefix("http://testserver") == "/sr/prognoza/"
    assert widget.one("forecast-other-nights")
    order = [n.get("data-testid") for n in document_order(widget)]
    assert order.index("forecast-pending") < order.index("forecast-other-nights")


def test_home_pending_line_is_not_an_orange_stale_note(client, hours):
    cover([14, 15, 16], seventimer_age=timedelta(hours=14))
    widget = home(client).one("forecast-verdict")
    assert widget.find_all("forecast-stale") == []
    assert widget.find_all("source-updated") == []


def test_home_when_the_first_evening_is_unavailable_the_cards_stay(client, hours):
    """Friday's forecast is due on Wednesday but the sources do not cover it: no pending line."""
    cover([14])
    widget = home(client, at=WED).one("forecast-verdict")
    assert widget.find_all("forecast-pending") == []
    shown = widget.find_all("forecast-day")
    assert [c.get("data-date") for c in shown] == ["2026-12-18", "2026-12-19"]
    assert [c.get("data-reason") for c in shown] == ["unavailable", "not_yet"]


def test_home_without_any_snapshot_keeps_the_empty_state_and_no_pending_line(client, hours):
    widget = home(client).one("forecast-verdict")
    assert widget.find_all("forecast-pending") == []
    assert widget.one("forecast-empty")


# the answer card does not repeat "arrives ..." while the forecast is pending


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_answer_card_has_no_next_line_while_the_forecast_is_pending(client, hours, lang):
    cover([14, 15, 16])
    root = home(client, lang)
    card = root.one("visit-answer")
    assert root.find_all("visit-verdict") == []
    assert "стиже" not in card.text
    assert "arrives" not in card.text
    # the sentence is said once on the page, in the forecast block
    assert main_of(root).text.count(PENDING[lang]) == 1


# --- AC-4 (F3): a verdict on at least one evening -> cards as before ----------------------------


def test_home_with_verdicts_keeps_the_cards_and_has_no_pending_line(client, hours):
    cover([17, 18, 19], THU)
    widget = home(client, at=THU).one("forecast-verdict")
    shown = widget.find_all("forecast-day")
    assert [c.get("data-date") for c in shown] == ["2026-12-18", "2026-12-19"]
    assert shown[0].get("data-verdict") == "go"
    assert widget.find_all("forecast-pending") == []
    assert widget.find_all("forecast-updated") == []


def test_home_with_a_verdict_on_one_evening_only_keeps_both_cards(client, hours):
    cover([17, 18], THU)  # Saturday is not covered
    widget = home(client, at=THU).one("forecast-verdict")
    shown = widget.find_all("forecast-day")
    assert [c.get("data-date") for c in shown] == ["2026-12-18", "2026-12-19"]
    assert shown[0].find_all("verdict-badge")
    assert shown[1].find_all("verdict-badge") == []
    assert widget.find_all("forecast-pending") == []


def test_forecast_page_never_shows_the_pending_line(client, hours):
    cover([14, 15, 16])
    root = fetch(client, "/sr/prognoza/")
    assert root.find_all("forecast-pending") == []
    assert len(root.find_all("forecast-day")) == 3


# --- AC-5 (F3): the caption of an evening card -------------------------------------------------

SESSION = {
    "sr": "Отворено ако је ведро",
    "sr-latn": "Otvoreno ako je vedro",
    "en": "Open if the sky is clear",
}


@pytest.mark.parametrize("lang", LANGS)
def test_evening_cards_say_open_if_the_sky_is_clear_on_the_home_page(client, hours, lang):
    cover([17, 18, 19], THU)
    shown = home(client, lang, THU).one("forecast-verdict").find_all("forecast-day")
    assert [c.one("forecast-session").text for c in shown] == [SESSION[lang]] * 2


@pytest.mark.parametrize("lang", LANGS)
def test_evening_cards_say_open_if_the_sky_is_clear_on_the_forecast_page(client, hours, lang):
    cover([17, 18, 19], THU)
    root = fetch(client, f"/{lang}/prognoza/", THU)
    sessions = [c for c in root.find_all("forecast-day") if c.get("data-session") == "true"]
    assert len(sessions) == 2
    assert [c.one("forecast-session").text for c in sessions] == [SESSION[lang]] * 2


def test_evening_card_caption_no_longer_promises_a_public_session(client, hours):
    cover([17, 18, 19], THU)
    text = home(client, "sr", THU).one("forecast-verdict").text
    assert "отворена за јавност" not in text


# --- AC-6 (F3): stale sources without a verdict -> one muted line --------------------------------

UPDATED_STALE = {
    "sr": "Подаци од 13. децембра, 22:00.",
    "sr-latn": "Podaci od 13. decembra, 22:00.",
    "en": "Data from 13 December, 22:00.",
}


@pytest.mark.parametrize("lang", LANGS)
def test_home_stale_sources_without_a_verdict_show_one_muted_updated_line(client, hours, lang):
    # 7Timer was fetched 14 h before Monday 12:00 Belgrade = Sunday 13 December, 22:00 Belgrade
    cover([14, 15, 16], seventimer_age=timedelta(hours=14))
    widget = home(client, lang).one("forecast-verdict")
    sources = widget.one("forecast-sources")
    line = sources.one("forecast-updated")
    assert line.text == UPDATED_STALE[lang]
    assert len(widget.find_all("forecast-updated")) == 1
    assert widget.find_all("source-updated") == []
    assert widget.find_all("forecast-stale") == []
    assert [n for n in widget.descendants() if "stale-note" in (n.get("class") or "")] == []
    assert "#i-clock" not in {
        use.get("href") for use in sources.find_all(tag="use")
    }  # no orange clock in the sources block
    order = [n.get("data-testid") for n in document_order(sources)]
    assert order.index("forecast-updated") < order.index("source-link-open-meteo")
    assert order.index("forecast-updated") < order.index("forecast-disclaimer")


def test_home_updated_line_takes_the_oldest_source_even_when_all_are_fresh(client, hours):
    cover([14, 15, 16])  # 7Timer 2 h and Open-Meteo 30 min before Monday 12:00 Belgrade
    line = home(client).one("forecast-verdict").one("forecast-updated")
    assert line.text == "Подаци од 14. децембра, 10:00."


@pytest.mark.parametrize("page", ["/{lang}/prognoza/"])
def test_forecast_page_keeps_the_freshness_rows_and_has_no_updated_line(client, hours, page):
    cover([14, 15, 16], seventimer_age=timedelta(hours=14))
    root = fetch(client, page.format(lang="sr"))
    assert root.find_all("forecast-updated") == []
    rows = root.find_all("source-updated")
    assert [r.get("data-source") for r in rows] == ["7timer", "open-meteo"]
    assert [r.get("data-state") for r in rows] == ["stale", "fresh"]


def test_home_with_a_verdict_keeps_the_freshness_rows(client, hours):
    cover([17, 18, 19], THU, seventimer_age=timedelta(hours=14))
    widget = home(client, at=THU).one("forecast-verdict")
    assert widget.find_all("forecast-updated") == []
    assert [r.get("data-state") for r in widget.find_all("source-updated")] == ["stale", "fresh"]
    assert widget.one("forecast-stale")


def test_forecast_disclaimer_no_longer_sends_the_visitor_to_the_phone(client, hours):
    cover([17, 18, 19], THU)
    sr = home(client, "sr", THU).one("forecast-disclaimer").text
    en = home(client, "en", THU).one("forecast-disclaimer").text
    assert sr == "Ово је процена на основу прогнозе; о посматрању се одлучује те исте вечери."
    assert en == (
        "This is an estimate based on the forecast; "
        "the decision to observe is made on the evening itself."
    )
    assert "телефон" not in sr


# --- AC-7 (F4): the membership button leads to the contact page ----------------------------------


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Питајте нас о чланарини"),
        ("sr-latn", "Pitajte nas o članarini"),
        ("en", "Ask us about membership"),
    ],
)
def test_membership_ask_goes_to_the_contact_page_in_every_language(client, hours, lang, text):
    make_price(category="membership", price_rsd=1400)
    ask = home(client, lang).one("membership-ask")
    assert (ask.tag, ask.get("href"), ask.text) == ("a", f"/{lang}/kontakt/", text)
    assert "btn" in (ask.get("class") or "").split()


def test_membership_ask_is_shown_without_a_phone_number_in_the_settings(client, hours):
    row = SiteSettings.load()
    row.phone = ""
    row.save()
    make_price(category="membership", price_rsd=1400)
    ask = home(client).one("membership-ask")
    assert ask.get("href") == "/sr/kontakt/"


def test_home_main_has_only_one_phone_link_and_the_number_once(client, hours):
    from tests.sky_factories import make_site_settings

    make_site_settings()
    make_price(category="membership", price_rsd=1400)
    cover([17, 18, 19], THU)
    main = main_of(home(client, at=THU))
    tel = [a for a in main.find_all(tag="a") if (a.get("href") or "").startswith("tel:")]
    assert [a.get("data-testid") for a in tel] == ["visit-call"]
    assert main.text.count("303-2133") == 1


# --- AC-10 (F7): the disclaimer of the opening hours ---------------------------------------------


def schedule_notes(venue: str = "observatory") -> list[dict[str, str]]:
    rows = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    return [
        r["fields"]
        for r in rows
        if r["model"] == "society.openinghours" and r["fields"]["venue"] == venue
    ]


def test_home_says_check_by_phone_once_in_the_answer_card(client):
    """Owner's decision of 2026-12-15 (F2, F7): one reservation, in the answer card only."""
    first = schedule_notes()[0]
    make_hours(
        weekdays=[5, 6],
        opens_at=datetime(2026, 1, 1, 20, 0).time(),
        closes_at=None,
        note_sr=first["note_sr"],
        note_en=first["note_en"],
    )
    make_price(category="membership", price_rsd=1400)
    cover([17, 18, 19], THU)
    root = home(client, at=THU)
    main = main_of(root)
    needle = re.compile(r"проверите телефоном", re.IGNORECASE)
    assert len(needle.findall(main.text)) == 1
    assert needle.search(root.one("visit-answer").text)


def test_home_in_english_says_check_by_phone_once(client):
    first = schedule_notes()[0]
    make_hours(
        weekdays=[5, 6],
        opens_at=datetime(2026, 1, 1, 20, 0).time(),
        closes_at=None,
        note_sr=first["note_sr"],
        note_en=first["note_en"],
    )
    cover([17, 18, 19], THU)
    root = home(client, "en", THU)
    main = main_of(root)
    assert len(re.findall(r"by phone", main.text, re.IGNORECASE)) == 1
    assert "by phone" in root.one("visit-answer").text


# --- AC-11 (F9): "click or tap", "the whole lunar cycle" -----------------------------------------

MOON_HINT = {
    "sr": "Кликните или додирните да видите цео месечев циклус",
    "sr-latn": "Kliknite ili dodirnite da vidite ceo mesečev ciklus",
    "en": "Click or tap to see the whole lunar cycle",
}


@pytest.mark.parametrize("lang", LANGS)
def test_moon_hint_says_click_or_tap_and_the_whole_lunar_cycle(client, hours, lang):
    make_night(D[14])
    hint = home(client, lang).one("moon-hint")
    (off,) = [n for n in hint.find_all(tag="span") if "label-off" in (n.get("class") or "")]
    assert off.text == MOON_HINT[lang]


@pytest.mark.parametrize(
    ("lang", "bad"),
    [
        ("sr", r"(?<!кликните или )додирните"),
        ("sr-latn", r"(?<!kliknite ili )dodirnite"),
        ("en", r"(?<!click or )\btap\b"),
    ],
)
def test_home_never_says_tap_without_click(client, hours, lang, bad):
    make_night(D[14])
    make_m1()
    make_telescope(is_public=True)
    root = home(client, lang)
    main = main_of(root).text
    assert re.findall(bad, main, re.IGNORECASE) == []


@pytest.mark.parametrize("lang", ["sr", "sr-latn"])
def test_moon_hint_has_no_lunar_month_in_the_serbian_texts(client, hours, lang):
    make_night(D[14])
    hint = home(client, lang).one("moon-hint")
    (off,) = [n for n in hint.find_all(tag="span") if "label-off" in (n.get("class") or "")]
    assert "лунарни" not in off.text.lower()
    assert "lunarni" not in off.text.lower()


# --- AC-12 (F10): the abbreviation of "Sol" ------------------------------------------------------

SOL_TITLE = {
    "sr": "Сол је марсовски дан, око 24 сата и 40 минута.",
    "sr-latn": "Sol je marsovski dan, oko 24 sata i 40 minuta.",
    "en": "A sol is a day on Mars, about 24 hours 40 minutes.",
}
SOL_WORD = {"sr": "Сол", "sr-latn": "Sol", "en": "Sol"}


@pytest.mark.parametrize("lang", LANGS)
def test_first_photo_caption_has_the_sol_abbreviation_with_an_explanation(client, hours, lang):
    make_m1()
    strip = home(client, lang).one("mars-strip")
    photos = strip.find_all("mars-photo")
    assert len(photos) >= 2
    sol = photos[0].one("mars-photo-sol")
    (abbr,) = sol.find_all(tag="abbr")
    assert abbr.get("title") == SOL_TITLE[lang]
    assert abbr.text == SOL_WORD[lang]
    assert re.fullmatch(rf"{SOL_WORD[lang]} \d+", sol.text), sol.text


def test_only_the_first_photo_caption_has_the_abbreviation(client, hours):
    make_m1()
    strip = home(client).one("mars-strip")
    photos = strip.find_all("mars-photo")
    assert [len(p.find_all(tag="abbr")) for p in photos] == [1] + [0] * (len(photos) - 1)
    assert len(strip.find_all(tag="abbr")) == 1


def test_the_visible_sol_note_stays_under_the_heading(client, hours):
    make_m1()
    note = home(client).one("mars-strip").one("mars-sol-note")
    assert note.text == "Сол је дан на Марсу; солови се броје од слетања ровера."
