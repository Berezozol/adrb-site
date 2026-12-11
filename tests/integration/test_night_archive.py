"""`apps.sky.archive.night_archive(day, now)`: the card of an observing night, read from the
database only (stage R4: AC-31, AC-32, AC-33 .. AC-39; tables 6.4)."""

import logging
from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import translation

from apps.sky import archive
from apps.sky.archive import night_archive
from apps.sky.formatting import moon_note_text
from apps.sky.sources import OPEN_METEO_LICENSE_URL, OPEN_METEO_SITE_URL, SEVENTIMER_SITE_URL
from tests.observation_factories import NIGHT, make_forecast_record
from tests.sky_factories import make_night

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

AFTER = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)  # a week after NIGHT
FRIDAY = date(2026, 11, 27)
THURSDAY = date(2026, 11, 26)
NB = " "  # format_long_date puts a no-break space after the day
SR_RANGE = f"Небо се рачуна за ноћи у периоду 1.{NB}јануар 2025 – 30.{NB}децембар 2050."
EN_RANGE = "The sky is calculated for nights from 1 January 2025 to 30 December 2050."


def run(day: date, now: datetime = AFTER, lang: str = "sr"):
    with translation.override(lang):
        return night_archive(day, now)


def sky_queries(context: CaptureQueriesContext) -> list[str]:
    return [q["sql"] for q in context.captured_queries if "sky_skytonight" in q["sql"]]


def test_state_constants_have_the_names_of_the_spec():
    assert (archive.SKY_AVAILABLE, archive.SKY_OUT_OF_RANGE, archive.SKY_MISSING) == (
        "available",
        "out_of_range",
        "missing",
    )
    assert (
        archive.FORECAST_AVAILABLE,
        archive.FORECAST_NOT_OBSERVING_DAY,
        archive.FORECAST_MISSING,
    ) == ("available", "not_observing_day", "missing")


# --- sky state ----------------------------------------------------------------------------------


def test_sky_in_range_with_a_row_is_available_with_the_night_view_and_the_link():
    make_night(NIGHT)
    result = run(NIGHT)
    assert result.sky_state == archive.SKY_AVAILABLE
    assert result.night is not None
    assert result.night.evening[0].kind == "sunset"
    assert result.sky_url == "/sr/nebo/?datum=2026-11-28"
    assert result.date == NIGHT
    assert result.date_label.replace(NB, " ").rstrip(".") == "28. новембар 2026"


def test_sky_in_range_without_a_row_is_missing_but_has_the_link():
    result = run(NIGHT)
    assert (result.sky_state, result.night) == (archive.SKY_MISSING, None)
    assert result.sky_url == "/sr/nebo/?datum=2026-11-28"
    assert result.sky_message == "Небо ове ноћи још није израчунато."


def test_sky_url_follows_the_language():
    assert run(NIGHT, lang="en").sky_url == "/en/nebo/?datum=2026-11-28"


@pytest.mark.parametrize(
    ("day", "state"),
    [
        (date(2024, 12, 31), archive.SKY_OUT_OF_RANGE),
        (date(2025, 1, 1), archive.SKY_MISSING),  # SKY_FIRST_NIGHT, inclusive
        (date(2050, 12, 30), archive.SKY_MISSING),  # SKY_LAST_NIGHT, inclusive
        (date(2050, 12, 31), archive.SKY_OUT_OF_RANGE),
    ],
    ids=["day-before-first", "first-night", "last-night", "day-after-last"],
)
def test_sky_range_bounds_are_inclusive(day, state):
    assert run(day, now=datetime(2051, 6, 1, tzinfo=UTC)).sky_state == state


@pytest.mark.parametrize("day", [date(2025, 1, 1), date(2050, 12, 30)], ids=["first", "last"])
def test_sky_row_on_a_range_bound_is_available(day):
    make_night(day)
    assert run(day, now=datetime(2051, 6, 1, tzinfo=UTC)).sky_state == archive.SKY_AVAILABLE


