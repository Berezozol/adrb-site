"""Authorship line under event covers (demo content spec 6.2; AC-33). Clock: 2026-11-20 12:00."""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.events_factories import make_event
from tests.html_helpers import Node, parse
from tests.society_factories import image_bytes

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url", "isolated_media"),
]

SOURCE = "https://commons.wikimedia.org/wiki/File:Y.jpg"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"


def page(client, path: str) -> Node:
    response = client.get(path)
    assert response.status_code == 200, path
    return parse(response.content.decode())


def cover_event(**kwargs):
    defaults = {
        "cover": SimpleUploadedFile("c.png", image_bytes("PNG", (16, 9)), "image/png"),
        "cover_alt_sr": "Обележје",
        "cover_alt_en": "Cover",
        "cover_credit": "Jane Doe",
        "cover_license": "cc-by-4.0",
        "cover_source_url": SOURCE,
    }
    return make_event(**{**defaults, **kwargs})


def test_event_list_card_has_the_short_credit_without_the_source_link(client):
    cover_event()
    credit = page(client, "/sr/dogadjaji/").one("event-card").one("photo-credit")
    assert credit.text.startswith("Фото: Jane Doe")
    assert credit.get("data-license") == "cc-by-4.0"
    hrefs = [a.get("href") for a in credit.find_all(tag="a")]
    assert CC_BY in hrefs and SOURCE not in hrefs


def test_event_detail_has_the_full_credit_under_the_cover(client):
    event = cover_event()
    credit = page(client, f"/sr/dogadjaji/{event.slug}/").one("event-cover").one("photo-credit")
    assert credit.text.startswith("Фото: Jane Doe")
    assert credit.get("data-license") == "cc-by-4.0"
    by_text = {a.text: a.get("href") for a in credit.find_all(tag="a")}
    assert by_text["CC BY 4.0"] == CC_BY
    assert by_text["извор"] == SOURCE


def test_event_detail_credit_in_english(client):
    event = cover_event()
    credit = page(client, f"/en/dogadjaji/{event.slug}/").one("event-cover").one("photo-credit")
    assert credit.text.startswith("Photo: Jane Doe")


def test_event_without_a_cover_has_no_credit_on_both_pages(client):
    event = make_event()
    assert page(client, "/sr/dogadjaji/").find_all("photo-credit") == []
    assert page(client, f"/sr/dogadjaji/{event.slug}/").find_all("photo-credit") == []
