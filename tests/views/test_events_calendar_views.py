"""The .ics of one event and the calendar subscription (spec stage-3, 6.4; AC-22).

Time is frozen at NOW = 2026-11-20 12:00 Belgrade (11:00Z).
"""

from datetime import UTC, datetime, timedelta

import pytest
from icalendar import Calendar

from tests.events_factories import NOW, REFERENCE_SLUG, bg, make_event, make_reference_event
from tests.html_helpers import CYRILLIC

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
SUMMARY = {"sr": "Предавање: Марс", "sr-latn": "Predavanje: Mars", "en": "Lecture: Mars"}
CALNAME = {"sr": "АДРБ — догађаји", "sr-latn": "ADRB — događaji", "en": "ADRB events"}


def ics_url(lang: str, slug: str = REFERENCE_SLUG) -> str:
    return f"/{lang}/dogadjaji/{slug}.ics"


def parse_ics(response) -> Calendar:
    return Calendar.from_ical(response.content)


# --- one event --------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_event_ics_returns_attachment_with_calendar_headers(client, lang):
    make_reference_event()
    response = client.get(ics_url(lang))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == f'attachment; filename="{REFERENCE_SLUG}.ics"'


@pytest.mark.parametrize("lang", LANGS)
def test_event_ics_body_has_one_event_with_summary_in_the_url_language(client, lang):
    make_reference_event()
    calendar = parse_ics(client.get(ics_url(lang)))
    (vevent,) = calendar.walk("VEVENT")
    assert str(vevent["SUMMARY"]) == SUMMARY[lang]
    assert vevent["DTSTART"].dt == datetime(2027, 3, 28, 17, 0, tzinfo=UTC)
    assert vevent["DTEND"].dt == datetime(2027, 3, 28, 19, 0, tzinfo=UTC)
    assert str(vevent["URL"]) == f"http://testserver/{lang}/dogadjaji/{REFERENCE_SLUG}/"
    assert str(calendar["METHOD"]) == "PUBLISH"


def test_event_ics_serbian_latin_body_has_no_cyrillic(client):
    make_reference_event()
    body = client.get(ics_url("sr-latn")).content.decode("utf-8")
    assert CYRILLIC.findall(body) == []
    assert "Opservatorija, Kalemegdan" in body.replace("\\", "")


def test_event_ics_uid_is_the_event_uid_at_adrb_org(client):
    event = make_reference_event()
    (vevent,) = parse_ics(client.get(ics_url("sr"))).walk("VEVENT")
    assert str(vevent["UID"]) == f"{event.uid}@adrb.org"


def test_event_ics_draft_returns_404(client):
    make_reference_event(status="draft")
    assert client.get(ics_url("sr")).status_code == 404


def test_event_ics_unknown_slug_returns_404(client):
    make_reference_event()
    assert client.get(ics_url("sr", "nema-takvog")).status_code == 404


def test_event_ics_cancelled_event_is_still_served_with_cancelled_status(client):
    make_reference_event(status="cancelled")
    response = client.get(ics_url("en"))
    assert response.status_code == 200
    (vevent,) = parse_ics(response).walk("VEVENT")
    assert str(vevent["STATUS"]) == "CANCELLED"
    assert str(vevent["SUMMARY"]) == "Cancelled: Lecture: Mars"


def test_event_ics_cancelled_event_summary_in_serbian(client):
    make_reference_event(status="cancelled")
    (vevent,) = parse_ics(client.get(ics_url("sr"))).walk("VEVENT")
    assert str(vevent["SUMMARY"]) == "Отказано: Предавање: Марс"


def test_event_ics_past_event_is_still_served(client):
    make_reference_event(starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21))
    response = client.get(ics_url("en"))
    assert response.status_code == 200
    (vevent,) = parse_ics(response).walk("VEVENT")
    assert vevent["DTSTART"].dt == datetime(2026, 11, 1, 18, 0, tzinfo=UTC)


def test_event_ics_dtstamp_is_now_and_last_modified_is_updated_at(client):
    event = make_reference_event()
    (vevent,) = parse_ics(client.get(ics_url("en"))).walk("VEVENT")
    assert vevent["DTSTAMP"].dt == datetime(2026, 11, 20, 11, 0, tzinfo=UTC)
    assert vevent["LAST-MODIFIED"].dt == event.updated_at


def test_event_ics_one_event_calendar_has_no_subscription_properties(client):
    make_reference_event()
    calendar = parse_ics(client.get(ics_url("sr")))
    assert "X-WR-CALNAME" not in calendar