@pytest.mark.parametrize(
    ("lang", "message"), [("sr", SR_RANGE), ("en", EN_RANGE)], ids=["sr", "en"]
)
def test_sky_out_of_range_has_no_night_no_link_and_the_range_message(lang, message):
    result = run(date(2024, 12, 31), lang=lang)
    assert result.sky_state == archive.SKY_OUT_OF_RANGE
    assert result.night is None
    assert result.sky_url == ""
    assert result.sky_message.replace(NB, " ") == message.replace(NB, " ")


def test_sky_out_of_range_does_not_query_the_sky_table():
    make_night(NIGHT)
    with CaptureQueriesContext(connection) as context:
        run(date(2024, 12, 31))
    assert sky_queries(context) == []
    assert len(context) == 0  # AC-39: no database queries at all for an out-of-range night


def test_night_archive_reads_at_most_three_queries_with_a_night_and_a_record():
    make_night(NIGHT)
    make_forecast_record(NIGHT)
    with CaptureQueriesContext(connection) as context:
        run(NIGHT)
    assert len(context) <= 3


# --- forecast state -------------------------------------------------------------------------------


def test_forecast_with_a_record_is_available_and_its_badge_is_the_verdict():
    make_forecast_record(NIGHT, verdict="no_go")
    forecast = run(NIGHT).forecast
    assert forecast.state == archive.FORECAST_AVAILABLE
    assert (forecast.badge.state, forecast.badge.state_label) == ("no_go", "Не посматрамо")


@pytest.mark.parametrize(
    ("verdict", "label"),
    [("go", "Посматрамо"), ("maybe", "Под знаком питања"), ("no_go", "Не посматрамо")],
)
def test_forecast_badge_label_for_every_verdict_in_serbian(verdict, label):
    make_forecast_record(NIGHT, verdict=verdict)
    badge = run(NIGHT).forecast.badge
    assert (badge.state, badge.state_label) == (verdict, label)


def test_forecast_record_has_window_and_the_time_of_the_last_calculation():
    make_forecast_record(NIGHT)
    forecast = run(NIGHT).forecast
    assert forecast.window_label == "Прогноза за 18:00–21:00"
    assert (
        forecast.computed_label.replace(NB, " ")
        == "Последња прогноза пре посматрања: 28. новембар у 17:40"
    )


def test_forecast_computed_label_in_english_names_the_date_and_the_time():
    make_forecast_record(NIGHT)
    label = run(NIGHT, lang="en").forecast.computed_label
    assert label.startswith("Last forecast before the observing: ")
    assert "28" in label and "November" in label and label.endswith("17:40")


def test_forecast_is_final_once_the_window_has_started():
    make_forecast_record(NIGHT)
    start = datetime(2026, 11, 28, 17, 0, tzinfo=UTC)
    assert run(NIGHT, now=start).forecast.is_final is True
    assert run(NIGHT, now=start - timedelta(seconds=1)).forecast.is_final is False
    assert run(NIGHT, now=AFTER).forecast.is_final is True


def test_forecast_not_final_says_it_may_change_until_the_start_of_the_window():
    make_forecast_record(NIGHT)
    forecast = run(NIGHT, now=datetime(2026, 11, 28, 15, 0, tzinfo=UTC)).forecast
    assert forecast.is_final is False
    assert forecast.computed_label == "Прогноза се може променити до почетка посматрања у 18:00."


def test_forecast_not_final_in_english():
    make_forecast_record(NIGHT)
    forecast = run(NIGHT, now=datetime(2026, 11, 28, 15, 0, tzinfo=UTC), lang="en").forecast
    assert forecast.computed_label == (
        "The forecast may still change until the observing starts at 18:00."
    )


def test_forecast_without_a_record_on_a_thursday_is_not_an_observing_day():
    forecast = run(THURSDAY).forecast
    assert forecast.state == archive.FORECAST_NOT_OBSERVING_DAY
    assert (forecast.badge.state, forecast.badge.state_label) == (
        "no_session",
        "Нема јавног посматрања",
    )
    assert forecast.message == (
        "До 7. децембра 2026. прогноза се чувала само за петак и суботу, "
        "када је опсерваторија отворена."
    )
    assert forecast.sources == ()


