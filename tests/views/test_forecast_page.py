"""The forecast page and the home widget (spec stage-4, AC-22 .. AC-31).

Time is frozen at FORECAST_NOW (Thursday 2026-11-26 12:00 Belgrade). The data is the set S1 of
spec 6.3.7 built by `tests.sky_factories.make_s1`: Friday 27 -> "go", Saturday 28 -> "no_go".
R3 (owner, 2026-12-07): the page shows the next three nights, so Thursday 26 comes first ("maybe"
on S1, judged in the observatory's evening hours); Friday and Saturday are the observatory's
evenings and carry the session marker.
The Serbian strings come from the table of 6.3.5 (the translation is `content-editor`'s job).
"""

from __future__ import annotations

import re
from datetime import date as _date
from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core.models import SourceStatus
from apps.sky.models import ForecastPoint, ForecastSnapshot
from apps.sky.sources import OPEN_METEO_LICENSE_URL, OPEN_METEO_SITE_URL, SEVENTIMER_SITE_URL
from tests.admin_helpers import visible_strings
from tests.html_helpers import CYRILLIC, Node, href_of, link_tags, page_title, parse
from tests.nav_helpers import NAV_HREF, NAV_IDS
from tests.sky_factories import make_s1, make_site_settings, om_point, st_point, utc

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_forecast_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
PAGE = "/{lang}/prognoza/"
HOME = "/{lang}/"

DAY_NAMES = {
    "sr": ["Петак, 27. новембар 2026", "Субота, 28. новембар 2026"],
    "sr-latn": ["Petak, 27. novembar 2026", "Subota, 28. novembar 2026"],
    "en": ["Friday, 27 November 2026", "Saturday, 28 November 2026"],
}
WINDOW = {
    "sr": "Прогноза за 20:00–23:00",
    "sr-latn": "Prognoza za 20:00–23:00",
    "en": "Forecast for 20:00–23:00",
}
BADGES = {
    "go": {"sr": "Посматрамо", "sr-latn": "Posmatramo", "en": "Observing"},
    "no_go": {"sr": "Не посматрамо", "sr-latn": "Ne posmatramo", "en": "Not observing"},
    "maybe": {"sr": "Под знаком питања", "sr-latn": "Pod znakom pitanja", "en": "Uncertain"},
    "no_data": {"sr": "Још нема прогнозе", "sr-latn": "Još nema prognoze", "en": "No forecast yet"},
    "no_session": {
        "sr": "Нема јавног посматрања",
        "sr-latn": "Nema javnog posmatranja",
        "en": "No public observing",
    },
}
REASONS = {
    "clear": {
        "sr": "Ведро: облачност 15%, без падавина, слаб ветар.",
        "sr-latn": "Vedro: oblačnost 15%, bez padavina, slab vetar.",
        "en": "Clear sky: 15% cloud cover, no precipitation, little wind.",
    },
    "cloudy": {
        "sr": "Облачно: 85% неба (Open-Meteo).",
        "sr-latn": "Oblačno: 85% neba (Open-Meteo).",
        "en": "Overcast: 85% cloud cover (Open-Meteo).",
    },
    "no_session": {
        "sr": "Опсерваторија тог дана нема јавно посматрање.",
        "sr-latn": "Opservatorija tog dana nema javno posmatranje.",
        "en": "The observatory has no public observing on this day.",
    },
    "not_yet": {
        "sr": "За ово вече још нема прогнозе.",
        "sr-latn": "Za ovo veče još nema prognoze.",
        "en": "There is no forecast for this evening yet.",
    },
}
UPDATED = {
    "sr": ("7Timer: ажурирано пре 2 сата", "Open-Meteo: ажурирано пре 30 минута"),
    "sr-latn": ("7Timer: ažurirano pre 2 sata", "Open-Meteo: ažurirano pre 30 minuta"),
    "en": ("7Timer: updated 2 hours ago", "Open-Meteo: updated 30 minutes ago"),
}
NO_DATA_YET = {
    "sr": "још нема података",
    "sr-latn": "još nema podataka",
    "en": "no data yet",
}
EMPTY = {
    "sr": "Прогноза тренутно није доступна.",
    "sr-latn": "Prognoza trenutno nije dostupna.",
    "en": "The forecast is not available right now.",
}
DISCLAIMER_EN = (
    "This is an estimate based on the forecast; the decision to observe is made on the "
    "evening itself."
)  # owner's decision 2026-12-15 (F2): the phone request left the disclaimer
STALE_EN = "Out of date: 7Timer; the latest received data is shown."
META_DESCRIPTION_EN = (
    "Will the sky be clear in the next three nights? Observing forecast for the public "
    "observatory in Belgrade: clouds, wind, seeing and transparency."
)


# --- helpers -----------------------------------------------------------------------------------


def fetch(client, template: str, lang: str) -> Node:
    response = client.get(template.format(lang=lang))
    assert response.status_code == 200
    return parse(response.content.decode())


def days(root: Node) -> dict[str, Node]:
    return {d.get("data-date"): d for d in root.find_all("forecast-day")}


def badge_text(day: Node) -> str:
    """Text of the verdict badge without the leading icon symbol (check mark, question mark)."""
    return re.sub(r"^[^\w]+", "", day.one("verdict-badge").text)


def reasons(day: Node) -> list[tuple[str | None, str]]:
    return [(r.get("data-reason"), r.text) for r in day.find_all("verdict-reason")]


def row_cells(row: Node) -> list[str]:
    return [c.text.replace(" ", "") for c in row.descendants() if c.tag in {"td", "th"}]


def sources(root: Node) -> dict[str | None, Node]:
    return {n.get("data-source"): n for n in root.find_all("source-updated")}


@pytest.fixture
def s1():
    return make_s1()


