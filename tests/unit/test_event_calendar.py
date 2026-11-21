"""ics_utc, google_calendar_url and ics_calendar (spec stage-3, 6.3.3, 6.3.4, 6.4;
AC-7, AC-8, AC-9, AC-11, AC-12). Events are not saved: no database, no network.

The reference event always has a location, so nothing reads SiteSettings here.
"""

import re
from datetime import UTC, datetime
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
from icalendar import Calendar

from apps.events.calendar import (
    ICS_UID_DOMAIN,
    google_calendar_url,
    ics_calendar,
    ics_uid,
    ics_utc,
)
from tests.events_factories import (
    REFERENCE_SLUG,
    REFERENCE_UID,
    REFERENCE_UPDATED_AT,
    bg,
    build_reference_event,
)
from tests.html_helpers import CYRILLIC

pytestmark = [pytest.mark.unit, pytest.mark.usefixtures("freeze_events_now")]

EVENT_PATH = f"/{{lang}}/dogadjaji/{REFERENCE_SLUG}/"
EXPECTED_GOOGLE_URL = (
    "https://calendar.google.com/calendar/render?action=TEMPLATE&text=Lecture%3A%20Mars"
    "&dates=20270328T170000Z/20270328T190000Z"
    "&details=Public%20lecture%0A%0Ahttp%3A//testserver/en/dogadjaji/predavanje-mars-2027-03-28/"
    "&location=Observatory%2C%20Kalemegdan&ctz=Europe/Belgrade"
)


def event_url_for(language: str):
    def _url(event) -> str:
        return f"http://testserver{EVENT_PATH.format(lang=language)}"

    return _url


def build_ics(events, language="en", **kwargs) -> bytes:
    return ics_calendar(events, language=language, event_url=event_url_for(language), **kwargs)


def one_vevent(body: bytes):
    events = Calendar.from_ical(body).walk("VEVENT")
    assert len(events) == 1
    return events[0]


def unfolded_lines(body: bytes) -> list[str]:
    return body.decode("utf-8").replace("\r\n ", "").split("\r\n")


# --- AC-7: ics_utc ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("local", "expected"),
    [
        (bg(2026, 3, 28, 19), "20260328T180000Z"),
        (bg(2026, 3, 29, 19), "20260329T170000Z"),
        (bg(2026, 10, 24, 19), "20261024T170000Z"),
        (bg(2026, 10, 25, 19), "20261025T180000Z"),
        (bg(2026, 10, 24, 22), "20261024T200000Z"),
        (bg(2026, 10, 25, 4), "20261025T030000Z"),
        (bg(2027, 3, 27, 19), "20270327T180000Z"),
        (bg(2027, 3, 28, 19), "20270328T170000Z"),
        (bg(2027, 10, 30, 19), "20271030T170000Z"),
        (bg(2027, 10, 31, 19), "20271031T180000Z"),
    ],
    ids=[
        "2026-before-dst-start",
        "2026-dst-start-day",
        "2026-before-dst-end",
        "2026-dst-end-day",
        "2026-interval-start-across-change",
        "2026-interval-end-across-change",
        "2027-before-dst-start",
        "2027-dst-start-day",
        "2027-before-dst-end",
        "2027-dst-end-day",
    ],
)
def test_ics_utc_belgrade_local_time_returns_utc_basic_format(local, expected):
    assert ics_utc(local) == expected


def test_ics_utc_utc_input_is_formatted_unchanged():
    assert ics_utc(datetime(2027, 3, 28, 17, 0, tzinfo=UTC)) == "20270328T170000Z"


# --- AC-8: Google Calendar link ---------------------------------------------------------------


def test_google_calendar_url_reference_event_matches_reference_string_exactly():
    url = google_calendar_url(
        build_reference_event(),
        language="en",
        event_url="http://testserver/en/dogadjaji/predavanje-mars-2027-03-28/",
    )
    assert url == EXPECTED_GOOGLE_URL


