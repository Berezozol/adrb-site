"""HTTP contract of the three calendar views: safe methods only, cacheable for 15 minutes.

`society:visit_ics`, `events:event_ics` and `events:calendar` answer GET and HEAD (200) and
refuse everything else with 405; GET carries `Cache-Control: public, max-age=900`.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
import time_machine

from tests.events_factories import make_event
from tests.sky_factories import make_observatory_hours

pytestmark = [pytest.mark.views, pytest.mark.django_db]

MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
EVENT_SLUG = "calendar-http-lecture"

URLS = {
    "visit": "/sr/posmatranje.ics",
    "event": f"/sr/dogadjaji/{EVENT_SLUG}.ics",
    "feed": "/sr/dogadjaji.ics",
}


@pytest.fixture(autouse=True)
def data():
    make_observatory_hours()  # the nearest observing evening exists: Friday 2026-12-18
    make_event(slug=EVENT_SLUG)


def call(client, method: str, url: str):
    with time_machine.travel(MON, tick=False):
        return getattr(client, method)(url)


@pytest.mark.parametrize("url", URLS.values(), ids=list(URLS))
def test_calendar_get_is_ok_and_cacheable_for_fifteen_minutes(client, url):
    response = call(client, "get", url)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/calendar")
    assert response.content.startswith(b"BEGIN:VCALENDAR")
    cache = {part.strip() for part in response["Cache-Control"].split(",")}
    assert cache == {"public", "max-age=900"}


@pytest.mark.parametrize("url", URLS.values(), ids=list(URLS))
def test_calendar_head_is_ok_without_a_body(client, url):
    response = call(client, "head", url)
    assert response.status_code == 200
    assert response.content == b""
    assert response["Content-Type"].startswith("text/calendar")


@pytest.mark.parametrize("method", ["put", "delete", "post"])
@pytest.mark.parametrize("url", URLS.values(), ids=list(URLS))
def test_calendar_unsafe_methods_are_refused_with_405(client, url, method):
    response = call(client, method, url)
    assert response.status_code == 405
    allowed = {m.strip() for m in response["Allow"].split(",")}
    assert allowed == {"GET", "HEAD"}