# --- AC-22: the page on S1 ---------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_returns_200_with_root_testid_and_one_h1(client, s1, lang):
    root = fetch(client, PAGE, lang)
    assert len(root.find_all("page-forecast")) == 1
    h1 = root.find_all(tag="h1")
    assert len(h1) == 1
    assert (
        h1[0].text
        == {
            "sr": "Прогноза за посматрање",
            "sr-latn": "Prognoza za posmatranje",
            "en": "Observing forecast",
        }[lang]
    )


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_shows_the_next_three_nights_with_verdicts(client, s1, lang):
    shown = days(fetch(client, PAGE, lang))
    assert list(shown) == ["2026-11-26", "2026-11-27", "2026-11-28"]
    assert [d.get("data-verdict") for d in shown.values()] == ["maybe", "go", "no_go"]
    assert [d.get("data-session") for d in shown.values()] == ["false", "true", "true"]


SESSION = {
    "sr": "Отворено ако је ведро",
    "sr-latn": "Otvoreno ako je vedro",
    "en": "Open if the sky is clear",
}


CLOSED = {
    "sr": "Опсерваторија је ове вечери затворена за јавност; процена важи само за небо.",
    "sr-latn": "Opservatorija je ove večeri zatvorena za javnost; procena važi samo za nebo.",
    "en": "The observatory is closed to the public this evening; the estimate is for the sky only.",
}


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_marks_only_the_observatory_evenings(client, s1, lang):
    thursday, friday, saturday = days(fetch(client, PAGE, lang)).values()
    assert thursday.find_all("forecast-session") == []
    assert friday.one("forecast-session").text == SESSION[lang]
    assert saturday.one("forecast-session").text == SESSION[lang]


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_ordinary_night_says_the_observatory_is_closed_and_keeps_its_verdict(
    client, s1, lang
):
    """Critique fix F1: the ordinary night is judged, but the card says it is not an evening."""
    thursday, friday, saturday = days(fetch(client, PAGE, lang)).values()
    assert thursday.one("forecast-closed").text == CLOSED[lang]
    assert thursday.find_all("verdict-badge") != []
    assert badge_text(thursday) == BADGES["maybe"][lang]
    assert friday.find_all("forecast-closed") == []
    assert saturday.find_all("forecast-closed") == []


def test_page_s1_ordinary_night_uses_the_observatory_evening_window(client, s1):
    thursday = days(fetch(client, PAGE, "en"))["2026-11-26"]
    assert thursday.one("forecast-window").text == WINDOW["en"]
    assert thursday.find_all("forecast-hours-open-meteo") != []


def test_page_s1_has_no_next_session_note_while_friday_is_shown(client, s1):
    assert fetch(client, PAGE, "en").find_all("forecast-next-session") == []


NEXT_SESSION = {
    "sr": "Следеће јавно посматрање на опсерваторији: петак, 4. децембар 2026. "
    "Прогноза за њега стиже два дана раније (среда, 2. децембар).",
    "sr-latn": "Sledeće javno posmatranje na opservatoriji: petak, 4. decembar 2026. "
    "Prognoza za njega stiže dva dana ranije (sreda, 2. decembar).",
    "en": "Next public observing at the observatory: Friday, 4 December 2026. "
    "Its forecast arrives two days earlier (Wednesday, 2 December).",
}


@pytest.mark.parametrize("lang", LANGS)
def test_page_after_the_weekend_names_the_next_observatory_evening(client, s1, lang):
    """Sunday 29 November: the nights shown are Sun-Tue, the next session is Friday 4 December."""
    import time_machine

    from tests.sky_factories import bg

    with time_machine.travel(bg(2026, 11, 29, 12), tick=False):
        root = fetch(client, PAGE, lang)
    assert list(days(root)) == []  # S1 has no data past Saturday
    # all three nights are within the sources' reach (29-30 Nov, 1 Dec) yet have no data
    (line,) = root.find_all("forecast-no-data")
    assert line.get("data-reason") == "unavailable"
    assert line.tag == "div"  # R-1: one block with the phone offer inside
    assert next(p.text for p in line.find_all(tag="p")) == EMPTY[lang]
    assert root.one("forecast-next-session").text == NEXT_SESSION[lang]


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_day_names_window_and_badges_are_in_the_page_language(client, s1, lang):
    _thursday, friday, saturday = days(fetch(client, PAGE, lang)).values()
    assert [d.one("forecast-day-name").text for d in (friday, saturday)] == DAY_NAMES[lang]
    assert friday.one("forecast-window").text == WINDOW[lang]
    assert saturday.one("forecast-window").text == WINDOW[lang]
    assert badge_text(friday) == BADGES["go"][lang]
    assert badge_text(saturday) == BADGES["no_go"][lang]


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_reasons_follow_the_table_with_parameters(client, s1, lang):
    _thursday, friday, saturday = days(fetch(client, PAGE, lang)).values()
    assert reasons(friday) == [("clear", REASONS["clear"][lang])]
    assert reasons(saturday) == [("cloudy", REASONS["cloudy"][lang])]


def test_page_s1_reasons_are_a_list_inside_the_day(client, s1):
    friday = days(fetch(client, PAGE, "sr"))["2026-11-27"]
    assert friday.one("verdict-reasons").tag == "ul"
    assert all(r.tag == "li" for r in friday.find_all("verdict-reason"))


def test_page_maybe_verdict_shows_badge_and_its_reasons_in_order(client):
    make_s1()
    # Friday: wind 9 m/s plus poor 7Timer transparency -> maybe(wind, transparency_poor)
    ForecastPoint.objects.filter(
        snapshot__source="open-meteo",
        time__gte=utc(2026, 11, 27, 19),
        time__lte=utc(2026, 11, 27, 22),
    ).update(wind_speed=Decimal("9.0"))
    ForecastPoint.objects.filter(
        snapshot__source="7timer", time__in=[utc(2026, 11, 27, 18), utc(2026, 11, 27, 21)]
    ).update(transparency=7)
    friday = days(fetch(client, PAGE, "en"))["2026-11-27"]
    assert friday.get("data-verdict") == "maybe"
    assert badge_text(friday) == "Uncertain"
    assert reasons(friday) == [
        ("wind", "Windy: about 9 m/s."),
        ("transparency_poor", "Hazy sky (poor transparency)."),
    ]


