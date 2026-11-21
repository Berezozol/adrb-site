"""RSS feed of the blog (spec stage-3, decision 13; AC-25). Parsed with xml.etree.

Time is frozen at NOW = 2026-11-20 12:00 Belgrade.
"""

import xml.etree.ElementTree as ET
from datetime import timedelta

import pytest

from tests.blog_factories import make_post
from tests.events_factories import NOW
from tests.html_helpers import CYRILLIC

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
RSS_URL = "/{lang}/blog/rss.xml"


def feed(client, lang="sr"):
    response = client.get(RSS_URL.format(lang=lang))
    assert response.status_code == 200
    return response, ET.fromstring(response.content)  # noqa: S314


def items(root) -> list[ET.Element]:
    return root.findall("./channel/item")


def text(item: ET.Element, tag: str) -> str:
    element = item.find(tag)
    assert element is not None, f"<{tag}> is missing"
    return element.text or ""


def numbered(count: int):
    return [
        make_post(
            title_sr=f"Чланак {n}",
            title_en=f"Article {n}",
            excerpt_sr=f"Анонс {n}",
            excerpt_en=f"Anons {n}",
            published_at=NOW - timedelta(hours=n),
            slug=f"clanak-{n}",
        )
        for n in range(1, count + 1)
    ]


@pytest.mark.parametrize("lang", LANGS)
def test_feed_returns_rss_content_type_and_a_valid_rss_document(client, lang):
    response, root = feed(client, lang)
    assert response["Content-Type"] == "application/rss+xml; charset=utf-8"
    assert root.tag == "rss"
    assert root.find("./channel") is not None


def test_feed_has_at_most_20_items_newest_first(client):
    numbered(21)
    _, root = feed(client, "en")
    assert [text(i, "title") for i in items(root)] == [f"Article {n}" for n in range(1, 21)]


def test_feed_excludes_drafts_and_future_posts(client):
    numbered(2)
    make_post(title_sr="Нацрт", title_en="Draft", status="draft")
    make_post(title_sr="Будући", title_en="Future", published_at=NOW + timedelta(minutes=1))
    _, root = feed(client, "en")
    assert [text(i, "title") for i in items(root)] == ["Article 1", "Article 2"]


def test_feed_without_posts_is_a_valid_empty_channel(client):
    _, root = feed(client)
    assert items(root) == []


@pytest.mark.parametrize("lang", LANGS)
def test_feed_link_and_guid_are_absolute_post_addresses_in_the_url_language(client, lang):
    numbered(1)
    _, root = feed(client, lang)
    (item,) = items(root)
    expected = f"http://testserver/{lang}/blog/clanak-1/"
    assert text(item, "link") == expected
    assert text(item, "guid") == expected


def test_feed_description_is_the_excerpt_text(client):
    numbered(1)
    (item,) = items(feed(client, "sr")[1])
    assert text(item, "description") == "Анонс 1"
    (en_item,) = items(feed(client, "en")[1])
    assert text(en_item, "description") == "Anons 1"


def test_feed_description_without_excerpt_is_plain_text_of_the_body(client):
    make_post(excerpt_sr="", body_sr="<p>Први</p><p>Други &amp; трећи</p>")
    (item,) = items(feed(client)[1])
    assert text(item, "description") == "Први Други & трећи"


def test_feed_item_has_publication_date_of_the_post(client):
    numbered(1)
    (item,) = items(feed(client)[1])
    # RFC 822 date of 2026-11-20 10:00 UTC+1 -> 09:00 GMT; the day and month are fixed.
    assert "20 Nov 2026" in text(item, "pubDate")


def test_feed_title_with_markup_and_ampersand_is_output_as_text(client):
    make_post(title_sr="<b>Марс & Јупитер</b>", title_en="<b>Mars & Jupiter</b>")
    response, root = feed(client)
    (item,) = items(root)
    assert text(item, "title") == "<b>Марс & Јупитер</b>"
    assert b"<b>" not in response.content


def test_feed_control_character_in_title_does_not_break_the_response(client):
    make_post(title_sr="Марс\x0bЈупитер", excerpt_sr="Анонс\x0cтекст")
    response, root = feed(client)
    assert response.status_code == 200
    (item,) = items(root)
    assert "Марс" in text(item, "title")
    assert "Јупитер" in text(item, "title")
    assert "\x0b" not in text(item, "title")
    assert "\x0c" not in text(item, "description")


def test_feed_serbian_latin_has_no_cyrillic_anywhere(client):
    make_post(
        title_sr="Марс & Јупитер",
        excerpt_sr="Кратак анонс",
        author_name_sr="Марко Марковић",
        slug="mars",
    )
    response, root = feed(client, "sr-latn")
    assert CYRILLIC.findall(response.content.decode("utf-8")) == []
    (item,) = items(root)
    assert text(item, "title") == "Mars & Jupiter"
    assert text(item, "description") == "Kratak anons"


def test_feed_serbian_cyrillic_keeps_cyrillic_titles(client):
    numbered(1)
    (item,) = items(feed(client, "sr")[1])
    assert text(item, "title") == "Чланак 1"


def test_feed_english_has_english_titles_and_no_cyrillic_in_items(client):
    numbered(2)
    _, root = feed(client, "en")
    assert [text(i, "title") for i in items(root)] == ["Article 1", "Article 2"]
    for item in items(root):
        assert CYRILLIC.findall(ET.tostring(item, encoding="unicode")) == []


def test_feed_english_falls_back_to_serbian_title_when_translation_is_empty(client):
    make_post(title_sr="Само на српском", title_en="")
    (item,) = items(feed(client, "en")[1])
    assert text(item, "title") == "Само на српском"


def test_feed_contains_posts_of_both_kinds(client):
    make_post(title_sr="Вест", kind="news", published_at=NOW - timedelta(hours=1))
    make_post(title_sr="Блог пост", kind="blog", published_at=NOW - timedelta(hours=2))
    _, root = feed(client)
    assert [text(i, "title") for i in items(root)] == ["Вест", "Блог пост"]
