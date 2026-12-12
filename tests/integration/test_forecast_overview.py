"""Nights without a forecast: `forecast_overview`, `night_forecast(day, now)` and the visit answer.

Critique fixes, stage E1 (spec 6.2.1, AC-4, AC-8 .. AC-10, AC-24). Conditions H (the observatory
on Fridays and Saturdays from 20:00) and the moments T1, T2, T3 are those of the specification;
"the data covers a night" is `tests.sky_factories.make_cover`. Texts are checked under
`translation.override`, the database is real, nothing touches the network.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
from django.utils import translation

from apps.core.visit import build_visit_answer
from apps.sky.services import forecast_overview, night_forecast
from tests.sky_factories import (
    T1,
    T2,
    T3,
    make_cover,
    make_observatory_hours,
    make_site_settings,
    utc,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

THU, FRI, SAT, SUN = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 13)

SR_UNAVAILABLE = {
    FRI: "Петак, 11. децембар 2026: прогноза тренутно није доступна.",
    SAT: "Субота, 12. децембар 2026: прогноза тренутно није доступна.",
}
EN_UNAVAILABLE = {
    FRI: "Friday, 11 December 2026: the forecast is not available right now.",
    SAT: "Saturday, 12 December 2026: the forecast is not available right now.",
}


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def plain(text: str) -> str:
    """The dates carry no-break spaces (site convention); the specification shows plain ones."""
    return text.replace("\xa0", " ")


def overview(now: datetime, lang: str = "en"):
    with translation.override(lang):
        return forecast_overview(now)


# --- AC-24: the overview


def test_overview_when_only_the_first_night_is_covered_marks_the_others_unavailable():
    make_cover([THU], now=T1)
    result = overview(T1)
    assert [d.date for d in result.days] == [THU, FRI, SAT]
    assert [d.pending for d in result.days] == ["", "unavailable", "unavailable"]
    assert [d.state == "no_data" for d in result.days] == [False, True, True]
    assert result.all_unavailable is False
    assert result.has_unavailable is True
    assert result.has_forecast is True


def test_overview_labels_of_unavailable_nights_are_the_sentences_of_the_page_in_english():
    make_cover([THU], now=T1)
    days = overview(T1, "en").days
    assert [plain(d.pending_label) for d in days] == ["", EN_UNAVAILABLE[FRI], EN_UNAVAILABLE[SAT]]


def test_overview_labels_of_unavailable_nights_are_the_sentences_of_the_page_in_serbian():
    make_cover([THU], now=T1)
    days = overview(T1, "sr").days
    assert [plain(d.pending_label) for d in days] == ["", SR_UNAVAILABLE[FRI], SR_UNAVAILABLE[SAT]]


def test_overview_when_no_night_is_covered_all_are_unavailable():
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))
    result = overview(T1)
    assert [d.pending for d in result.days] == ["unavailable"] * 3
    assert result.all_unavailable is True
    assert result.has_unavailable is True
    assert result.has_forecast is False
    assert result.is_empty is False


def test_overview_after_the_evening_has_ended_the_third_night_is_not_yet():
    """T2 (Thursday 23:30): nights 11, 12, 13 Dec; the data covers 11 and 12 only."""
    make_cover([FRI, SAT], now=T2)
    result = overview(T2, "en")
    assert [d.date for d in result.days] == [FRI, SAT, SUN]
    assert [d.pending for d in result.days] == ["", "", "not_yet"]
    assert plain(result.days[2].pending_label) == (
        "Sunday, 13 December 2026: the forecast arrives two days earlier (Friday, 11 December)."
    )
    assert result.all_unavailable is False
    assert result.has_unavailable is False  # "not yet" is no reason to phone


def test_overview_with_every_night_covered_has_no_pending_night():
    make_cover([THU, FRI, SAT], now=T1)
    result = overview(T1)
    assert [d.pending for d in result.days] == ["", "", ""]
    assert [d.pending_label for d in result.days] == ["", "", ""]
    assert result.all_unavailable is False
    assert result.has_unavailable is False


def test_overview_pending_label_keeps_dates_with_a_no_break_space():
    """The convention behind `plain()`: day and month of the first day are joined by U+00A0."""
    make_cover([FRI, SAT], now=T2)
    label = overview(T2, "en").days[2].pending_label
    assert "(Friday, 11\xa0December)." in label


def test_overview_without_any_snapshot_is_empty_and_has_no_nights():
    result = overview(T1)
    assert (result.is_empty, result.days, result.all_unavailable) == (True, (), False)


# --- night_forecast(day, now)


def test_night_forecast_without_any_snapshot_is_none():
    assert night_forecast(FRI, T1) is None


def test_night_forecast_of_a_covered_night_has_a_verdict_and_no_pending():
    make_cover([THU, FRI], now=T1)
    friday = night_forecast(FRI, T1)
    thursday = night_forecast(THU, T1)
    assert (friday.state, friday.is_session, friday.pending) == ("go", True, "")
    assert (thursday.state, thursday.is_session, thursday.pending) == ("go", False, "")


@pytest.mark.parametrize(
    ("day", "pending"),
    [(FRI, "unavailable"), (SAT, "unavailable"), (date(2026, 12, 14), "not_yet")],
    ids=["tomorrow", "in-2-days", "in-4-days"],
)
def test_night_forecast_of_an_uncovered_night_says_why_relative_to_now(day, pending):
    make_cover([THU], now=T1)  # nothing for the later nights
    forecast = night_forecast(day, T1)
    assert forecast.state == "no_data"
    assert forecast.pending == pending
    assert forecast.pending_label != ""


def test_night_forecast_pending_depends_on_now_not_on_the_sources():
    make_cover([THU], now=T1)
    monday = date(2026, 12, 14)
    assert night_forecast(monday, T1).pending == "not_yet"
    assert night_forecast(monday, utc(2026, 12, 12, 12)).pending == "unavailable"


# --- AC-8 .. AC-10: the answer on the home page


def answer(now: datetime, lang: str = "sr"):
    with translation.override(lang):
        return build_visit_answer(now)


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за петак тренутно није доступна."),
        ("en", "The forecast for Friday is not available right now."),
    ],
)
def test_visit_answer_without_any_snapshot_says_the_forecast_is_not_available(lang, note):
    result = answer(T1, lang)
    assert result.forecast is None
    assert result.forecast_pending == "unavailable"
    assert plain(result.forecast_note) == note


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за петак стиже два дана раније (среда, 9. децембар)."),
        ("en", "The forecast for Friday arrives two days earlier (Wednesday, 9 December)."),
    ],
)
def test_visit_answer_four_days_ahead_says_when_the_forecast_arrives(lang, note):
    make_cover([date(2026, 12, d) for d in (7, 8, 9)], now=T3)
    result = answer(T3, lang)
    assert result.forecast_pending == "not_yet"
    assert plain(result.forecast_note) == note


@pytest.mark.parametrize(
    ("lang", "note"),
    [
        ("sr", "Прогноза за вечерас тренутно није доступна."),
        ("en", "The forecast for tonight is not available right now."),
    ],
)
def test_visit_answer_on_the_evening_of_the_opening_says_tonight(lang, note):
    result = answer(datetime(2026, 12, 11, 15, 0, tzinfo=UTC), lang)  # Friday 16:00
    assert plain(result.forecast_note) == note


def test_visit_answer_with_a_verdict_has_no_note():
    make_cover([FRI], now=T1)
    result = answer(T1)
    assert result.forecast.state == "go"
    assert (result.forecast_note, result.forecast_pending) == ("", "")


# --- N10 (NIT-4): the fields that drive the state card and the phone offer ----------------------


def test_overview_unavailable_session_label_is_empty_without_any_snapshot():
    result = overview(T1, "en")
    assert result.is_empty
    assert result.unavailable_session_label == ""


def test_overview_unavailable_session_label_in_english_has_no_year():
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))
    result = overview(utc(2026, 12, 12, 15), "en")  # Saturday: nights 12 (evening), 13, 14
    assert plain(result.unavailable_session_label) == (
        "Saturday, 12 December: the observatory is open; the forecast is not available right now."
    )


def test_overview_unavailable_session_label_in_serbian_has_no_year():
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))
    result = overview(utc(2026, 12, 12, 15), "sr")
    assert plain(result.unavailable_session_label) == (
        "Субота, 12. децембар: опсерваторија је отворена; прогноза тренутно није доступна."
    )


def test_overview_unavailable_session_label_is_empty_without_an_open_evening():
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))
    result = overview(utc(2026, 12, 13, 15), "en")  # nights 13-15: no evening among them
    assert result.all_unavailable
    assert result.unavailable_session_label == ""


def test_overview_has_unavailable_regular_is_false_when_only_evenings_lack_data():
    make_cover([THU], now=T1)  # Fri and Sat are evenings without data
    result = overview(T1)
    assert result.has_unavailable
    assert not result.has_unavailable_regular


def test_overview_has_unavailable_regular_is_true_when_an_ordinary_night_lacks_data():
    make_cover([FRI, SAT], now=T1)  # Thursday 10 is an ordinary night without data
    result = overview(T1)
    assert result.has_unavailable_regular
    assert result.unavailable_session_label == ""


def test_overview_pending_short_of_an_unavailable_night_is_the_bare_sentence():
    make_cover([THU], now=T1)
    nights = {d.date: d for d in overview(T1, "en").days}
    assert nights[FRI].pending_short == "The forecast is not available right now."
    assert nights[THU].pending_short == ""
    sr = {d.date: d for d in overview(T1, "sr").days}
    assert sr[SAT].pending_short == "Прогноза тренутно није доступна."


def test_overview_pending_short_of_a_not_yet_night_has_no_date_in_front():
    make_cover([FRI, SAT], now=T2)
    sunday = {d.date: d for d in overview(T2, "en").days}[SUN]
    assert plain(sunday.pending_short) == (
        "The forecast arrives two days earlier (Friday, 11 December)."
    )
    sr = {d.date: d for d in overview(T2, "sr").days}[SUN]
    assert plain(sr.pending_short) == "Прогноза стиже два дана раније (петак, 11. децембар)."