# --- AC-23: tables of the day ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "dec"),
    [("sr", ","), ("sr-latn", ","), ("en", ".")],
)
def test_page_friday_open_meteo_table_has_four_hourly_rows_in_belgrade_time(client, s1, lang, dec):
    friday = days(fetch(client, PAGE, lang))["2026-11-27"]
    table = friday.one("forecast-hours-open-meteo")
    rows = table.find_all("forecast-hour")
    assert len(rows) == 4
    assert [r.find_all(tag="time")[0].get("datetime") for r in rows] == [
        "2026-11-27T20:00:00+01:00",
        "2026-11-27T21:00:00+01:00",
        "2026-11-27T22:00:00+01:00",
        "2026-11-27T23:00:00+01:00",
    ]
    assert [row_cells(r)[0] for r in rows] == ["20:00", "21:00", "22:00", "23:00"]
    assert [row_cells(r)[1:] for r in rows] == [
        ["10%", "0%", "0%", "10%", f"2{dec}0", f"0{dec}0"],
        ["10%", "0%", "0%", "10%", f"2{dec}5", f"0{dec}0"],
        ["20%", "5%", "0%", "15%", f"3{dec}0", f"0{dec}0"],
        ["20%", "5%", "0%", "15%", f"3{dec}5", f"0{dec}0"],
    ]


def test_page_friday_open_meteo_rows_carry_utc_instant_and_cloud_level(client, s1):
    table = days(fetch(client, PAGE, "sr"))["2026-11-27"].one("forecast-hours-open-meteo")
    rows = table.find_all("forecast-hour")
    assert [
        (r.get("data-time") or "").startswith(f"2026-11-27T{h}:00")
        for r, h in zip(rows, (19, 20, 21, 22), strict=True)
    ] == [True] * 4
    assert [r.one("cloud-cell").get("data-level") for r in rows] == ["1", "1", "2", "2"]


def test_page_saturday_cloud_levels_follow_percent_divided_by_ten(client, s1):
    table = days(fetch(client, PAGE, "en"))["2026-11-28"].one("forecast-hours-open-meteo")
    rows = table.find_all("forecast-hour")
    assert [row_cells(r)[1] for r in rows] == ["80%", "85%", "90%", "85%"]
    assert [r.one("cloud-cell").get("data-level") for r in rows] == ["8", "8", "9", "8"]
    assert [row_cells(r)[2:5] for r in rows] == [
        ["70%", "20%", "0%"],
        ["80%", "20%", "0%"],
        ["85%", "30%", "0%"],
        ["80%", "20%", "0%"],
    ]
    assert {row_cells(r)[5] for r in rows} == {"5.0"}


@pytest.mark.parametrize(
    ("lang", "seeing", "transparency", "precipitation"),
    [
        ("sr", ["добра(3)", "добра(4)"], "добра(3)", "нема"),
        ("en", ["good(3)", "good(4)"], "good(3)", "none"),
    ],
)
def test_page_friday_7timer_table_has_two_rows_with_scale_labels(
    client, s1, lang, seeing, transparency, precipitation
):
    table = days(fetch(client, PAGE, lang))["2026-11-27"].one("forecast-points-7timer")
    rows = table.find_all("forecast-point")
    assert len(rows) == 2
    assert [r.find_all(tag="time")[0].get("datetime") for r in rows] == [
        "2026-11-27T19:00:00+01:00",
        "2026-11-27T22:00:00+01:00",
    ]
    assert [row_cells(r)[0] for r in rows] == ["19:00", "22:00"]
    for row in rows:
        cells = row_cells(row)
        assert cells[1] == "13%"
        assert transparency == cells[3]
        assert precipitation in cells[4]
    assert [row_cells(r)[2] for r in rows] == seeing
    assert [r.one("cloud-cell").get("data-level") for r in rows] == ["1", "1"]


def test_page_saturday_7timer_table_shows_average_scale_and_heavy_cloud(client, s1):
    table = days(fetch(client, PAGE, "en"))["2026-11-28"].one("forecast-points-7timer")
    rows = table.find_all("forecast-point")
    assert [row_cells(r)[1] for r in rows] == ["75%", "75%"]
    assert [row_cells(r)[2:4] for r in rows] == [["average(5)", "average(5)"]] * 2
    assert [r.one("cloud-cell").get("data-level") for r in rows] == ["7", "7"]


def test_page_tables_have_caption_and_header_scopes(client, s1):
    friday = days(fetch(client, PAGE, "en"))["2026-11-27"]
    om = friday.one("forecast-hours-open-meteo")
    st = friday.one("forecast-points-7timer")
    om_table = om if om.tag == "table" else om.find_all(tag="table")[0]
    st_table = st if st.tag == "table" else st.find_all(tag="table")[0]
    assert om_table.find_all(tag="caption")[0].text == "Cloud cover by layer, hourly (Open-Meteo)"
    assert st_table.find_all(tag="caption")[0].text == (
        "Seeing and transparency, every 3 hours (7Timer)"
    )
    om_headers = [th.text for th in om_table.find_all(tag="th") if th.get("scope") == "col"]
    assert om_headers == [
        "Time",
        "Total",
        "Low",
        "Middle",
        "High",
        "Wind, m/s",
        "Precipitation, mm",
    ]
    st_headers = [th.text for th in st_table.find_all(tag="th") if th.get("scope") == "col"]
    assert st_headers == ["Time", "Clouds", "Seeing", "Transparency", "Precipitation"]


def test_page_missing_values_in_the_table_are_shown_as_dash_without_changing_the_verdict(
    client, s1
):
    ForecastPoint.objects.filter(snapshot__source="open-meteo", time=utc(2026, 11, 27, 20)).update(
        cloud_mid=None, wind_speed=None, precipitation_mm=None
    )
    friday = days(fetch(client, PAGE, "sr"))["2026-11-27"]
    rows = friday.one("forecast-hours-open-meteo").find_all("forecast-hour")
    assert row_cells(rows[1])[1:] == ["10%", "0%", "—", "10%", "—", "—"]
    assert row_cells(rows[0])[1:] == ["10%", "0%", "0%", "10%", "2,0", "0,0"]
    assert friday.get("data-verdict") == "go"


