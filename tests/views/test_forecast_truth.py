"""The forecast tells the truth (critique fixes, stage E1: AC-1, 2, 5 .. 10, 14, 15, 19, 20, 25).

Conditions of the specification: H (the observatory on Fridays and Saturdays from 20:00, window
20:00-23:00 Belgrade), S (phone, e-mail), and the moments T1 (Thursday 2026-12-10 16:00), T2
(Thursday 23:30, the evening is over) and T3 (Monday 2026-12-07 10:00). "The data covers a night"
means both sources have every point of its window (`tests.sky_factories.make_cover`).
The Serbian strings are those of section 6.8 of the specification; `sr-latn` is a transliteration.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
import time_machine

from apps.sky.models import ForecastPoint
from apps.society.models import OpeningHours
from tests.html_helpers import (
    Node,
    classes,
    find_by_id,
    href_of,
    icon_refs,
    page_title,
    parse,
)
from tests.sky_factories import (
    T1,
    T2,
    T3,
    make_cover,
    make_observatory_hours,
    make_site_settings,
    utc,
)

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

PAGE = "/{lang}/prognoza/"
HOME = "/{lang}/"
LANGS = ["sr", "sr-latn", "en"]
THU, FRI, SAT, SUN = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 13)
NEXT_FRIDAY_NOON = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)  # Friday 16:00 Belgrade


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def fetch(client, template: str, lang: str, at: datetime = T1) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(template.format(lang=lang))
    assert response.status_code == 200
    return parse(response.content.decode())


def cards(root: Node) -> dict[str, Node]:
    return {d.get("data-date"): d for d in root.find_all("forecast-day")}


def rows(root: Node) -> list[Node]:
    return root.find_all("forecast-no-data")


def order(root: Node, *testids: str) -> list[str]:
    """The given testids in document order."""
    return [n.get("data-testid") for n in root.descendants() if n.get("data-testid") in testids]


def cover_three_nights() -> None:
    make_cover([THU, FRI, SAT], now=T1)


# --- AC-1: the heading ---------------------------------------------------------------------------

H2 = {"sr": "Наредне три ноћи", "sr-latn": "Naredne tri noći", "en": "The next three nights"}


@pytest.mark.parametrize("lang", LANGS)
def test_page_heading_of_the_nights_says_the_next_three_nights(client, lang):
    cover_three_nights()
    root = fetch(client, PAGE, lang)
    heading = find_by_id(root, "days-title")
    assert (heading.tag, heading.text) == ("h2", H2[lang])


def test_page_lead_does_not_change_with_the_new_heading(client):
    cover_three_nights()
    root = fetch(client, PAGE, "en")
    (lead,) = [n for n in root.descendants() if "lead" in classes(n)]
    assert lead.text == (
        "Will the sky be clear in the next three nights? Observing forecast for the public "
        "observatory in Belgrade: clouds, wind, seeing and transparency."
    )


def test_page_old_heading_is_gone(client):
    cover_three_nights()
    assert "Nearest observing evenings" not in fetch(client, PAGE, "en", at=T1).text
    assert "Најближа вечерња посматрања" not in fetch(client, PAGE, "sr", at=T1).text


# --- AC-2: the ordinary night is closed to the public

CLOSED = {
    "sr": "Опсерваторија је ове вечери затворена за јавност; процена важи само за небо.",
    "en": "The observatory is closed to the public this evening; the estimate is for the sky only.",
}


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_thursday_is_marked_closed_and_still_has_its_verdict(client, lang):
    cover_three_nights()
    thursday = cards(fetch(client, PAGE, lang))["2026-12-10"]
    assert thursday.get("data-session") == "false"
    closed = thursday.one("forecast-closed")
    assert (closed.tag, closed.text) == ("p", CLOSED[lang])
    assert thursday.find_all("forecast-session") == []
    assert thursday.one("verdict-badge") is not None
    assert thursday.get("data-verdict") == "go"


@pytest.mark.parametrize("night", ["2026-12-11", "2026-12-12"])
def test_page_observatory_evenings_are_marked_open_and_not_closed(client, night):
    cover_three_nights()
    card = cards(fetch(client, PAGE, "sr"))[night]
    assert card.get("data-session") == "true"
    assert card.find_all("forecast-closed") == []
    assert card.one("forecast-session").text == "Отворено ако је ведро"


def test_page_session_line_comes_right_after_the_day_head_and_the_closed_line_too(client):
    cover_three_nights()
    for card in cards(fetch(client, PAGE, "en")).values():
        line = card.find_all("forecast-session") or card.find_all("forecast-closed")
        content = [c for c in card.children if isinstance(c, Node)]
        assert classes(content[0]) == ["day-head"]
        assert content[1] is line[0]


def test_home_widget_has_no_closed_night_card_it_counts_the_night_in_one_line(client):
    """F1: the ordinary Thursday is not a card on the home any more; the page keeps it."""
    cover_three_nights()
    widget = fetch(client, HOME, "en").one("forecast-verdict")
    shown = {d.get("data-date"): d for d in widget.find_all("forecast-day")}
    assert list(shown) == ["2026-12-11", "2026-12-12"]
    assert widget.find_all("forecast-closed") == []
    assert widget.one("forecast-other-nights") is not None


# --- AC-5, AC-6, AC-7: a night without a forecast: "too early" or "not available"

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


SESSION_DATE = {
    "sr": "Петак, 11. децембар:",
    "sr-latn": "Petak, 11. decembar:",
    "en": "Friday, 11 December:",
}


def cover_nothing() -> None:
    """Snapshots exist (from 6 December) but their points end on 9 December."""
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))


@pytest.mark.parametrize("lang", LANGS)
def test_page_when_no_night_is_covered_says_not_available_once_and_offers_the_phone(client, lang):
    cover_nothing()
    root = fetch(client, PAGE, lang)
    assert cards(root) == {}
    (line,) = rows(root)
    assert line.get("data-reason") == "unavailable"
    assert line.tag == "div"  # R-1: one block; the phone offer is inside it
    # Friday 11 is an observatory evening among the nights: the block names it
    assert next(p.text for p in line.find_all(tag="p")).startswith(SESSION_DATE[lang])
    (phone,) = root.find_all("phone-check")
    assert phone in line.descendants()
    assert phone.text == PHONE_CHECK[lang]
    assert href_of(phone) == "tel:+381113032133"
    assert order(root, "forecast-no-data", "phone-check") == ["forecast-no-data", "phone-check"]


@pytest.mark.parametrize("fragment", ["три дана унапред", "three days ahead", "tri dana unapred"])
@pytest.mark.parametrize("lang", LANGS)
def test_page_no_longer_promises_a_forecast_three_days_ahead(client, lang, fragment):
    cover_nothing()
    with time_machine.travel(T1, tick=False):
        html = client.get(PAGE.format(lang=lang)).content.decode()
    assert fragment not in html


def test_page_after_the_evening_the_third_night_is_not_yet_and_there_is_no_phone_offer(client):
    make_cover([FRI, SAT], now=T2)
    root = fetch(client, PAGE, "sr", at=T2)
    assert list(cards(root)) == ["2026-12-11", "2026-12-12"]
    (line,) = rows(root)
    assert (line.get("data-date"), line.get("data-reason")) == ("2026-12-13", "not_yet")
    assert line.text == (
        "Недеља, 13. децембар 2026: прогноза стиже два дана раније (петак, 11. децембар)."
    )
    assert root.find_all("phone-check") == []


def test_page_not_yet_line_in_english(client):
    make_cover([FRI, SAT], now=T2)
    (line,) = rows(fetch(client, PAGE, "en", at=T2))
    assert line.text == (
        "Sunday, 13 December 2026: the forecast arrives two days earlier (Friday, 11 December)."
    )


@pytest.mark.parametrize(
    ("lang", "friday", "saturday"),
    [
        (
            "sr",
            "Петак, 11. децембар 2026: прогноза тренутно није доступна.",
            "Субота, 12. децембар 2026: прогноза тренутно није доступна.",
        ),
        (
            "en",
            "Friday, 11 December 2026: the forecast is not available right now.",
            "Saturday, 12 December 2026: the forecast is not available right now.",
        ),
    ],
)
def test_page_when_only_the_first_night_is_covered_each_missing_night_has_its_own_line(
    client, lang, friday, saturday
):
    """Ordinary nights only (N10: an observatory evening without data is a card, not a line)."""
    OpeningHours.objects.all().delete()
    make_observatory_hours(weekdays=(1,))  # Mondays: Fri 11 and Sat 12 are ordinary nights
    make_cover([THU], now=T1)
    root = fetch(client, PAGE, lang)
    assert list(cards(root)) == ["2026-12-10"]
    assert [(r.get("data-date"), r.get("data-reason"), r.text) for r in rows(root)] == [
        ("2026-12-11", "unavailable", friday),
        ("2026-12-12", "unavailable", saturday),
    ]
    assert len(root.find_all("phone-check")) == 1
    assert order(root, "forecast-day", "forecast-no-data", "phone-check") == [
        "forecast-day",
        "forecast-no-data",
        "forecast-no-data",
        "phone-check",
    ]


def test_home_widget_shows_the_same_state_cards_as_the_page(client):
    make_cover([THU], now=T1)
    widget = fetch(client, HOME, "en").one("forecast-verdict")
    # F1: the home shows the two evenings only (Thursday, the covered night, is not among them).
    # Both evenings lack a forecast within the sources' reach, so every shown day is
    # "unavailable": the same single block as the page gives when all its nights are (R-1),
    # with one phone offer (spec 6.3: the flags are computed over the shown days).
    assert widget.find_all("forecast-day") == []
    (block,) = widget.find_all("forecast-no-data")
    assert block.get("data-reason") == "unavailable"
    assert len(widget.find_all("phone-check")) == 1
    assert "Friday, 11 December" in block.text


def test_page_with_every_night_covered_has_no_line_and_no_phone_offer(client):
    cover_three_nights()
    root = fetch(client, PAGE, "sr")
    assert rows(root) == []
    assert root.find_all("phone-check") == []


# --- AC-25: the next observatory evening is beyond the nights shown

NEXT_SESSION = {
    "sr": "Следеће јавно посматрање на опсерваторији: субота, 12. децембар 2026. "
    "Прогноза за њега стиже два дана раније (четвртак, 10. децембар).",
    "en": "Next public observing at the observatory: Saturday, 12 December 2026. "
    "Its forecast arrives two days earlier (Thursday, 10 December).",
}


def only_saturdays() -> None:
    """The observatory opens on Saturdays only: on Monday 7 December the next evening is far."""
    OpeningHours.objects.all().delete()
    make_observatory_hours(weekdays=(6,))


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_next_session_beyond_the_nights_shown_says_when_its_forecast_arrives(client, lang):
    only_saturdays()
    make_cover([date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)], now=T3)
    root = fetch(client, PAGE, lang, at=T3)
    assert list(cards(root)) == ["2026-12-07", "2026-12-08", "2026-12-09"]
    assert root.one("forecast-next-session").text == NEXT_SESSION[lang]


def test_page_next_session_note_has_no_dash_inside_the_phrase(client):
    only_saturdays()
    make_cover([date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)], now=T3)
    assert " — " not in fetch(client, PAGE, "sr", at=T3).one("forecast-next-session").text


# --- AC-14: the two sources disagree

DISAGREE = {
    "sr": "Делимично облачно: 51% неба (7Timer), 5% (Open-Meteo). "
    "Извори се не слажу; рачуна се већа вредност.",
    "en": "Partly cloudy: 51% cloud cover (7Timer), 5% (Open-Meteo). "
    "The sources disagree; the higher value counts.",
}


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_disagreeing_sources_are_both_named_in_the_cloud_reason(client, lang):
    make_cover([THU, FRI, SAT], now=T1, clouds={FRI: (5, 51)})  # Open-Meteo 5 %, 7Timer 51 %
    friday = cards(fetch(client, PAGE, lang))["2026-12-11"]
    assert friday.get("data-verdict") == "maybe"
    (reason,) = [
        r for r in friday.find_all("verdict-reason") if r.get("data-reason") == "partly_cloudy"
    ]
    assert reason.tag == "li"
    assert reason.text == DISAGREE[lang]


def test_page_sources_in_the_same_band_keep_the_short_cloud_reason(client):
    make_cover([THU, FRI, SAT], now=T1, clouds={FRI: (40, 55)})
    friday = cards(fetch(client, PAGE, "en"))["2026-12-11"]
    (reason,) = [
        r for r in friday.find_all("verdict-reason") if r.get("data-reason") == "partly_cloudy"
    ]
    assert reason.text == "Partly cloudy: 55% cloud cover (7Timer)."


def test_home_widget_shows_the_disagreement_like_the_page(client):
    make_cover([THU, FRI, SAT], now=T1, clouds={FRI: (5, 51)})
    widget = fetch(client, HOME, "en").one("forecast-verdict")
    friday = {d.get("data-date"): d for d in widget.find_all("forecast-day")}["2026-12-11"]
    texts = [r.text for r in friday.find_all("verdict-reason")]
    assert DISAGREE["en"] in texts


# --- AC-15: a stale source is a plain line with a clock and a word

STALE = {  # F15: the notice names the source that is out of date (7Timer is 10 h old below)
    "sr": "Застарели подаци: 7Timer; приказани су последњи примљени подаци.",
    "en": "Out of date: 7Timer; the latest received data is shown.",
}
STATE_WORD = {"sr": "(застарело)", "en": "(out of date)"}


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_stale_source_shows_a_stale_note_with_the_clock_icon(client, lang):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    root = fetch(client, PAGE, lang)
    note = root.one("forecast-stale")
    assert (note.tag, "stale-note" in classes(note)) == ("p", True)
    assert icon_refs(note) == ["#i-clock"]
    assert note.text == STALE[lang]


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_stale_source_is_marked_in_words_and_the_fresh_one_is_not(client, lang):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    root = fetch(client, PAGE, lang)
    by_source = {n.get("data-source"): n for n in root.find_all("source-updated")}
    assert by_source["7timer"].get("data-state") == "stale"
    assert STATE_WORD[lang] in by_source["7timer"].text
    assert by_source["open-meteo"].get("data-state") == "fresh"
    assert STATE_WORD[lang] not in by_source["open-meteo"].text


def test_page_sources_block_does_not_use_the_verdict_icon_for_staleness(client):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    block = fetch(client, PAGE, "sr").one("forecast-sources")
    refs = icon_refs(block)
    assert "#i-maybe" not in refs
    assert "#i-clock" in refs


def test_page_state_icons_of_the_freshness_list_are_svg_and_not_read_aloud(client):
    make_cover([THU, FRI, SAT], now=T1, seventimer_age=timedelta(hours=10))
    root = fetch(client, PAGE, "en")
    for item in root.find_all("source-updated"):
        (svg,) = item.find_all(tag="svg")
        assert svg.get("aria-hidden") == "true"
    refs = {n.get("data-source"): icon_refs(n) for n in root.find_all("source-updated")}
    assert refs == {"7timer": ["#i-clock"], "open-meteo": ["#i-ok"]}


def test_page_without_a_stale_source_has_no_stale_note(client):
    cover_three_nights()
    assert fetch(client, PAGE, "sr").find_all("forecast-stale") == []


# --- AC-19: seeing, in words and with the code

SEEING_HEADER = {"sr": "Мирноћа ваздуха (seeing)", "en": "Seeing"}
SEEING_CAPTION = {
    "sr": "Мирноћа ваздуха (seeing) и прозрачност, на свака 3 сата (7Timer)",
    "en": "Seeing and transparency, every 3 hours (7Timer)",
}


def poor_seeing_friday() -> None:
    make_cover([THU, FRI, SAT], now=T1)
    ForecastPoint.objects.filter(
        snapshot__source="7timer", time__in=[utc(2026, 12, 11, 18), utc(2026, 12, 11, 21)]
    ).update(seeing=6, transparency=3)


def table_of(card: Node) -> Node:
    block = card.one("forecast-points-7timer")
    return block if block.tag == "table" else block.find_all(tag="table")[0]


@pytest.mark.parametrize(
    ("lang", "seeing", "transparency"),
    [("sr", "лоша (6)", "добра (3)"), ("en", "poor (6)", "good (3)")],
)
def test_page_7timer_table_shows_the_word_before_the_code(client, lang, seeing, transparency):
    poor_seeing_friday()
    table = table_of(cards(fetch(client, PAGE, lang))["2026-12-11"])
    body = [r for r in table.find_all("forecast-point")]
    assert len(body) == 2
    for row in body:
        cells = [c.text for c in row.descendants() if c.tag in {"td", "th"}]
        assert (cells[2], cells[3]) == (seeing, transparency)


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_7timer_table_header_and_caption_name_the_seeing(client, lang):
    poor_seeing_friday()
    table = table_of(cards(fetch(client, PAGE, lang))["2026-12-11"])
    headers = [th.text for th in table.find_all(tag="th") if th.get("scope") == "col"]
    assert headers[2] == SEEING_HEADER[lang]
    assert table.find_all(tag="caption")[0].text == SEEING_CAPTION[lang]


@pytest.mark.parametrize(
    ("code", "label"),
    [(1, "одлична"), (3, "добра"), (5, "просечна"), (7, "лоша")],
    ids=["excellent", "good", "average", "poor"],
)
def test_page_serbian_seeing_label_is_feminine_like_the_transparency_label(client, code, label):
    make_cover([THU, FRI, SAT], now=T1)
    ForecastPoint.objects.filter(
        snapshot__source="7timer", time__in=[utc(2026, 12, 11, 18), utc(2026, 12, 11, 21)]
    ).update(seeing=code, transparency=code)
    table = table_of(cards(fetch(client, PAGE, "sr"))["2026-12-11"])
    for row in table.find_all("forecast-point"):
        cells = [c.text for c in row.descendants() if c.tag in {"td", "th"}]
        assert cells[2] == f"{label} ({code})"
        assert cells[3] == f"{label} ({code})"


# --- AC-20: an empty cache has a next step

ASK_US = {"sr": "Питајте нас да ли посматрамо", "en": "Ask us whether we are observing"}


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_empty_cache_offers_the_phone(client, template, lang):
    root = fetch(client, template, lang)
    empty = root.one("forecast-empty")
    assert empty.one("phone-check").text == PHONE_CHECK[lang]
    assert href_of(empty.one("phone-check")) == "tel:+381113032133"


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_empty_cache_without_a_phone_offers_the_contact_page(client, template, lang):
    make_site_settings(phone="")
    link = fetch(client, template, lang).one("forecast-empty").one("phone-check")
    assert link.tag == "a"
    assert link.text == ASK_US[lang]
    assert href_of(link).removeprefix("http://testserver") == f"/{lang}/kontakt/"


def test_empty_cache_phone_link_does_not_leak_into_pages_with_a_forecast(client):
    cover_three_nights()
    assert fetch(client, PAGE, "sr").find_all("forecast-empty") == []


# --- AC-8, AC-9, AC-10: the answer card on the home page


def verdict_line(client, lang: str, at: datetime) -> Node:
    return fetch(client, HOME, lang, at=at).one("visit-verdict")


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Прогноза за петак тренутно није доступна."),
        ("en", "The forecast for Friday is not available right now."),
    ],
)
def test_home_answer_without_any_snapshot_says_the_forecast_is_not_available(client, lang, text):
    line = verdict_line(client, lang, T1)
    assert line.text == text
    assert line.find_all("verdict-badge") == []


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Прогноза за петак стиже два дана раније (среда, 9. децембар)."),
        ("en", "The forecast for Friday arrives two days earlier (Wednesday, 9 December)."),
    ],
)
def test_home_answer_four_days_before_the_opening_does_not_repeat_the_arrival_line(
    client, lang, text
):
    """Decision of the team lead 2026-12-15 (F3): the arrival is said once, in the forecast."""
    make_cover([date(2026, 12, d) for d in (7, 8, 9)], now=T3)
    root = fetch(client, HOME, lang, at=T3)
    assert root.find_all("visit-verdict") == []
    assert text not in root.one("visit-answer").text


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        ("sr", "Прогноза за вечерас тренутно није доступна."),
        ("en", "The forecast for tonight is not available right now."),
    ],
)
def test_home_answer_on_the_evening_of_the_opening_says_tonight(client, lang, text):
    assert verdict_line(client, lang, NEXT_FRIDAY_NOON).text == text


@pytest.mark.parametrize("fragment", ["три дана унапред", "још није стигла", "not arrived"])
def test_home_answer_no_longer_says_the_forecast_has_not_arrived(client, fragment):
    with time_machine.travel(T1, tick=False):
        html = client.get("/sr/").content.decode()
    assert fragment not in html


def test_home_answer_with_a_verdict_shows_the_badge_and_no_pending_note(client):
    make_cover([THU, FRI, SAT], now=T1)
    line = verdict_line(client, "en", T1)
    assert line.find_all("verdict-badge") != []
    assert "not available" not in line.text
    assert "arrives" not in line.text


def test_pages_title_is_unchanged_by_the_new_heading(client):
    cover_three_nights()
    with time_machine.travel(T1, tick=False):
        html = client.get("/en/prognoza/").content.decode()
    assert page_title(html).startswith("Observing forecast — ")
