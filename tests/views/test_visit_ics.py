"""F16 (AC-32, AC-33): the calendar file of the nearest observing evening, `society:visit_ics`.

Spec 2026-12-14. The observatory is open on Fridays and Saturdays from 20:00; Monday 2026-12-14
12:00 Belgrade -> the nearest evening is Friday 2026-12-18 (20:00 Belgrade = 19:00Z in winter).
"""

from __future__ import annotations

from datetime import UTC, datetime, time

import pytest
import time_machine
from django.urls import reverse
from django.utils import translation
from icalendar import Calendar

from apps.core.models import SiteSettings
from tests.html_helpers import CYRILLIC
from tests.sky_factories import make_observatory_hours
from tests.society_factories import make_hours

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_site_url"),
]

MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
NOTE_SR = "Само уз ведро време"
NOTE_EN = "Only in clear weather"


def get(client, path: str, at: datetime = MON):
    with time_machine.travel(at, tick=False):
        return client.get(path)


def vevent(response):
    (event,) = Calendar.from_ical(response.content).walk("VEVENT")
    return event


@pytest.fixture
def hours():
    return make_observatory_hours()


def test_visit_ics_url_is_posmatranje_ics_under_the_language_prefix():
    for lang in ("sr", "sr-latn", "en"):
        with translation.override(lang):
            assert reverse("society:visit_ics") == f"/{lang}/posmatranje.ics"


def test_visit_ics_is_an_attachment_named_after_the_evening(client, hours):
    response = get(client, "/sr/posmatranje.ics")
    assert response.status_code == 200
    assert response["Content-Type"] == "text/calendar; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="posmatranje-2026-12-18.ics"'


def test_visit_ics_has_one_event_with_the_times_of_the_evening_in_utc(client, hours):
    calendar = Calendar.from_ical(get(client, "/sr/posmatranje.ics").content)
    (event,) = calendar.walk("VEVENT")
    assert event["DTSTART"].dt == datetime(2026, 12, 18, 19, 0, tzinfo=UTC)
    # no closing time: the opening plus the default window of three hours
    assert event["DTEND"].dt == datetime(2026, 12, 18, 22, 0, tzinfo=UTC)
    assert str(event["UID"]) == "observing-20261218@adrb.org"


def test_visit_ics_with_a_closing_time_ends_at_the_closing(client):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(21, 30))
    event = vevent(get(client, "/sr/posmatranje.ics"))
    assert event["DTSTART"].dt == datetime(2026, 12, 18, 19, 0, tzinfo=UTC)
    assert event["DTEND"].dt == datetime(2026, 12, 18, 20, 30, tzinfo=UTC)


def test_visit_ics_in_serbian_has_the_summary_location_and_description(client):
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=None, note_sr=NOTE_SR)
    event = vevent(get(client, "/sr/posmatranje.ics"))
    assert str(event["SUMMARY"]) == "Јавно посматрање у опсерваторији"
    assert str(event["LOCATION"]) == SiteSettings.load().address_sr
    description = str(event["DESCRIPTION"])
    assert NOTE_SR in description
    assert "http://testserver/sr/" in description


def test_visit_ics_in_english_has_english_texts(client):
    make_hours(
        weekdays=[5, 6], opens_at=time(20, 0), closes_at=None, note_sr=NOTE_SR, note_en=NOTE_EN
    )
    event = vevent(get(client, "/en/posmatranje.ics"))
    assert str(event["SUMMARY"]) == "Public observing at the observatory"
    assert str(event["LOCATION"]) == "Gornji Grad 16, Kalemegdan, Belgrade"
    description = str(event["DESCRIPTION"])
    assert NOTE_EN in description
    assert NOTE_SR not in description
    assert "http://testserver/en/" in description
    assert str(event["UID"]) == "observing-20261218@adrb.org"


def test_visit_ics_in_latin_script_has_no_cyrillic(client):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, note_sr=NOTE_SR)
    body = get(client, "/sr-latn/posmatranje.ics").content.decode("utf-8")
    assert CYRILLIC.findall(body) == []
    assert "Javno posmatranje u opservatoriji" in body.replace("\\", "")


def test_visit_ics_is_a_published_calendar_not_an_invitation(client, hours):
    calendar = Calendar.from_ical(get(client, "/sr/posmatranje.ics").content)
    assert str(calendar["METHOD"]) == "PUBLISH"


@pytest.mark.parametrize(
    ("moment", "expected"),
    [
        (datetime(2026, 12, 18, 11, 0, tzinfo=UTC), "2026-12-18"),  # Friday noon: tonight
        (datetime(2026, 12, 18, 21, 59, tzinfo=UTC), "2026-12-18"),  # 22:59, window ends at 23:00
        (datetime(2026, 12, 18, 22, 0, tzinfo=UTC), "2026-12-19"),  # 23:00: Saturday next
        (datetime(2026, 12, 19, 22, 30, tzinfo=UTC), "2026-12-25"),  # Saturday 23:30: Friday after
    ],
    ids=["friday-noon", "one-minute-before-the-end", "window-ended", "after-saturday"],
)
def test_visit_ics_follows_the_nearest_evening(client, hours, moment, expected):
    response = get(client, "/sr/posmatranje.ics", moment)
    assert response["Content-Disposition"] == f'attachment; filename="posmatranje-{expected}.ics"'
    day = expected.replace("-", "")
    assert str(vevent(response)["UID"]) == f"observing-{day}@adrb.org"


def test_visit_ics_uid_is_stable_for_the_same_evening(client, hours):
    first = vevent(get(client, "/sr/posmatranje.ics", MON))
    later = vevent(get(client, "/sr/posmatranje.ics", datetime(2026, 12, 16, 9, 0, tzinfo=UTC)))
    assert str(first["UID"]) == str(later["UID"])  # adding it twice updates, not duplicates


# --- AC-33: nothing to give ----------------------------------------------------------------


def test_visit_ics_without_observatory_hours_is_404(client):
    assert get(client, "/sr/posmatranje.ics").status_code == 404


def test_visit_ics_with_planetarium_hours_only_is_404(client):
    make_hours(venue="planetarium", weekdays=[6], opens_at=time(19, 0), closes_at=None)
    assert get(client, "/sr/posmatranje.ics").status_code == 404


def test_visit_ics_404_in_every_language(client):
    for lang in ("sr", "sr-latn", "en"):
        assert get(client, f"/{lang}/posmatranje.ics").status_code == 404