def test_page_missing_cloud_value_has_no_level_attribute(client, s1):
    ForecastPoint.objects.filter(snapshot__source="open-meteo", time=utc(2026, 11, 27, 22)).update(
        cloud_cover=None
    )
    friday = days(fetch(client, PAGE, "sr"))["2026-11-27"]
    rows = friday.one("forecast-hours-open-meteo").find_all("forecast-hour")
    assert row_cells(rows[3])[1] == "—"
    assert rows[3].one("cloud-cell").get("data-level") is None
    assert friday.get("data-verdict") == "maybe"  # Open-Meteo no longer covers the window


# --- AC-24: the home widget --------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_home_s1_widget_shows_the_observatory_evenings_with_the_verdicts_of_the_page(
    client, s1, lang
):
    """F1: the page keeps three nights; the home widget shows the two evenings (Fri 27, Sat 28)."""
    page_days = days(fetch(client, PAGE, lang))
    widget = fetch(client, HOME, lang).one("forecast-verdict")
    home_days = {d.get("data-date"): d for d in widget.find_all("forecast-day")}
    assert list(page_days) == ["2026-11-26", "2026-11-27", "2026-11-28"]
    assert list(home_days) == ["2026-11-27", "2026-11-28"]
    for date, day in home_days.items():
        assert day.get("data-verdict") == page_days[date].get("data-verdict")
        assert day.one("forecast-day-name").text == page_days[date].one("forecast-day-name").text
        assert badge_text(day) == badge_text(page_days[date])
        assert reasons(day) == reasons(page_days[date])


def test_home_s1_widget_has_serbian_heading_and_link_to_the_page(client, s1):
    root = fetch(client, HOME, "sr")
    widget = root.one("forecast-verdict")
    assert "Да ли посматрамо?" in widget.text
    link = widget.one("forecast-link")
    assert href_of(link).removeprefix("http://testserver") == "/sr/prognoza/"
    assert "Детаљна прогноза" in link.text


@pytest.mark.parametrize(
    ("lang", "heading", "link"),
    [
        ("en", "Are we observing?", "Detailed forecast"),
        ("sr-latn", "Da li posmatramo?", "Detaljna prognoza"),
    ],
)
def test_home_s1_widget_texts_and_link_follow_the_language(client, s1, lang, heading, link):
    widget = fetch(client, HOME, lang).one("forecast-verdict")
    assert heading in widget.text
    assert link in widget.one("forecast-link").text
    assert href_of(widget.one("forecast-link")).removeprefix("http://testserver") == (
        f"/{lang}/prognoza/"
    )


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_home_has_no_coming_soon_list_any_more(client, s1, lang):
    # stage 6 removed the whole list; its other items became real blocks
    root = fetch(client, HOME, lang)
    assert [n for n in root.descendants() if n.get("id") == "soon"] == []


def test_home_widget_comes_right_after_the_hero(client, s1):
    root = fetch(client, HOME, "sr")
    ordered = [
        n.get("data-testid")
        for n in root.descendants()
        if n.get("data-testid") in {"home-hero", "forecast-verdict", "home-events"}
    ]
    assert ordered.index("home-hero") < ordered.index("forecast-verdict")
    assert ordered.index("forecast-verdict") < ordered.index("home-events")


# --- AC-25: freshness --------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_s1_both_sources_are_fresh_with_age_text(client, s1, lang):
    root = fetch(client, PAGE, lang)
    updated = sources(root)
    assert set(updated) == {"7timer", "open-meteo"}
    assert (updated["7timer"].get("data-state"), updated["open-meteo"].get("data-state")) == (
        "fresh",
        "fresh",
    )
    assert updated["7timer"].text == UPDATED[lang][0]
    assert updated["open-meteo"].text == UPDATED[lang][1]
    assert root.find_all("forecast-stale") == []


@pytest.mark.parametrize(
    ("age", "state"),
    [
        (timedelta(hours=9), "fresh"),
        (timedelta(hours=9, minutes=1), "stale"),
    ],
    ids=["9h-fresh", "9h01-stale"],
)
def test_page_7timer_age_boundary_sets_state_and_stale_notice(client, age, state):
    make_s1(seventimer_age=age)
    root = fetch(client, PAGE, "en")
    updated = sources(root)["7timer"]
    assert updated.get("data-state") == state
    expected = "7Timer: updated 9 hours ago"
    assert updated.text == (f"{expected} (out of date)" if state == "stale" else expected)
    assert (len(root.find_all("forecast-stale")) == 1) is (state == "stale")


def test_page_7timer_stale_uses_serbian_age_text_and_keeps_verdicts_and_tables(client):
    make_s1(seventimer_age=timedelta(hours=9, minutes=1))
    root = fetch(client, PAGE, "sr")
    assert sources(root)["7timer"].text == "7Timer: ажурирано пре 9 сати (застарело)"
    shown = days(root)
    assert [d.get("data-verdict") for d in shown.values()] == ["maybe", "go", "no_go"]
    assert reasons(shown["2026-11-27"]) == [("clear", REASONS["clear"]["sr"])]
    assert len(shown["2026-11-27"].one("forecast-hours-open-meteo").find_all("forecast-hour")) == 4
    assert len(shown["2026-11-27"].one("forecast-points-7timer").find_all("forecast-point")) == 2


def test_page_open_meteo_stale_after_three_hours_and_a_minute(client):
    make_s1(open_meteo_age=timedelta(hours=3, minutes=1))
    root = fetch(client, PAGE, "en")
    assert sources(root)["open-meteo"].get("data-state") == "stale"
    assert sources(root)["7timer"].get("data-state") == "fresh"
    assert sources(root)["open-meteo"].text == "Open-Meteo: updated 3 hours ago (out of date)"
    assert len(root.find_all("forecast-stale")) == 1


def test_page_open_meteo_exactly_three_hours_is_still_fresh(client):
    make_s1(open_meteo_age=timedelta(hours=3))
    root = fetch(client, PAGE, "en")
    assert sources(root)["open-meteo"].get("data-state") == "fresh"
    assert root.find_all("forecast-stale") == []