def test_google_calendar_url_parameters_come_in_the_documented_order():
    url = google_calendar_url(
        build_reference_event(), language="en", event_url="http://testserver/en/x/"
    )
    keys = [pair.split("=")[0] for pair in urlsplit(url).query.split("&")]
    assert keys == ["action", "text", "dates", "details", "location", "ctz"]


def test_google_calendar_url_serbian_cyrillic_keeps_cyrillic_title():
    url = google_calendar_url(
        build_reference_event(), language="sr", event_url="http://testserver/sr/x/"
    )
    params = parse_qs(urlsplit(url).query)
    assert params["text"] == ["Предавање: Марс"]
    assert params["location"] == ["Опсерваторија, Калемегдан"]
    assert params["dates"] == ["20270328T170000Z/20270328T190000Z"]


def test_google_calendar_url_serbian_latin_has_no_cyrillic_after_unquote():
    url = google_calendar_url(
        build_reference_event(), language="sr-latn", event_url="http://testserver/sr-latn/x/"
    )
    params = parse_qs(urlsplit(url).query)
    assert params["text"] == ["Predavanje: Mars"]
    assert params["location"] == ["Opservatorija, Kalemegdan"]
    for name in ("text", "details", "location"):
        assert CYRILLIC.findall(unquote(" ".join(params[name]))) == [], name
    assert params["details"] == ["Javno predavanje\n\nhttp://testserver/sr-latn/x/"]


def test_google_calendar_url_event_without_summary_has_only_page_address_in_details():
    event = build_reference_event(
        summary_sr="", summary_en="", description_sr="", description_en=""
    )
    url = google_calendar_url(event, language="en", event_url="http://testserver/en/x/")
    assert parse_qs(urlsplit(url).query)["details"] == ["http://testserver/en/x/"]


def test_google_calendar_url_dates_use_utc_for_the_summer_event():
    # 28 March 2027 is the day Belgrade moves to UTC+2: 19:00 local = 17:00Z.
    url = google_calendar_url(
        build_reference_event(), language="en", event_url="http://testserver/en/x/"
    )
    assert "dates=20270328T170000Z/20270328T190000Z" in url


# --- AC-9: .ics of the reference event --------------------------------------------------------


def test_ics_uid_is_event_uid_at_adrb_org():
    assert ICS_UID_DOMAIN == "adrb.org"
    assert ics_uid(build_reference_event()) == f"{REFERENCE_UID}@adrb.org"


def test_ics_calendar_reference_event_has_one_vevent_with_all_fields():
    body = ics_calendar(
        [build_reference_event()],
        language="en",
        event_url=event_url_for("en"),
    )
    calendar = Calendar.from_ical(body)
    assert str(calendar["VERSION"]) == "2.0"
    assert str(calendar["PRODID"]) == "-//ADRB//adrb-site//EN"
    assert str(calendar["METHOD"]) == "PUBLISH"
    assert str(calendar["CALSCALE"]) == "GREGORIAN"
    event = one_vevent(body)
    assert str(event["UID"]) == f"{REFERENCE_UID}@adrb.org"
    assert event["DTSTART"].dt == datetime(2027, 3, 28, 17, 0, tzinfo=UTC)
    assert event["DTEND"].dt == datetime(2027, 3, 28, 19, 0, tzinfo=UTC)
    assert event["DTSTAMP"].dt == datetime(2026, 11, 20, 11, 0, tzinfo=UTC)
    assert event["LAST-MODIFIED"].dt == REFERENCE_UPDATED_AT
    assert str(event["SUMMARY"]) == "Lecture: Mars"
    assert str(event["LOCATION"]) == "Observatory, Kalemegdan"
    assert str(event["DESCRIPTION"]) == (
        "Public lecture\n\nhttp://testserver/en/dogadjaji/predavanje-mars-2027-03-28/"
    )
    assert str(event["URL"]) == "http://testserver/en/dogadjaji/predavanje-mars-2027-03-28/"
    assert str(event["STATUS"]) == "CONFIRMED"
    assert int(event["SEQUENCE"]) == 0


