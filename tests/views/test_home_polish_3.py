"""Small home-page fixes of 2026-12-15 (docs/proposals/2026-12-15-home-polish-3.md).

Covers AC-2, AC-3 and AC-7.

Time is frozen at Monday 2026-12-14 12:00 Belgrade; the observatory is open on Fridays and
Saturdays from 20:00 without a closing time.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, time

import pytest
import time_machine

from tests.html_helpers import Node, find_by_id, href_of, parse
from tests.mars_factories import make_m1
from tests.sky_factories import make_cover, make_observatory_hours
from tests.society_factories import make_hours

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "no_site_url", "forecast_mock", "isolated_media", "mars_public_url_unset"
    ),
]

MON = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)  # Monday 12:00 Belgrade
LANGS = ["sr", "sr-latn", "en"]
DETAILS = {"sr": "Детаљи снимка", "sr-latn": "Detalji snimka", "en": "Photo details"}


def fetch(client, path: str, at: datetime = MON) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


# --- AC-2: the link of a Mars frame does not name the Mars API ----------------------------------


@pytest.mark.parametrize("path", ["/{lang}/", "/{lang}/mars/"], ids=["home", "mars-page"])
@pytest.mark.parametrize("lang", LANGS)
def test_mars_photo_link_says_photo_details_and_not_mars_api(client, path, lang):
    make_m1()
    root = fetch(client, path.format(lang=lang))
    links = root.find_all("mars-photo-link")
    assert links
    for link in links:
        assert link.text == DETAILS[lang]
        assert "Mars API" not in link.text
        assert (link.get("href") or "").startswith("https://mars-api.test/photos/")


@pytest.mark.parametrize("path", ["/{lang}/", "/{lang}/mars/"], ids=["home", "mars-page"])
def test_mars_photo_keeps_the_link_and_the_credit_on_every_frame(client, path):
    make_m1()
    root = fetch(client, path.format(lang="sr"))
    photos = root.find_all("mars-photo")
    assert photos
    for photo in photos:
        api_id = photo.get("data-api-id")
        assert href_of(photo.one("mars-photo-link")) == f"https://mars-api.test/photos/{api_id}"
        assert photo.one("mars-photo-credit").text.startswith("Аутор снимка:")


def test_home_mars_strip_has_no_mars_api_text_at_all(client):
    make_m1()
    strip = find_by_id(fetch(client, "/en/"), "main").one("mars-strip")
    assert "Mars API" not in strip.text


# --- AC-3: the footer separates the hours and the note with a full stop -------------------------


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("sr", "од 19:00. Пројекција траје око сат времена."),
        ("en", "from 19:00. The projection lasts about an hour."),
    ],
)
def test_footer_hours_separate_the_time_and_the_note_with_a_full_stop(client, lang, expected):
    make_observatory_hours()
    make_hours(
        venue="planetarium",
        weekdays=[6],
        opens_at=time(19, 0),
        closes_at=None,
        note_sr="Пројекција траје око сат времена.",
        note_en="The projection lasts about an hour.",
    )
    summary = fetch(client, f"/{lang}/").one("site-footer").one("opening-hours-summary")
    (row,) = [li for li in summary.descendants() if li.tag == "li" and "19:00" in li.text]
    assert expected in row.text
    assert not re.search(r"19:00\s+(Пројекција|The projection)", row.text)  # no bare space


def test_footer_hours_without_a_note_end_without_a_stray_full_stop(client):
    make_hours(weekdays=[5, 6], opens_at=time(20, 0), closes_at=time(22, 0), note_sr="", note_en="")
    summary = fetch(client, "/sr/").one("site-footer").one("opening-hours-summary")
    assert "20:00–22:00" in summary.text
    assert not summary.text.rstrip().endswith(".")


# --- AC-7: empty forecast cache, the evening is waiting -> the answer card has the "arrives" line


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_answer_card_with_an_empty_cache_shows_the_verdict_line(client, lang):
    make_observatory_hours()
    root = fetch(client, f"/{lang}/")
    main = find_by_id(root, "main")
    assert main.find_all("forecast-empty")
    assert main.find_all("forecast-pending") == []
    line = root.one("visit-answer").one("visit-verdict")
    assert line.text.strip()
    assert {"sr": "стиже", "en": "arrives"}[lang] in line.text


def test_answer_card_with_a_pending_forecast_below_has_no_verdict_line(client):
    """The sentence is said once: in the forecast block, not in the answer card."""
    make_observatory_hours()
    make_cover([datetime(2026, 12, n).date() for n in (14, 15, 16)], now=MON)
    root = fetch(client, "/sr/")
    assert root.one("forecast-verdict").one("forecast-pending")
    assert root.find_all("visit-verdict") == []