def test_page_stale_notice_text_names_the_stale_source_in_both_languages(client):
    """F15 / AC-29: the notice names the source that is out of date."""
    make_s1(seventimer_age=timedelta(hours=10))
    assert fetch(client, PAGE, "en").one("forecast-stale").text == STALE_EN
    assert (
        fetch(client, PAGE, "sr").one("forecast-stale").text
        == "Застарели подаци: 7Timer; приказани су последњи примљени подаци."
    )


def test_home_widget_shows_freshness_and_stale_notice(client):
    make_s1(seventimer_age=timedelta(hours=10))
    widget = fetch(client, HOME, "en").one("forecast-verdict")
    assert {k: v.get("data-state") for k, v in sources(widget).items()} == {
        "7timer": "stale",
        "open-meteo": "fresh",
    }
    assert len(widget.find_all("forecast-stale")) == 1


def test_page_stale_source_still_decides_the_verdict(client):
    """A stale 7Timer that covers the window keeps 'go': it is not dropped as a source."""
    make_s1(seventimer_age=timedelta(hours=30))
    friday = days(fetch(client, PAGE, "en"))["2026-11-27"]
    assert friday.get("data-verdict") == "go"


# --- AC-26: states of a day --------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_nosat_saturday_is_an_ordinary_night_with_its_verdict(client, lang):
    """R3: a night without a session is still forecast, only without the session marker."""
    make_s1(nosat=True)
    shown = days(fetch(client, PAGE, lang))
    assert list(shown) == ["2026-11-26", "2026-11-27", "2026-11-28"]
    _thursday, friday, saturday = shown.values()
    assert (friday.get("data-verdict"), friday.get("data-session")) == ("go", "true")
    assert (saturday.get("data-verdict"), saturday.get("data-session")) == ("no_go", "false")
    assert saturday.find_all("forecast-session") == []
    assert saturday.one("forecast-window").text == WINDOW[lang]
    assert reasons(saturday) == [("cloudy", REASONS["cloudy"][lang])]


# 2026-11-28 is two days after FORECAST_NOW: within the sources' reach, so "unavailable", not "yet"
SATURDAY_UNAVAILABLE = {
    "sr": "Субота, 28. новембар 2026: прогноза тренутно није доступна.",
    "sr-latn": "Subota, 28. novembar 2026: prognoza trenutno nije dostupna.",
    "en": "Saturday, 28 November 2026: the forecast is not available right now.",
}
PHONE_CHECK = {
    "sr": "Да ли посматрамо, питајте телефоном: 011 303-2133",
    "sr-latn": "Da li posmatramo, pitajte telefonom: 011 303-2133",
    "en": "Ask by phone whether we are observing: 011 303-2133",
}


@pytest.mark.parametrize("lang", LANGS)
def test_page_short_forecast_saturday_has_no_data_yet(client, lang):
    """N10 (AC-84): Saturday is an observatory evening, so without data it is a state card in its
    place by date (it used to be a grey line); the phone offer sits inside the card, once."""
    make_s1(short=True)
    make_site_settings()
    root = fetch(client, PAGE, lang)
    shown = days(root)
    assert list(shown) == ["2026-11-26", "2026-11-27", "2026-11-28"]
    assert shown["2026-11-27"].get("data-verdict") == "go"
    saturday = shown["2026-11-28"]
    assert "forecast-day--no-data" in (saturday.get("class") or "").split()
    assert (saturday.get("data-session"), saturday.get("data-reason")) == ("true", "unavailable")
    assert saturday.find_all("verdict-badge") == []
    assert saturday.one("forecast-no-data").text == EMPTY[lang]
    (phone,) = root.find_all("phone-check")  # an "unavailable" night offers the phone, once
    assert phone in saturday.descendants()
    assert phone.text == PHONE_CHECK[lang]
    assert href_of(phone) == "tel:+381113032133"


def test_home_widget_shows_the_special_states_like_the_page(client):
    make_s1(nosat=True, short=True)
    widget = fetch(client, HOME, "sr").one("forecast-verdict")
    shown = {d.get("data-date"): d for d in widget.find_all("forecast-day")}
    # F1: the home shows the observatory evenings only. The hours are Fridays only, so these are
    # Fri 27 Nov (with a verdict) and Fri 4 Dec (too early for a forecast: a card, not a line);
    # Thursday and Saturday are ordinary nights and are only counted.
    assert list(shown) == ["2026-11-27", "2026-12-04"]
    assert shown["2026-11-27"].get("data-verdict") == "go"
    assert shown["2026-12-04"].get("data-reason") == "not_yet"
    assert widget.find_all("forecast-other-nights") != []
    assert SATURDAY_UNAVAILABLE["sr"] not in widget.text


def test_page_without_opening_hours_shows_every_day_as_no_public_observing(client):
    make_s1(hours=False)
    shown = days(fetch(client, PAGE, "en"))
    assert [d.get("data-verdict") for d in shown.values()] == ["no_session"] * 3
    assert [d.get("data-session") for d in shown.values()] == ["false"] * 3


# --- AC-27: empty cache ------------------------------------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
@pytest.mark.parametrize("lang", LANGS)
def test_empty_cache_shows_empty_notice_missing_sources_and_no_days(client, template, lang):
    make_s1(empty=True)
    make_site_settings()
    root = fetch(client, template, lang)
    empty = root.one("forecast-empty")
    assert empty.find_all(tag="p")[0].text == EMPTY[lang]
    assert empty.one("phone-check").text == PHONE_CHECK[lang]  # the next step, critique fix F25
    assert root.find_all("forecast-day") == []
    updated = sources(root)
    assert {k: (v.get("data-state"), v.text) for k, v in updated.items()} == {
        "7timer": ("missing", f"7Timer: {NO_DATA_YET[lang]}"),
        "open-meteo": ("missing", f"Open-Meteo: {NO_DATA_YET[lang]}"),
    }
    assert root.find_all("forecast-stale") == []


def test_one_source_missing_other_present_is_not_the_empty_state(client):
    make_s1()
    ForecastSnapshot.objects.filter(source="7timer").delete()
    root = fetch(client, PAGE, "en")
    assert root.find_all("forecast-empty") == []
    assert sources(root)["7timer"].get("data-state") == "missing"
    friday = days(root)["2026-11-27"]
    assert friday.get("data-verdict") == "maybe"  # one source -> not higher than "uncertain"
    assert reasons(friday) == [
        ("single_source", "Only one forecast source is available (Open-Meteo)."),
    ]