def test_event_ics_url_has_no_trailing_slash_and_slash_form_is_the_card(client):
    make_reference_event()
    card = client.get(f"/sr/dogadjaji/{REFERENCE_SLUG}/")
    assert card.status_code == 200
    assert card["Content-Type"].startswith("text/html")


# --- subscription -----------------------------------------------------------------------------


@pytest.fixture
def window_events():
    """Events around the 365-day window; the border of the window is NOW - 365 days."""
    border = NOW - timedelta(days=365)
    return {
        "upcoming": make_event(
            title_sr="Предстојећи",
            title_en="Upcoming",
            starts_at=bg(2026, 12, 5, 19),
            ends_at=bg(2026, 12, 5, 21),
        ),
        "cancelled": make_event(
            title_sr="Отказани",
            title_en="Called off",
            status="cancelled",
            starts_at=bg(2026, 12, 6, 19),
            ends_at=bg(2026, 12, 6, 21),
        ),
        "recent-past": make_event(
            title_sr="Недавни",
            title_en="Recent",
            starts_at=NOW - timedelta(days=10),
            ends_at=NOW - timedelta(days=10) + timedelta(hours=2),
        ),
        "at-border": make_event(
            title_sr="На граници",
            title_en="At the border",
            starts_at=border,
            ends_at=border + timedelta(hours=2),
        ),
        "too-old": make_event(
            title_sr="Стари",
            title_en="Too old",
            starts_at=NOW - timedelta(days=366),
            ends_at=NOW - timedelta(days=366) + timedelta(hours=2),
        ),
        "draft": make_event(
            title_sr="Нацрт",
            title_en="Draft",
            status="draft",
            starts_at=bg(2026, 12, 7, 19),
            ends_at=bg(2026, 12, 7, 21),
        ),
    }


def summaries(calendar: Calendar) -> set[str]:
    return {str(v["SUMMARY"]) for v in calendar.walk("VEVENT")}


@pytest.mark.parametrize("lang", LANGS)
def test_subscription_returns_attachment_named_adrb_events(client, lang):
    response = client.get(f"/{lang}/dogadjaji.ics")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="adrb-events.ics"'


@pytest.mark.parametrize("lang", LANGS)
def test_subscription_has_calendar_name_and_belgrade_timezone(client, lang):
    calendar = parse_ics(client.get(f"/{lang}/dogadjaji.ics"))
    assert str(calendar["X-WR-CALNAME"]) == CALNAME[lang]
    assert str(calendar["X-WR-TIMEZONE"]) == "Europe/Belgrade"
    assert str(calendar["METHOD"]) == "PUBLISH"


def test_subscription_without_events_is_a_valid_empty_calendar(client):
    calendar = parse_ics(client.get("/en/dogadjaji.ics"))
    assert calendar.walk("VEVENT") == []


def test_subscription_contains_published_and_cancelled_events_of_the_last_365_days_and_future(
    client, window_events
):
    calendar = parse_ics(client.get("/en/dogadjaji.ics"))
    assert summaries(calendar) == {
        "Upcoming",
        "Cancelled: Called off",
        "Recent",
        "At the border",
    }


def test_subscription_excludes_event_older_than_365_days_and_drafts(client, window_events):
    body = client.get("/en/dogadjaji.ics").content.decode()
    assert "Too old" not in body
    assert "Draft" not in body


def test_subscription_cancelled_event_has_cancelled_status(client, window_events):
    vevents = parse_ics(client.get("/en/dogadjaji.ics")).walk("VEVENT")
    statuses = {str(v["SUMMARY"]): str(v["STATUS"]) for v in vevents}
    assert statuses["Cancelled: Called off"] == "CANCELLED"
    assert statuses["Upcoming"] == "CONFIRMED"


def test_subscription_events_have_distinct_uids_and_absolute_urls(client, window_events):
    vevents = parse_ics(client.get("/sr/dogadjaji.ics")).walk("VEVENT")
    uids = [str(v["UID"]) for v in vevents]
    assert len(uids) == len(set(uids)) == 4
    for vevent in vevents:
        assert str(vevent["URL"]).startswith("http://testserver/sr/dogadjaji/")


def test_subscription_serbian_latin_body_has_no_cyrillic(client, window_events):
    body = client.get("/sr-latn/dogadjaji.ics").content.decode("utf-8")
    assert CYRILLIC.findall(body) == []
    assert "SUMMARY:Predstojeći" in body


def test_subscription_is_not_the_event_slug_route(client):
    # "dogadjaji.ics" has a dot, so it never collides with an event slug.
    make_event(slug="kalendar")
    response = client.get("/sr/dogadjaji.ics")
    assert response["Content-Disposition"] == 'attachment; filename="adrb-events.ics"'