@pytest.mark.parametrize("day", [FRIDAY, NIGHT], ids=["friday", "saturday"])
def test_forecast_without_a_record_on_friday_or_saturday_is_missing_without_a_badge(day):
    forecast = run(day).forecast
    assert forecast.state == archive.FORECAST_MISSING
    assert forecast.badge is None
    assert forecast.message == "Прогноза за ову ноћ није сачувана."
    assert forecast.sources == ()


@pytest.mark.parametrize(
    "day",
    [date(2026, 11, 22), date(2026, 11, 23), date(2026, 11, 24), date(2026, 11, 25), THURSDAY],
    ids=["sun", "mon", "tue", "wed", "thu"],
)
def test_forecast_without_a_record_on_other_weekdays_is_not_an_observing_day(day):
    assert run(day).forecast.state == archive.FORECAST_NOT_OBSERVING_DAY


@pytest.mark.parametrize(
    "day",
    [date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 10), date(2027, 1, 13)],
    ids=["first-night-mon", "tue", "thu", "later-wed"],
)
def test_forecast_without_a_record_from_7_december_2026_on_any_weekday_is_missing(day):
    """R3 (owner, 2026-12-07): from this night on, the forecast of every night is kept."""
    forecast = run(day).forecast
    assert forecast.state == archive.FORECAST_MISSING
    assert forecast.badge is None
    assert forecast.message == "Прогноза за ову ноћ није сачувана."


def test_forecast_the_night_before_7_december_2026_still_follows_the_weekday_rule():
    assert run(date(2026, 12, 6)).forecast.state == archive.FORECAST_NOT_OBSERVING_DAY  # Sunday


def test_forecast_record_wins_over_the_weekday_rule():
    make_forecast_record(THURSDAY)  # not a Friday or Saturday, but a record exists
    assert run(THURSDAY).forecast.state == archive.FORECAST_AVAILABLE


def test_forecast_state_does_not_depend_on_the_sky_state():
    make_forecast_record(NIGHT)
    result = run(NIGHT)
    assert (result.sky_state, result.forecast.state) == ("missing", "available")


def test_forecast_for_an_out_of_range_night_still_follows_the_weekday_rule():
    result = run(date(2024, 12, 31))  # a Tuesday
    assert result.forecast.state == archive.FORECAST_NOT_OBSERVING_DAY


# --- moon note --------------------------------------------------------------------------------


def test_forecast_moon_note_uses_the_illumination_of_the_night():
    make_night(NIGHT, moon_illumination=78)
    make_forecast_record(NIGHT, moon_note="moon_bright")
    note = run(NIGHT).forecast.moon_note
    assert note is not None
    with translation.override("sr"):
        assert (note.code, note.text) == ("moon_bright", moon_note_text("moon_bright", 78))


def test_forecast_moon_note_without_a_sky_row_is_none_and_does_not_fail():
    make_forecast_record(NIGHT, moon_note="moon_bright")
    assert run(NIGHT).forecast.moon_note is None


def test_forecast_without_a_moon_note_code_has_none():
    make_night(NIGHT)
    make_forecast_record(NIGHT, moon_note="")
    assert run(NIGHT).forecast.moon_note is None


# --- sources -----------------------------------------------------------------------------------


def test_forecast_sources_are_both_services_with_the_license_of_open_meteo():
    make_forecast_record(NIGHT)
    sources = run(NIGHT).forecast.sources
    assert [s.name for s in sources] == ["7Timer", "Open-Meteo"]
    assert [s.site_url for s in sources] == [SEVENTIMER_SITE_URL, OPEN_METEO_SITE_URL]
    assert sources[1].license_url == OPEN_METEO_LICENSE_URL