# --- AC-28: sources are always visible ----------------------------------------------------------


def _build(state: str) -> None:
    if state == "s1":
        make_s1()
    elif state == "stale":
        make_s1(seventimer_age=timedelta(hours=10), open_meteo_age=timedelta(hours=5))
    elif state == "empty":
        make_s1(empty=True)
    elif state == "no_session":
        make_s1(nosat=True)
    elif state == "no_hours":
        make_s1(hours=False)


@pytest.mark.parametrize("state", ["s1", "stale", "empty", "no_session", "no_hours"])
@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_sources_links_license_and_disclaimer_are_shown_in_every_state(client, template, state):
    _build(state)
    root = fetch(client, template, "en")
    assert href_of(root.one("source-link-7timer")) == SEVENTIMER_SITE_URL
    assert href_of(root.one("source-link-open-meteo")) == "https://open-meteo.com/"
    assert href_of(root.one("source-license-open-meteo")) == (
        "https://creativecommons.org/licenses/by/4.0/"
    )
    assert root.one("forecast-disclaimer").text == DISCLAIMER_EN


def test_sources_site_url_constants_point_at_the_source_sites():
    assert SEVENTIMER_SITE_URL in {"http://www.7timer.info/", "https://www.7timer.info/"}
    assert OPEN_METEO_SITE_URL == "https://open-meteo.com/"
    assert OPEN_METEO_LICENSE_URL == "https://creativecommons.org/licenses/by/4.0/"


@pytest.mark.parametrize("lang", ["sr", "sr-latn"])
def test_sources_block_texts_in_serbian(client, s1, lang):
    root = fetch(client, PAGE, lang)
    sources_block = root.one("forecast-sources")
    assert ("Извори прогнозе:" if lang == "sr" else "Izvori prognoze:") in sources_block.text
    assert root.one("forecast-disclaimer").text.strip()


def test_sources_links_are_plain_links_without_target_and_named_after_the_source(client, s1):
    root = fetch(client, PAGE, "en")
    for testid, name in [
        ("source-link-7timer", "7Timer"),
        ("source-link-open-meteo", "Open-Meteo"),
        ("source-license-open-meteo", "CC BY 4.0"),
    ]:
        node = root.one(testid)
        link = node if node.tag == "a" else node.find_all(tag="a")[0]
        assert link.get("target") is None
        assert name in link.text


# --- AC-29: no network, no leaks, queries ------------------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_pages_make_no_outgoing_requests(client, forecast_mock, s1, template):
    assert client.get(template.format(lang="sr")).status_code == 200
    assert len(forecast_mock.calls) == 0


def test_pages_work_without_data_and_without_network(client, forecast_mock):
    for template in (PAGE, HOME):
        assert client.get(template.format(lang="en")).status_code == 200
    assert len(forecast_mock.calls) == 0


def _extend(snapshot: ForecastSnapshot, extra: int, step: timedelta, factory) -> None:
    last = snapshot.points.order_by("-time").first().time
    batch = [factory(last + step * (i + 1)) for i in range(extra)]
    for point in batch:
        point.snapshot = snapshot
    ForecastPoint.objects.bulk_create(batch)


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_page_query_count_does_not_depend_on_the_number_of_points(client, template):
    snapshots = make_s1()
    url = template.format(lang="sr")
    client.get(url)  # warm up (settings and similar one-time reads)
    with CaptureQueriesContext(connection) as small:
        client.get(url)
    _extend(snapshots["open-meteo"], 168, timedelta(hours=1), lambda t: om_point(t, 50))
    _extend(snapshots["7timer"], 216, timedelta(hours=3), lambda t: st_point(t, 5))
    assert snapshots["7timer"].points.count() + snapshots["open-meteo"].points.count() > 240
    with CaptureQueriesContext(connection) as large:
        client.get(url)
    assert len(large) == len(small)


@pytest.mark.parametrize("lang", ["sr", "en"])
@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_source_error_text_is_never_shown_to_visitors(client, s1, template, lang):
    SourceStatus.record_failure(
        "7timer", timedelta(hours=3), utc(2026, 11, 26, 10, 55), "<script>x</script> HTTP 503"
    )
    html = client.get(template.format(lang=lang)).content.decode()
    assert "<script>x</script>" not in html
    assert "&lt;script&gt;x" not in html
    assert "HTTP 503" not in html
    assert "SourceUnavailable" not in html


def test_snapshot_raw_text_is_never_shown_to_visitors(client):
    snapshots = make_s1()
    snapshots["7timer"].raw = {"note": "<img src=x onerror=alert(1)> SECRET-RAW"}
    snapshots["7timer"].save()
    html = client.get("/sr/prognoza/").content.decode()
    assert "SECRET-RAW" not in html
    assert "onerror" not in html


# --- AC-30: scripts ----------------------------------------------------------------------------


def _strings_with_cyrillic(root: Node) -> list[str]:
    return [s for s in visible_strings(root) if CYRILLIC.search(s)]


@pytest.mark.parametrize("state", ["s1", "stale", "empty", "no_session"])
@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_latin_script_pages_have_no_cyrillic_in_text_and_attributes(client, template, state):
    _build(state)
    root = fetch(client, template, "sr-latn")
    assert _strings_with_cyrillic(root) == []


def test_latin_script_page_shows_transliterated_forecast_strings(client, s1):
    root = fetch(client, PAGE, "sr-latn")
    text = root.text
    for needle in [
        "Petak, 27. novembar 2026",
        "Posmatramo",
        "Ne posmatramo",
        "Vedro: oblačnost 15%, bez padavina, slab vetar.",
        "Oblačno: 85% neba (Open-Meteo).",
        "7Timer: ažurirano pre 2 sata",
    ]:
        assert needle in text, needle


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_english_pages_have_no_serbian_forecast_strings(client, s1, template):
    root = fetch(client, template, "en")
    visible = [s for s in visible_strings(root) if CYRILLIC.search(s)]
    # the society name in the footer/header may keep Cyrillic; no forecast string may
    forecast_area = root.find_all("forecast-day") + root.find_all("forecast-sources")
    for node in forecast_area:
        assert CYRILLIC.search(node.text) is None, node.text
    assert all("Ведро" not in s and "Посматрамо" not in s for s in visible)