def test_ics_calendar_reference_event_raw_lines_use_utc_z_form():
    lines = unfolded_lines(build_ics([build_reference_event()]))
    for expected in (
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//ADRB//adrb-site//EN",
        "METHOD:PUBLISH",
        f"UID:{REFERENCE_UID}@adrb.org",
        "DTSTART:20270328T170000Z",
        "DTEND:20270328T190000Z",
        "DTSTAMP:20261120T110000Z",
        "SUMMARY:Lecture: Mars",
        "STATUS:CONFIRMED",
        "SEQUENCE:0",
    ):
        assert expected in lines, expected


def test_ics_calendar_lines_end_with_crlf_and_have_no_timezone_components():
    body = build_ics([build_reference_event()])
    assert body.endswith(b"\r\n")
    assert b"\n" not in body.replace(b"\r\n", b"")
    text = body.decode("utf-8")
    assert "TZID" not in text
    assert "VTIMEZONE" not in text


def test_ics_calendar_without_calendar_name_has_no_wr_properties():
    calendar = Calendar.from_ical(build_ics([build_reference_event()]))
    assert "X-WR-CALNAME" not in calendar
    assert "X-WR-TIMEZONE" not in calendar


def test_ics_calendar_with_calendar_name_sets_name_and_belgrade_timezone():
    calendar = Calendar.from_ical(build_ics([build_reference_event()], calendar_name="ADRB events"))
    assert str(calendar["X-WR-CALNAME"]) == "ADRB events"
    assert str(calendar["X-WR-TIMEZONE"]) == "Europe/Belgrade"


def test_ics_calendar_no_events_is_a_valid_empty_calendar():
    calendar = Calendar.from_ical(build_ics([]))
    assert calendar.walk("VEVENT") == []
    assert str(calendar["VERSION"]) == "2.0"


def test_ics_calendar_several_events_keep_given_order_and_unique_uids():
    first = build_reference_event(title_en="First")
    second = build_reference_event(
        title_en="Second",
        uid="7f1c2d3e-0000-4000-8000-000000000002",
        starts_at=bg(2027, 4, 1, 19),
        ends_at=bg(2027, 4, 1, 20),
    )
    vevents = Calendar.from_ical(build_ics([first, second])).walk("VEVENT")
    assert [str(v["SUMMARY"]) for v in vevents] == ["First", "Second"]
    assert len({str(v["UID"]) for v in vevents}) == 2


def test_ics_calendar_long_summary_is_kept_whole_after_parsing():
    event = build_reference_event(summary_en="Дугачак анонс " * 10)
    description = str(one_vevent(build_ics([event]))["DESCRIPTION"])
    assert description.startswith("Дугачак анонс " * 10)


# --- AC-11: injection through user text -------------------------------------------------------


def test_ics_calendar_crlf_in_title_cannot_inject_a_second_event():
    event = build_reference_event(title_en="Talk\r\nBEGIN:VEVENT\r\nSUMMARY:x")
    body = build_ics([event])
    assert len(Calendar.from_ical(body).walk("VEVENT")) == 1
    lines = body.decode("utf-8").split("\r\n")
    assert [line for line in lines if line.startswith("BEGIN:VEVENT")] == ["BEGIN:VEVENT"]
    summary = str(one_vevent(body)["SUMMARY"])
    assert "\r" not in summary
    assert "\n" not in summary
    assert summary == "Talk BEGIN:VEVENT SUMMARY:x"


def test_ics_calendar_separators_in_location_survive_parsing():
    body = build_ics([build_reference_event(location_en="A;B,C")])
    assert str(one_vevent(body)["LOCATION"]) == "A;B,C"


