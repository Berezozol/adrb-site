"""The demo content shows up on the public pages (stage R2, AC-10).

Main content and demo are loaded as on the demo site; the clock is Wednesday 2026-12-02 12:00
Belgrade, so every demo event is still ahead and every main-content event is already past.
Expected titles are read from `content/demo/*.json`, the order is computed from their dates.
"""

import html
import json
import re
from datetime import datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.conf import settings
from django.core.management import call_command

from apps.core.transliteration import cyr_to_lat
from tests.html_helpers import parse

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

DEMO_DIR = settings.BASE_DIR / "content" / "demo"
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=ZoneInfo("Europe/Belgrade"))
LANGS = ["sr", "sr-latn", "en"]


def _objects(name: str, model: str) -> list[dict]:
    path = DEMO_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing: content-editor has not delivered it"
    return [o for o in json.loads(path.read_text(encoding="utf-8")) if o["model"] == model]


def _title(obj: dict, lang: str, field: str = "title") -> str:
    if lang == "en":
        return obj["fields"][f"{field}_en"]
    text = obj["fields"][f"{field}_sr"]
    return cyr_to_lat(text) if lang == "sr-latn" else text


def _events_by_date() -> list[dict]:
    return sorted(_objects("events", "events.event"), key=lambda o: o["fields"]["starts_at"])


def _posts_newest_first() -> list[dict]:
    return sorted(
        _objects("blog", "blog.post"), key=lambda o: o["fields"]["published_at"], reverse=True
    )


@pytest.fixture(autouse=True)
def demo_site():
    with time_machine.travel(NOW, tick=False):
        call_command("load_content", stdout=StringIO())
        call_command("load_content", "--demo", stdout=StringIO())
        yield


def _page(client, path: str):
    response = client.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code}"
    return parse(response.content.decode())


def _card_titles(cards) -> list[str]:
    return [c.find_all(tag="h3")[0].text.strip() for c in cards]


@pytest.mark.parametrize("lang", LANGS)
def test_home_shows_the_three_nearest_demo_events_in_date_order(client, lang):
    root = _page(client, f"/{lang}/")
    block = root.one("home-events")
    assert root.find_all("home-events-empty") == []
    cards = block.find_all("event-card")
    expected = [_title(o, lang) for o in _events_by_date()[:3]]
    assert len(cards) == 3
    for card, title in zip(cards, expected, strict=True):
        assert title in card.text
    later = _title(_events_by_date()[3], lang)
    assert later not in block.text


def test_home_demo_event_cards_carry_the_example_mark_in_serbian_and_english(client):
    sr = _page(client, "/sr/").one("home-events")
    en = _page(client, "/en/").one("home-events")
    assert sr.text.count("(пример)") == 3
    assert en.text.count("(example)") == 3


@pytest.mark.parametrize("lang", LANGS)
def test_events_list_shows_all_six_demo_events_in_date_order(client, lang):
    root = _page(client, f"/{lang}/dogadjaji/")
    cards = root.find_all("event-card")
    expected = [_title(o, lang) for o in _events_by_date()]
    assert len(cards) == 6
    for card, title in zip(cards, expected, strict=True):
        assert title in card.text


def test_event_detail_of_a_demo_event_shows_the_note_in_the_summary(client):
    first = _events_by_date()[0]
    root = _page(client, f"/sr/dogadjaji/{first['fields']['slug']}/")
    assert _title(first, "sr") in root.text
    assert "Пример за демонстрацију сајта" in root.text


def test_schedule_lists_the_demo_meetings_with_their_example_mark(client):
    meetings = _objects("schedule", "society.meeting")
    root = _page(client, "/sr/raspored/")
    assert root.find_all("meetings-empty") == []
    items = root.find_all("meeting-item")
    assert len(items) == len(meetings) >= 2
    names = [i.find_all(tag="h3")[0].text.strip() for i in items]
    assert names == [
        m["fields"]["name_sr"] for m in sorted(meetings, key=lambda m: m["fields"]["order"])
    ]
    for item in items:
        assert "(пример, није потврђено)" in item.text


def test_schedule_in_english_shows_the_english_meeting_names(client):
    root = _page(client, "/en/raspored/")
    names = {i.find_all(tag="h3")[0].text.strip() for i in root.find_all("meeting-item")}
    assert names == {m["fields"]["name_en"] for m in _objects("schedule", "society.meeting")}


@pytest.mark.parametrize("lang", LANGS)
def test_blog_list_shows_the_four_demo_posts_newest_first(client, lang):
    root = _page(client, f"/{lang}/blog/")
    cards = root.find_all("post-card")
    posts = _posts_newest_first()
    assert len(cards) >= 4
    shown = [c for c in cards if any(_title(p, lang) in c.text for p in posts)]
    assert len(shown) == 4
    for card, post in zip(shown, posts, strict=True):
        assert _title(post, lang) in card.text


def test_blog_list_links_every_demo_tag(client):
    root = _page(client, "/sr/blog/")
    links = {a.text.strip() for a in root.one("tag-list").find_all("tag-link")}
    for tag in _objects("blog", "blog.tag"):
        assert tag["fields"]["name_sr"] in links


@pytest.mark.parametrize("lang", LANGS)
def test_tag_page_lists_exactly_the_posts_of_that_tag(client, lang):
    tags = _objects("blog", "blog.tag")
    assert len(tags) == 4
    for tag in tags:
        root = _page(client, f"/{lang}/blog/tag/{tag['fields']['slug']}/")
        assert root.find_all("posts-empty") == []
        expected = [
            _title(p, lang) for p in _posts_newest_first() if tag["pk"] in p["fields"]["tags"]
        ]
        assert expected, f"demo tag {tag['fields']['slug']} has no post"
        cards = root.find_all("post-card")
        assert len(cards) == len(expected)
        for card, title in zip(cards, expected, strict=True):
            assert title in card.text
        assert _title(tag, lang, "name") in root.text


def test_post_page_of_a_demo_post_shows_title_and_body(client):
    post = _posts_newest_first()[0]
    root = _page(client, f"/sr/blog/{post['fields']['slug']}/")
    assert post["fields"]["title_sr"] in root.text
    # The body is HTML in the fixture; compare its plain text with the rendered body block.
    plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", post["fields"]["body_sr"])))
    plain = plain.strip()
    assert len(plain) > 100
    body = root.one("post-body").text
    assert plain[:60] in body  # the example note opens every demo post
    middle = len(plain) // 2
    assert plain[middle : middle + 40] in body