def test_english_page_shows_the_english_strings_of_the_table(client, s1):
    root = fetch(client, PAGE, "en")
    _thursday, friday, saturday = days(root).values()
    assert badge_text(friday) == "Observing"
    assert badge_text(saturday) == "Not observing"
    assert "Forecast sources:" in root.text
    assert sources(root)["7timer"].text == "7Timer: updated 2 hours ago"


# --- AC-31: title, description, navigation -----------------------------------------------------


@pytest.mark.parametrize(
    ("lang", "title", "society"),
    [
        ("sr", "Прогноза за посматрање", "Руђер Бошковић"),
        ("sr-latn", "Prognoza za posmatranje", "Ruđer Bošković"),
        ("en", "Observing forecast", "Ruđer Bošković"),
    ],
)
def test_page_title_is_the_page_name_followed_by_the_society_name(client, s1, lang, title, society):
    full = page_title(client.get(PAGE.format(lang=lang)).content.decode())
    assert full.startswith(f"{title} — ")
    assert society in full


def test_page_description_in_english_is_the_specified_text(client, s1):
    root = fetch(client, PAGE, "en")
    descriptions = [
        n.get("content") for n in root.find_all(tag="meta") if n.get("name") == "description"
    ]
    assert descriptions == [META_DESCRIPTION_EN]


@pytest.mark.parametrize("lang", LANGS)
def test_page_head_has_canonical_and_alternates_for_three_languages(client, s1, lang):
    root = fetch(client, PAGE, lang)
    canonical = [n.get("href") for n in link_tags(root, "canonical")]
    assert canonical == [f"http://testserver/{lang}/prognoza/"]
    alternates = {
        n.get("hreflang"): n.get("href") for n in link_tags(root, "alternate") if n.get("hreflang")
    }
    assert alternates == {
        "sr": "http://testserver/sr/prognoza/",
        "sr-latn": "http://testserver/sr-latn/prognoza/",
        "en": "http://testserver/en/prognoza/",
        "x-default": "http://testserver/sr/prognoza/",
    }


@pytest.mark.parametrize("lang", LANGS)
def test_page_empty_state_still_has_title_and_description(client, lang):
    html = client.get(PAGE.format(lang=lang)).content.decode()
    assert page_title(html)
    assert 'name="description"' in html


NAV = NAV_IDS  # the order of the grouped menu (F17), see tests/nav_helpers.py


@pytest.mark.parametrize("lang", LANGS)
def test_navigation_on_the_forecast_page_has_eleven_links_and_marks_only_forecast(client, s1, lang):
    header = fetch(client, PAGE, lang).one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids == NAV
    for testid in NAV:
        link = header.one(testid)
        assert link.get("href") == NAV_HREF[testid].format(lang=lang)
        assert link.get("aria-current") == ("page" if testid == "nav-forecast" else None)


def test_navigation_forecast_label_in_serbian_and_english(client, s1):
    assert fetch(client, PAGE, "sr").one("nav-forecast").text == "Прогноза"
    assert fetch(client, PAGE, "sr-latn").one("nav-forecast").text == "Prognoza"
    assert fetch(client, PAGE, "en").one("nav-forecast").text == "Forecast"


@pytest.mark.parametrize("lang", LANGS)
def test_navigation_on_home_has_forecast_first_of_its_group_and_no_current_marker_on_it(
    client, s1, lang
):
    header = fetch(client, HOME, lang).one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids[0] == "nav-home"
    assert ids.index("nav-forecast") == ids.index("nav-contact") + 1  # F17: first of "Sky and Mars"
    assert header.one("nav-forecast").get("aria-current") is None
    assert header.one("nav-home").get("aria-current") == "page"


def test_language_switcher_on_the_forecast_page_keeps_the_page(client, s1):
    root = fetch(client, PAGE, "sr")
    assert href_of(root.one("lang-en")).removeprefix("http://testserver") == "/en/prognoza/"
    assert href_of(root.one("lang-sr-latn")).removeprefix("http://testserver") == (
        "/sr-latn/prognoza/"
    )


def test_page_html_lang_attribute_matches_language(client, s1):
    for lang in LANGS:
        assert f'lang="{lang}"' in client.get(PAGE.format(lang=lang)).content.decode()


def test_forecast_page_url_reverses_per_language():
    from django.urls import reverse
    from django.utils import translation

    for lang in LANGS:
        with translation.override(lang):
            assert reverse("sky:forecast") == f"/{lang}/prognoza/"


# --- review L3: points far outside the shown windows ---------------------------------------------


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_page_far_away_points_change_neither_the_queries_nor_the_page(client, template):
    snapshots = make_s1()
    url = template.format(lang="en")
    client.get(url)  # warm up
    with CaptureQueriesContext(connection) as before:
        html_before = client.get(url).content.decode()
    far = [om_point(utc(2027, 6, 1, 0) + timedelta(hours=i), 100) for i in range(500)]
    far += [om_point(utc(2025, 1, 1, 0) + timedelta(hours=i), 100) for i in range(500)]
    for point in far:
        point.snapshot = snapshots["open-meteo"]
    ForecastPoint.objects.bulk_create(far)
    with CaptureQueriesContext(connection) as after:
        html_after = client.get(url).content.decode()
    assert len(after) == len(before)
    assert html_after == html_before


# --- Stage 6: the Moon note and the darkness line (AC-35 .. AC-37) -----------------------------

MOON_TEXT = {
    "moon_bright": {
        "sr": "Месец је на небу у време посматрања (осветљен 80%):",
        "en": "The Moon is up during observing (80% lit): a fine telescope target, "
        "but faint objects are harder to see.",
    },
    "moon_up": {
        "sr": "Месец је на небу у време посматрања (осветљен 40%).",
        "en": "The Moon is up during observing (40% lit).",
    },
    "moon_absent": {
        "sr": "Месец није на небу у време посматрања.",
        "en": "The Moon is not up during observing.",
    },
}
DARKNESS = {"sr": "Потпуни мрак од 18:23", "en": "Full darkness from 18:23"}