def test_ics_calendar_newline_in_summary_stays_in_description():
    body = build_ics([build_reference_event(summary_en="line1\nline2")])
    assert "line1\nline2" in str(one_vevent(body)["DESCRIPTION"])


def test_ics_calendar_control_characters_in_single_line_fields_become_spaces():
    event = build_reference_event(title_en="a\x0bb\x07c", location_en="x\ry")
    vevent = one_vevent(build_ics([event]))
    assert not re.search(r"[\x00-\x1f]", str(vevent["SUMMARY"]))
    assert not re.search(r"[\x00-\x1f]", str(vevent["LOCATION"]))
    assert str(vevent["LOCATION"]) == "x y"


# --- AC-12: languages -------------------------------------------------------------------------


def test_ics_calendar_serbian_latin_body_has_no_cyrillic():
    body = build_ics([build_reference_event()], language="sr-latn", calendar_name="ADRB — događaji")
    assert CYRILLIC.findall(body.decode("utf-8")) == []
    vevent = one_vevent(body)
    assert str(vevent["SUMMARY"]) == "Predavanje: Mars"
    assert str(vevent["LOCATION"]) == "Opservatorija, Kalemegdan"
    assert str(vevent["DESCRIPTION"]).startswith("Javno predavanje")


def test_ics_calendar_serbian_cyrillic_summary_and_location():
    vevent = one_vevent(build_ics([build_reference_event()], language="sr"))
    assert str(vevent["SUMMARY"]) == "Предавање: Марс"
    assert str(vevent["LOCATION"]) == "Опсерваторија, Калемегдан"
    assert str(vevent["DESCRIPTION"]).startswith("Јавно предавање")


def test_ics_calendar_english_with_empty_title_falls_back_to_serbian():
    vevent = one_vevent(build_ics([build_reference_event(title_en="")], language="en"))
    assert str(vevent["SUMMARY"]) == "Предавање: Марс"


def test_ics_calendar_cancelled_event_is_marked_in_status_and_summary():
    event = build_reference_event(status="cancelled")
    vevent = one_vevent(build_ics([event], language="en"))
    assert str(vevent["STATUS"]) == "CANCELLED"
    assert str(vevent["SUMMARY"]) == "Cancelled: Lecture: Mars"


def test_ics_calendar_cancelled_event_summary_in_serbian_scripts():
    event = build_reference_event(status="cancelled")
    sr = one_vevent(build_ics([event], language="sr"))
    assert str(sr["SUMMARY"]) == "Отказано: Предавање: Марс"
    latin = one_vevent(build_ics([event], language="sr-latn"))
    assert str(latin["SUMMARY"]) == "Otkazano: Predavanje: Mars"


def test_ics_calendar_sequence_is_taken_from_the_event():
    vevent = one_vevent(build_ics([build_reference_event(sequence=3)]))
    assert int(vevent["SEQUENCE"]) == 3


def test_ics_calendar_unicode_line_separators_cannot_inject_a_second_event():
    title = "Talk BEGIN:VEVENT SUMMARY:x\x85END"
    event = build_reference_event(title_en=title, summary_en="a\x85b\u2028c\u2029d")
    body = build_ics([event])
    text = body.decode("utf-8")
    assert len(Calendar.from_ical(body).walk("VEVENT")) == 1
    assert [x for x in text.split("\r\n") if x.startswith("BEGIN:VEVENT")] == ["BEGIN:VEVENT"]
    assert [x for x in text.splitlines() if x.startswith("BEGIN:VEVENT")] == ["BEGIN:VEVENT"]
    vevent = one_vevent(body)
    assert not re.search("[\u2028\u2029\x85]", str(vevent["SUMMARY"]))
    description = str(vevent["DESCRIPTION"])
    assert not re.search("[\u2028\u2029\x85]", description)
    assert description.startswith("a")
    assert "b" in description
    assert "d" in description
