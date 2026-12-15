"""The page "Sky over Belgrade tonight" `/<lang>/nebo/` (spec stage-6, 6.6, 6.7; AC-26 .. AC-34).

Time is frozen at 2026-12-04 15:00Z (16:00 in Belgrade): the default night is 2026-12-04 and the
set N1 (6.3.8) is its data. The expected strings are the Serbian and English texts of 6.6.4.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from tests.html_helpers import CYRILLIC, Node, href_of, icon_refs, page_title, parse
from tests.sky_factories import (
    ALL_PLANETS_VISIBLE,
    N1_FIELDS,
    NO_PLANETS_VISIBLE,
    make_n1_range,
    make_night,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_sky_now", "no_site_url"),
]

PAGE = "/{lang}/nebo/"
LANGS = ["sr", "sr-latn", "en"]
ORIGIN = "http://testserver"
SUN_KINDS = [
    "sunset",
    "civil_dusk",
    "nautical_dusk",
    "astronomical_dusk",
    "astronomical_dawn",
    "nautical_dawn",
    "civil_dawn",
    "sunrise",
]
# N1 in Belgrade (UTC+1, rounded to the minute): 15:58:10Z -> 16:58, ... (6.3.2)
N1_LABELS = ["16:58", "17:31", "18:06", "18:23", "05:58", "06:30", "07:06", "07:38"]
SR_EVENT_NAMES = [
    "Залазак Сунца",
    "Крај грађанског сумрака",
    "Крај наутичког сумрака",
    "Крај астрономског сумрака",
    "Почетак астрономског сумрака",
    "Почетак наутичког сумрака",
    "Почетак грађанског сумрака",
    "Излазак Сунца",
]


def get(client, path: str, **params):
    return client.get(path, params) if params else client.get(path)


def fetch(client, path: str, **params) -> Node:
    response = get(client, path, **params)
    assert response.status_code == 200
    return parse(response.content.decode())


def parse_iso(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def local_href(node: Node) -> str:
    return href_of(node).removeprefix(ORIGIN)


@pytest.fixture
def n1():
    return make_night(date(2026, 12, 4))


@pytest.fixture
def n1_range():
    return make_n1_range()


# --- AC-26: the page on N1 ----------------------------------------------------------------------


def test_page_n1_sr_has_root_testid_one_h1_and_the_date_of_the_night(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    assert len(root.find_all("page-sky")) == 1
    h1 = root.find_all(tag="h1")
    assert len(h1) == 1
    assert "Небо изнад Београда вечерас" in h1[0].text
    assert root.one("sky-date-label").text == "Петак, 4. децембар 2026"
    assert root.find_all("sky-empty") == []
    assert root.find_all("sky-date-invalid") == []


def test_page_n1_sr_shows_the_eight_sun_events_in_order_with_belgrade_times(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    events = root.find_all("sky-event")
    assert len(events) == 8
    assert [e.get("data-kind") for e in events] == SUN_KINDS
    for event, name, label, kind in zip(events, SR_EVENT_NAMES, N1_LABELS, SUN_KINDS, strict=True):
        assert name in event.text, kind
        assert label in event.text, kind
        exact = N1_FIELDS[kind]
        shown = parse_iso(event.get("data-time"))
        assert abs(shown - exact) <= timedelta(seconds=30), kind  # rounded to the minute
    assert all(e in root.one("sky-twilight").descendants() for e in events)


def test_page_n1_sr_shows_the_moon_phase_illumination_and_its_events(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    moon = root.one("sky-moon")
    phase = moon.one("moon-phase")
    assert phase.get("data-phase") == "waxing_gibbous"
    assert phase.text == "Растући Месец"
    illumination = moon.one("moon-illumination")
    assert illumination.get("data-value") == "78"
    assert illumination.text == "78%"
    events = {e.get("data-kind"): e for e in moon.find_all("sky-moon-event")}
    assert list(events) == ["moonrise", "moon_transit", "moonset"]  # by time
    assert "Излазак Месеца" in events["moonrise"].text and "14:40" in events["moonrise"].text
    assert (
        "Највиши положај" in events["moon_transit"].text and "21:25" in events["moon_transit"].text
    )
    assert "Залазак Месеца" in events["moonset"].text
    assert "04:10" in events["moonset"].text and "сутрадан" in events["moonset"].text


def test_page_n1_sr_moon_events_are_not_counted_as_sun_events(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    assert len(root.find_all("sky-event")) == 8
    assert len(root.find_all("sky-moon-event")) == 3


def test_page_n1_sr_lists_visible_planets_first_by_start_time_then_the_invisible_ones(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    planets = root.one("sky-planets").find_all("sky-planet")
    assert [p.get("data-body") for p in planets] == [
        "venus",
        "saturn",
        "jupiter",
        "mercury",
        "mars",
    ]
    assert [p.get("data-visible") for p in planets] == ["true", "true", "true", "false", "false"]
    assert [p.get("data-period") for p in planets[:3]] == ["evening"] * 3
    names = ["Венера", "Сатурн", "Јупитер", "Меркур", "Марс"]
    for planet, name in zip(planets, names, strict=True):
        assert name in planet.text


def test_page_n1_sr_venus_shows_direction_altitude_and_time(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    venus = next(p for p in root.find_all("sky-planet") if p.get("data-body") == "venus")
    assert venus.get("data-direction") == "SW"
    assert venus.one("planet-direction").text == "југозапад"
    altitude = venus.one("planet-altitude").text
    assert "18°" in altitude
    assert "17:31" in altitude  # the best moment 16:30:40Z -> 17:31
    when = venus.one("planet-when").text
    assert "од сумрака" in when  # it is visible from the end of civil twilight
    assert "18:40" in when  # visible until 17:40Z


def test_page_n1_sr_saturn_and_jupiter_directions_and_altitudes(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    by_body = {p.get("data-body"): p for p in root.find_all("sky-planet")}
    assert by_body["saturn"].get("data-direction") == "S"
    assert by_body["saturn"].one("planet-direction").text == "југ"
    assert "32°" in by_body["saturn"].one("planet-altitude").text
    assert by_body["jupiter"].get("data-direction") == "S"
    assert "64°" in by_body["jupiter"].one("planet-altitude").text


def test_page_n1_invisible_planets_have_no_direction_or_altitude(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    for planet in root.find_all("sky-planet"):
        if planet.get("data-visible") == "false":
            assert planet.find_all("planet-altitude") == []
            assert planet.find_all("planet-direction") == []


def test_page_n1_has_the_explanation_and_the_source_link(client, n1):
    root = fetch(client, PAGE.format(lang="sr"))
    assert "Времена су локална (Београд)" in root.one("sky-note").text
    link = root.one("sky-source-link")
    assert link.get("href") == "https://rhodesmill.org/skyfield/"
    assert "noopener" in (link.get("rel") or "")
    assert link.get("target") is None


def test_page_n1_times_are_time_elements_with_a_belgrade_offset(client, n1):
    html = get(client, PAGE.format(lang="sr")).content.decode()
    assert '<time datetime="2026-12-04T16:58' in html
    assert "+01:00" in html


# --- AC-27: choosing a date ---------------------------------------------------------------------


def test_page_datum_in_the_future_shows_that_night_and_its_neighbours_links(client, n1_range):
    response = get(client, PAGE.format(lang="sr"), datum="2026-12-10")
    assert response.status_code == 200
    html = response.content.decode()
    root = parse(html)
    assert page_title(html).startswith("Небо изнад Београда: Четвртак, 10. децембар 2026")
    assert root.one("sky-date-label").text == "Четвртак, 10. децембар 2026"
    assert local_href(root.one("sky-prev")).endswith("?datum=2026-12-09")
    assert local_href(root.one("sky-next")).endswith("?datum=2026-12-11")
    assert local_href(root.one("sky-tonight-link")).split("?")[0] == "/sr/nebo/"
    assert "datum" not in local_href(root.one("sky-tonight-link"))
    first_event = root.find_all("sky-event")[0]
    assert parse_iso(first_event.get("data-time")).date() == date(2026, 12, 10)


def test_page_datum_of_tonight_has_no_tonight_link_and_a_previous_link(client, n1_range):
    root = fetch(client, PAGE.format(lang="sr"), datum="2026-12-04")
    assert root.find_all("sky-tonight-link") == []
    assert local_href(root.one("sky-prev")).endswith("?datum=2026-12-03")
    assert local_href(root.one("sky-next")).endswith("?datum=2026-12-05")


def test_page_default_night_has_no_tonight_link(client, n1_range):
    assert fetch(client, PAGE.format(lang="sr")).find_all("sky-tonight-link") == []


def test_page_past_night_shows_its_data_and_a_link_back_to_tonight(client, n1_range):
    root = fetch(client, PAGE.format(lang="sr"), datum="2026-11-01")
    assert root.one("sky-date-label").text == "Недеља, 1. новембар 2026"
    assert local_href(root.one("sky-prev")).endswith("?datum=2026-10-31")
    assert local_href(root.one("sky-next")).endswith("?datum=2026-11-02")
    assert local_href(root.one("sky-tonight-link")).split("?")[0] == "/sr/nebo/"
    assert len(root.find_all("sky-event")) == 8
    assert root.find_all("sky-empty") == []
    assert root.one("moon-illumination").text == "78%"


def test_page_past_night_is_marked_as_past_and_tonight_is_not(client, n1_range):
    assert len(fetch(client, PAGE.format(lang="sr"), datum="2026-11-01").find_all("sky-past")) == 1
    assert fetch(client, PAGE.format(lang="sr")).find_all("sky-past") == []


def test_page_first_night_has_no_previous_link(client, n1_range):
    root = fetch(client, PAGE.format(lang="sr"), datum="2025-01-01")
    assert root.find_all("sky-prev") == []
    assert local_href(root.one("sky-next")).endswith("?datum=2025-01-02")
    assert root.one("sky-date-label").text == "Среда, 1. јануар 2025"


def test_page_last_night_has_no_next_link(client, n1_range):
    root = fetch(client, PAGE.format(lang="sr"), datum="2027-02-02")
    assert root.find_all("sky-next") == []
    assert local_href(root.one("sky-prev")).endswith("?datum=2027-02-01")


def test_page_date_input_has_the_range_of_the_archive_and_the_current_value(client, n1_range):
    field = fetch(client, PAGE.format(lang="sr"), datum="2026-12-10").one("sky-date-input")
    assert field.get("type") == "date"
    assert field.get("name") == "datum"
    assert field.get("min") == "2025-01-01"
    assert field.get("max") == "2027-02-02"
    assert field.get("value") == "2026-12-10"
    form = fetch(client, PAGE.format(lang="sr")).one("sky-date-form")
    assert (form.get("method") or "get").lower() == "get"
    assert fetch(client, PAGE.format(lang="sr")).one("sky-date-submit").text == "Прикажи"


def test_page_date_range_moves_with_the_clock_at_six_in_the_morning(client, n1_range):
    import time_machine

    with time_machine.travel(datetime(2026, 12, 5, 4, 59, tzinfo=UTC), tick=False):
        before = fetch(client, PAGE.format(lang="sr"))
    with time_machine.travel(datetime(2026, 12, 5, 5, 0, tzinfo=UTC), tick=False):
        after = fetch(client, PAGE.format(lang="sr"))
    assert before.one("sky-date-label").text == "Петак, 4. децембар 2026"
    assert after.one("sky-date-label").text == "Субота, 5. децембар 2026"
    assert before.one("sky-date-input").get("max") == "2027-02-02"
    assert after.one("sky-date-input").get("max") == "2027-02-03"


# --- AC-28: an invalid date ----------------------------------------------------------------------

INVALID = [
    "2027-02-03",
    "2024-12-31",
    "2026-2-10",
    "2026-02-30",
    "abc",
    " 2026-12-10",
    "2026-12-10T00",
    "２０２６-12-10",
    "x" * 1000,
    "<script>alert(1)</script>",
    "2026-12-10;drop table",
]


@pytest.mark.parametrize("raw", INVALID, ids=[f"v{n}" for n in range(len(INVALID))])
def test_page_invalid_datum_shows_tonight_with_a_notice_and_never_the_raw_value(client, n1, raw):
    response = get(client, PAGE.format(lang="sr"), datum=raw)
    assert response.status_code == 200
    html = response.content.decode()
    root = parse(html)
    notice = root.one("sky-date-invalid").text
    assert "1. јануар 2025" in notice
    assert "2. фебруар 2027" in notice
    assert root.one("sky-date-label").text == "Петак, 4. децембар 2026"
    assert len(root.find_all("sky-event")) == 8
    if len(raw) >= 8:
        assert raw not in html
    assert "alert(1)" not in html
    assert "<script>alert" not in html


def test_page_invalid_datum_notice_has_a_decorative_svg_icon_not_a_css_symbol(client, n1):
    """Critique fix F13 (AC-18): the notice carries the `#i-maybe` icon, hidden from readers."""
    notice = parse(get(client, PAGE.format(lang="sr"), datum="1999-01-01").content.decode()).one(
        "sky-date-invalid"
    )
    svgs = notice.find_all(tag="svg")
    assert [svg.get("aria-hidden") for svg in svgs] == ["true"]
    assert icon_refs(svgs[0]) == ["#i-maybe"]


def test_page_valid_datum_has_no_invalid_notice(client, n1_range):
    assert (
        fetch(client, PAGE.format(lang="sr"), datum="2026-12-10").find_all("sky-date-invalid") == []
    )


def test_page_repeated_datum_uses_the_last_value(client, n1_range):
    response = client.get(PAGE.format(lang="sr") + "?datum=garbage&datum=2026-12-10")
    root = parse(response.content.decode())
    assert root.one("sky-date-label").text == "Четвртак, 10. децембар 2026"
    assert root.find_all("sky-date-invalid") == []


# --- AC-29: no data for the date -----------------------------------------------------------------

EMPTY_TEXT = {
    "sr": "Подаци о небу за овај датум тренутно нису доступни.",
    "en": "Sky data for this date is not available right now.",
}


@pytest.mark.parametrize("datum", ["2026-12-10", "2026-11-15"], ids=["future", "past"])
def test_page_without_a_row_for_the_date_shows_the_empty_state_and_the_date_form(client, datum):
    root = fetch(client, PAGE.format(lang="sr"), datum=datum)
    assert root.one("sky-empty").text == EMPTY_TEXT["sr"]
    assert root.find_all("sky-date-form") != []
    assert root.find_all("sky-event") == []
    assert root.find_all("sky-planet") == []


def test_page_without_any_row_shows_the_empty_state_for_tonight_in_english(client):
    root = fetch(client, PAGE.format(lang="en"))
    assert root.one("sky-empty").text == EMPTY_TEXT["en"]
    assert root.one("sky-date-input").get("min") == "2025-01-01"


def test_page_empty_state_still_links_to_the_neighbouring_nights(client):
    root = fetch(client, PAGE.format(lang="sr"), datum="2026-12-10")
    assert local_href(root.one("sky-prev")).endswith("?datum=2026-12-09")
    assert local_href(root.one("sky-tonight-link")).split("?")[0] == "/sr/nebo/"


# --- AC-30: languages ----------------------------------------------------------------------------


def test_page_n1_en_has_english_texts(client, n1):
    root = fetch(client, PAGE.format(lang="en"))
    assert "Sky over Belgrade tonight" in root.find_all(tag="h1")[0].text
    assert root.one("sky-date-label").text == "Friday, 4 December 2026"
    assert root.one("moon-phase").text == "Waxing gibbous"
    assert root.one("moon-illumination").text == "78%"
    venus = next(p for p in root.find_all("sky-planet") if p.get("data-body") == "venus")
    assert venus.one("planet-direction").text == "south-west"
    assert "18°" in venus.one("planet-altitude").text
    assert "Sunset" in root.find_all("sky-event")[0].text
    assert root.one("sky-date-submit").text == "Show"
    assert "Venus" in venus.text


def test_page_n1_sr_latn_is_transliterated_without_cyrillic(client, n1):
    html = get(client, PAGE.format(lang="sr-latn")).content.decode()
    root = parse(html)
    assert root.one("moon-phase").text == "Rastući Mesec"
    assert root.one("sky-date-label").text == "Petak, 4. decembar 2026"
    assert CYRILLIC.findall(html) == []
    venus = next(p for p in root.find_all("sky-planet") if p.get("data-body") == "venus")
    assert venus.one("planet-direction").text == "jugozapad"


def test_page_html_lang_attribute_follows_the_language(client, n1):
    for lang in LANGS:
        assert f'lang="{lang}"' in get(client, PAGE.format(lang=lang)).content.decode()


# --- AC-32: the menu -----------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_page_marks_only_the_sky_item_current_even_with_a_date(client, n1_range, lang):
    root = fetch(client, PAGE.format(lang=lang), datum="2026-12-10")
    header = root.one("site-header")
    link = header.one("nav-sky")
    assert link.get("aria-current") == "page"
    assert local_href(link) == f"/{lang}/nebo/"
    for testid in ("nav-home", "nav-forecast", "nav-mars", "nav-events", "nav-blog"):
        assert header.one(testid).get("aria-current") is None


# --- AC-34: the page does not calculate ----------------------------------------------------------


def test_pages_do_not_calculate_when_the_calculation_would_fail(client, n1, monkeypatch):
    from apps.sky import astronomy

    def boom(*args, **kwargs):
        raise AssertionError("the page must not calculate the sky")

    monkeypatch.setattr(astronomy, "compute_night", boom)
    monkeypatch.setattr(astronomy, "load_ephemeris", boom)
    for path in ("/sr/", "/sr/nebo/", "/sr/nebo/?datum=2026-12-03", "/sr/prognoza/"):
        assert client.get(path).status_code == 200, path


def test_importing_the_views_and_tags_does_not_load_skyfield_or_numpy():
    code = (
        "import sys, django; django.setup(); before = set(sys.modules); "
        "import apps.sky.views, apps.sky.templatetags.sky_tags; "
        "new = [m for m in ('skyfield', 'numpy') if m in sys.modules and m not in before]; "
        "sys.exit('loaded: ' + ','.join(new) if new else 0)"
    )
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr


def _count_queries(client, path: str) -> int:
    client.get(path)  # warm up the caches of the first request
    with CaptureQueriesContext(connection) as queries:
        assert client.get(path).status_code == 200
    return len(queries)


def test_page_number_of_queries_does_not_depend_on_the_number_of_visible_planets(client):
    make_night(date(2026, 12, 4), planets=NO_PLANETS_VISIBLE)
    make_night(date(2026, 12, 5), planets=ALL_PLANETS_VISIBLE)
    none_visible = _count_queries(client, "/sr/nebo/")
    all_visible = _count_queries(client, "/sr/nebo/?datum=2026-12-05")
    assert none_visible == all_visible


def test_page_reads_the_night_and_its_planets_with_one_query_each(client, n1):
    """One query for the night, one for its planets and, since the lunar month, one more for
    the 30 nights of the moon block (AC-22 of docs/proposals/2026-12-15-demo-content.md: at
    most +1 query). The two `sky_skytonight` queries differ in columns: the night reads the
    whole row (`latitude`), the moon block only the moon columns."""
    client.get("/sr/nebo/")
    with CaptureQueriesContext(connection) as queries:
        client.get("/sr/nebo/")
    sql = [q["sql"] for q in queries]
    nights = [s for s in sql if 'FROM "sky_skytonight"' in s]
    night = [s for s in nights if '"sky_skytonight"."latitude"' in s]
    moon = [s for s in nights if '"sky_skytonight"."latitude"' not in s]
    assert (len(night), len(moon)) == (1, 1), nights
    assert "moon_phase_at" in moon[0]
    assert len([s for s in sql if 'FROM "sky_skyplanet"' in s]) == 1


def test_page_never_writes_to_the_database(client, n1):
    with CaptureQueriesContext(connection) as queries:
        client.get("/sr/nebo/")
        client.get("/sr/nebo/?datum=2026-12-10")
    writes = [
        q["sql"]
        for q in queries
        if q["sql"].lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))
        and "django_session" not in q["sql"]
    ]
    assert writes == []


# --- AC-28: the language switcher does not reflect the raw date --------------------------


def _switcher_hrefs(root: Node) -> list[str]:
    return [
        (root.one(f"lang-{code}").get("href") or "").removeprefix(ORIGIN)
        for code in ("sr", "sr-latn", "en")
    ]


@pytest.mark.parametrize("raw", ["abc", "2026-02-30", "2027-02-03", "<script>alert(1)</script>"])
def test_language_switcher_with_an_invalid_datum_links_without_a_query_string(client, n1, raw):
    root = fetch(client, PAGE.format(lang="sr"), datum=raw)
    assert _switcher_hrefs(root) == ["/sr/nebo/", "/sr-latn/nebo/", "/en/nebo/"]


def test_language_switcher_with_a_valid_datum_keeps_the_normalised_date(client, n1_range):
    root = fetch(client, PAGE.format(lang="sr"), datum="2026-12-10")
    assert _switcher_hrefs(root) == [
        "/sr/nebo/?datum=2026-12-10",
        "/sr-latn/nebo/?datum=2026-12-10",
        "/en/nebo/?datum=2026-12-10",
    ]