@pytest.fixture
def s1_n2():
    from tests.sky_factories import make_n2

    make_s1()
    return make_n2()


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_friday_go_with_the_moon_up_shows_the_bright_moon_note(client, s1_n2, lang):
    friday = days(fetch(client, PAGE, lang))["2026-11-27"]
    note = friday.one("verdict-moon")
    assert note.get("data-moon") == "moon_bright"
    expected = MOON_TEXT["moon_bright"][lang]
    assert note.text == expected if lang == "en" else note.text.startswith(expected)


def test_page_moon_note_does_not_change_the_verdict_or_the_reasons(client, s1_n2):
    friday = days(fetch(client, PAGE, "sr"))["2026-11-27"]
    assert friday.get("data-verdict") == "go"
    assert badge_text(friday) == BADGES["go"]["sr"]
    assert reasons(friday) == [("clear", REASONS["clear"]["sr"])]
    assert [n.get("data-moon") for n in friday.find_all("verdict-moon")] == ["moon_bright"]


def test_page_saturday_no_go_has_no_moon_note_but_keeps_its_verdict(client, s1_n2):
    saturday = days(fetch(client, PAGE, "sr"))["2026-11-28"]
    assert saturday.get("data-verdict") == "no_go"
    assert saturday.find_all("verdict-moon") == []
    assert reasons(saturday) == [("cloudy", REASONS["cloudy"]["sr"])]


def test_home_widget_shows_the_same_moon_note_as_the_page(client, s1_n2):
    widget = fetch(client, HOME, "sr").one("forecast-verdict")
    friday = {d.get("data-date"): d for d in widget.find_all("forecast-day")}["2026-11-27"]
    assert friday.one("verdict-moon").get("data-moon") == "moon_bright"
    assert friday.get("data-verdict") == "go"
    assert friday.one("verdict-moon").text.startswith(MOON_TEXT["moon_bright"]["sr"])


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"moon_illumination": 40}, "moon_up"),
        (
            {"moonrise": utc(2026, 11, 27, 23, 30), "moonset": None},
            "moon_absent",
        ),
    ],
    ids=["dim-moon", "moon-rises-after-the-window"],
)
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_page_moon_note_variants_have_their_own_code_and_text(client, lang, override, code):
    from apps.sky.models import SkyTonight

    make_s1()
    from tests.sky_factories import make_n2

    make_n2()
    SkyTonight.objects.filter(date=_date(2026, 11, 27)).update(**override)
    note = days(fetch(client, PAGE, lang))["2026-11-27"].one("verdict-moon")
    assert note.get("data-moon") == code
    assert note.text == MOON_TEXT[code][lang]


def test_page_moon_note_is_shown_for_a_maybe_day(client, s1_n2):
    ForecastSnapshot.objects.filter(source="7timer").delete()  # one source only -> "maybe"
    friday = days(fetch(client, PAGE, "sr"))["2026-11-27"]
    assert friday.get("data-verdict") == "maybe"
    assert friday.one("verdict-moon").get("data-moon") == "moon_bright"


def test_page_friday_with_a_window_shows_the_darkness_line_and_so_does_saturday(client, s1_n2):
    for lang in ("sr", "en"):
        shown = days(fetch(client, PAGE, lang))
        for day in ("2026-11-27", "2026-11-28"):
            assert shown[day].one("forecast-darkness").text.startswith(DARKNESS[lang])


def test_page_day_without_a_window_has_neither_darkness_nor_moon_note(client):
    """Without any observatory hours no night has a window (R3: nosat now has one)."""
    make_s1(hours=False)
    from tests.sky_factories import make_n2

    make_n2()
    saturday = days(fetch(client, PAGE, "sr"))["2026-11-28"]
    assert saturday.get("data-verdict") == "no_session"
    assert saturday.find_all("forecast-darkness") == []
    assert saturday.find_all("verdict-moon") == []


@pytest.mark.parametrize("template", [PAGE, HOME], ids=["page", "home"])
def test_forecast_without_sky_rows_has_no_moon_note_and_no_darkness_line(client, s1, template):
    root = fetch(client, template, "sr")
    assert root.find_all("verdict-moon") == []
    assert root.find_all("forecast-darkness") == []
    verdicts = [d.get("data-verdict") for d in root.find_all("forecast-day")]
    # the page shows Thursday (maybe, a closed night) first; the home shows the two evenings only
    assert verdicts == (["maybe", "go", "no_go"] if template == PAGE else ["go", "no_go"])


def test_page_with_sky_rows_reads_the_nights_of_the_days_with_one_query(client, s1_n2):
    client.get(PAGE.format(lang="sr"))  # warm up
    with CaptureQueriesContext(connection) as queries:
        assert client.get(PAGE.format(lang="sr")).status_code == 200
    assert len([q for q in queries if 'FROM "sky_skytonight"' in q["sql"]]) == 1


def test_page_without_sky_rows_still_reads_the_nights_with_one_query(client, s1):
    client.get(PAGE.format(lang="sr"))
    with CaptureQueriesContext(connection) as queries:
        client.get(PAGE.format(lang="sr"))
    assert len([q for q in queries if 'FROM "sky_skytonight"' in q["sql"]]) == 1


def test_navigation_sky_item_follows_forecast_and_is_labelled_in_the_three_languages(client, s1):
    header = fetch(client, HOME, "sr").one("site-header")
    ids = [n.get("data-testid") for n in header.descendants() if n.get("data-testid") in NAV]
    assert ids[ids.index("nav-forecast") : ids.index("nav-forecast") + 3] == [
        "nav-forecast",
        "nav-sky",
        "nav-mars",
    ]
    assert fetch(client, PAGE, "sr").one("nav-sky").text == "Небо"
    assert fetch(client, PAGE, "sr-latn").one("nav-sky").text == "Nebo"
    assert fetch(client, PAGE, "en").one("nav-sky").text == "Sky"