@pytest.mark.parametrize(
    ("overrides", "names"),
    [
        ({"seventimer_fetched_at": None}, ["Open-Meteo"]),
        ({"open_meteo_fetched_at": None}, ["7Timer"]),
        ({"seventimer_fetched_at": None, "open_meteo_fetched_at": None}, []),
    ],
    ids=["no-7timer", "no-open-meteo", "none"],
)
def test_forecast_sources_list_only_services_that_were_fetched(overrides, names):
    make_forecast_record(NIGHT, **overrides)
    assert [s.name for s in run(NIGHT).forecast.sources] == names


# --- AC-38: broken reasons --------------------------------------------------------------------


GOOD = {"code": "cloudy", "cloud": 85, "wind": None, "source": "Open-Meteo"}


def test_reasons_with_valid_items_are_kept_in_order():
    make_forecast_record(
        NIGHT,
        reasons=[
            GOOD,
            {"code": "wind", "cloud": None, "wind": 8, "source": None},
        ],
    )
    assert len(run(NIGHT).forecast.reasons) == 2


@pytest.mark.parametrize(
    "bad",
    [
        {"code": "no_such_code", "cloud": None, "wind": None, "source": None},
        "cloudy",
        42,
        None,
        ["cloudy"],
    ],
    ids=["unknown-code", "string", "number", "null", "list"],
)
def test_reasons_with_an_unknown_code_or_a_non_dict_item_are_skipped_with_a_warning(bad, caplog):
    make_forecast_record(NIGHT, reasons=[bad, GOOD])
    with caplog.at_level(logging.WARNING, logger="apps.sky.archive"):
        forecast = run(NIGHT).forecast
    assert forecast.state == archive.FORECAST_AVAILABLE
    assert len(forecast.reasons) == 1
    assert [r.name for r in caplog.records if r.levelno >= logging.WARNING] == ["apps.sky.archive"]


def test_reasons_all_broken_leave_an_empty_tuple_and_the_badge():
    make_forecast_record(NIGHT, reasons=[{"code": "nope"}, 7])
    forecast = run(NIGHT).forecast
    assert forecast.reasons == ()
    assert forecast.badge.state == "no_go"


# --- critique fix F3 (AC-13): a record that names the other source

DISAGREE = {
    "code": "partly_cloudy",
    "cloud": 51,
    "wind": None,
    "source": "7Timer",
    "other_cloud": 5,
    "other_source": "Open-Meteo",
}


@pytest.mark.parametrize(
    ("lang", "text"),
    [
        (
            "sr",
            "Делимично облачно: 51% неба (7Timer), 5% (Open-Meteo). "
            "Извори се не слажу; рачуна се већа вредност.",
        ),
        (
            "en",
            "Partly cloudy: 51% cloud cover (7Timer), 5% (Open-Meteo). "
            "The sources disagree; the higher value counts.",
        ),
    ],
)
def test_reason_with_the_other_source_shows_both_values(lang, text):
    make_forecast_record(NIGHT, verdict="maybe", reasons=[DISAGREE])
    (reason,) = run(NIGHT, lang=lang).forecast.reasons
    assert (reason.code, reason.text) == ("partly_cloudy", text)


@pytest.mark.parametrize(
    ("lang", "text"),
    [("sr", "Облачно: 85% неба (Open-Meteo)."), ("en", "Overcast: 85% cloud cover (Open-Meteo).")],
)
def test_reason_stored_before_the_change_has_no_other_source_and_shows_the_old_text(lang, text):
    """A record written without `other_cloud` / `other_source` still renders, unchanged."""
    make_forecast_record(NIGHT, reasons=[GOOD])
    assert "other_cloud" not in GOOD
    (reason,) = run(NIGHT, lang=lang).forecast.reasons
    assert reason.text == text


def test_reason_with_empty_other_source_keys_shows_the_plain_text():
    make_forecast_record(NIGHT, reasons=[{**GOOD, "other_cloud": None, "other_source": None}])
    (reason,) = run(NIGHT, lang="en").forecast.reasons
    assert reason.text == "Overcast: 85% cloud cover (Open-Meteo)."
