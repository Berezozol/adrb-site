"""Scenario 2: a visitor opens an event, downloads the .ics and sees the Google Calendar link."""

import re

from icalendar import Calendar
from playwright.sync_api import expect

from pages.events_pages import (
    GOOGLE_CALENDAR_PREFIX,
    EventDetailPage,
    HomeFeedsPage,
    ics_utc,
)


def _only_vevent(ics_text: str):
    calendar = Calendar.from_ical(ics_text)
    events = [component for component in calendar.walk() if component.name == "VEVENT"]
    assert len(events) == 1
    return events[0]


def test_visitor_reaches_the_event_from_the_home_page(page, lecture_event):
    home = HomeFeedsPage(page).open("sr")
    expect(home.events).to_contain_text(lecture_event.title_sr)

    home.open_event(lecture_event.title_sr)

    event_page = EventDetailPage(page, lecture_event.slug)
    expect(page).to_have_url(re.compile(rf"/sr/dogadjaji/{lecture_event.slug}/$"))
    expect(event_page.root).to_be_visible()
    expect(event_page.heading).to_have_text(lecture_event.title_sr)


def test_google_calendar_link_carries_the_event_interval(page, lecture_event):
    event_page = EventDetailPage(page, lecture_event.slug).open("sr")

    expect(event_page.google_link).to_be_visible()
    assert event_page.google_href().startswith(GOOGLE_CALENDAR_PREFIX)
    query = event_page.google_query()
    assert query["dates"] == lecture_event.dates_param
    assert query["text"] == lecture_event.title_sr
    assert query["ctz"] == "Europe/Belgrade"
    assert "Калемегдан" in query["location"]


def test_ics_download_in_serbian(page, lecture_event):
    event_page = EventDetailPage(page, lecture_event.slug).open("sr")

    filename, content = event_page.download_ics()

    assert filename == f"{lecture_event.slug}.ics"
    assert content.startswith("BEGIN:VCALENDAR")
    vevent = _only_vevent(content)
    assert str(vevent["SUMMARY"]) == "Предавање: Марс"
    assert f"DTSTART:{ics_utc(lecture_event.start)}" in content
    assert f"DTEND:{ics_utc(lecture_event.end)}" in content
    assert vevent["DTSTART"].dt == lecture_event.start


def test_ics_download_in_english(page, lecture_event):
    event_page = EventDetailPage(page, lecture_event.slug).open("en")

    expect(event_page.google_link).to_be_visible()
    assert event_page.google_query()["text"] == lecture_event.title_en

    filename, content = event_page.download_ics()

    assert filename == f"{lecture_event.slug}.ics"
    assert str(_only_vevent(content)["SUMMARY"]) == "Lecture: Mars"
    assert f"DTSTART:{ics_utc(lecture_event.start)}" in content
