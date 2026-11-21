"""Blog pages through the Django test client: list, tag page, post (spec stage-3, 6.3.1, 6.6,
6.7; AC-23, AC-24). Time is frozen at NOW = 2026-11-20 12:00 Belgrade.
"""

import re
from datetime import UTC, datetime, timedelta

import pytest

from apps.blog.models import Post
from tests.blog_factories import make_post, make_tag
from tests.events_factories import NOW, attach_cover
from tests.html_helpers import href_of, parse

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
WORD = {"sr": "Чланак", "sr-latn": "Članak", "en": "Article"}
LIST_URL = "/{lang}/blog/"
TAG_URL = "/{lang}/blog/tag/{slug}/"
POST_URL = "/{lang}/blog/{slug}/"

DIRTY = '<p><strong>x</strong></p><script>alert(1)</script><a href="javascript:alert(1)">y</a>'


def fetch(client, path: str, status: int = 200):
    response = client.get(path)
    assert response.status_code == status, f"{path}: {response.status_code}"
    return response


def page(client, path: str):
    return parse(fetch(client, path).content.decode())


def post_cards(root):
    return root.find_all("post-card")


def numbers_in(lang: str, found) -> list[int]:
    result = []
    for card in found:
        match = re.search(rf"{WORD[lang]} (\d+)", card.text)
        assert match, f"no numbered title in card: {card.text!r}"
        result.append(int(match.group(1)))
    return result


def numbered_posts(count: int, **kwargs) -> list[Post]:
    """Posts "Чланак 1" (newest, one day ago) ... "Чланак <count>"."""
    return [
        make_post(
            title_sr=f"Чланак {n}",
            title_en=f"Article {n}",
            published_at=NOW - timedelta(days=n),
            **kwargs,
        )
        for n in range(1, count + 1)
    ]


# --- AC-23: list ------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_list_returns_200_with_root_testid_and_single_h1(client, lang):
    root = page(client, LIST_URL.format(lang=lang))
    assert len(root.find_all("page-blog")) == 1
    assert len(root.find_all(tag="h1")) == 1


@pytest.mark.parametrize("lang", LANGS)
def test_list_shows_visible_posts_newest_first_without_drafts_and_future_posts(client, lang):
    numbered_posts(3)
    make_post(title_sr="Чланак 8", status="draft", published_at=NOW - timedelta(days=1))
    make_post(title_sr="Чланак 9", published_at=NOW + timedelta(minutes=1))
    assert numbers_in(lang, post_cards(page(client, LIST_URL.format(lang=lang)))) == [1, 2, 3]


def test_list_post_published_exactly_now_is_visible_and_one_minute_later_is_not(client):
    make_post(title_sr="Чланак 1", published_at=NOW)
    make_post(title_sr="Чланак 2", published_at=NOW + timedelta(minutes=1))
    assert numbers_in("sr", post_cards(page(client, LIST_URL.format(lang="sr")))) == [1]


def test_list_first_page_has_10_cards_and_second_page_the_eleventh(client):
    numbered_posts(11)
    first = page(client, LIST_URL.format(lang="sr"))
    second = page(client, LIST_URL.format(lang="sr") + "?page=2")
    assert numbers_in("sr", post_cards(first)) == list(range(1, 11))
    assert numbers_in("sr", post_cards(second)) == [11]


def test_list_pagination_links_point_to_neighbour_pages(client):
    numbered_posts(11)
    first = page(client, LIST_URL.format(lang="en"))
    second = page(client, LIST_URL.format(lang="en") + "?page=2")
    assert "page=2" in href_of(first.one("page-next"))
    assert first.find_all("page-prev") == []
    assert second.find_all("page-next") == []
    assert second.find_all("page-prev")


@pytest.mark.parametrize("query", ["?page=3", "?page=0", "?page=abc", "?page=-1"])
def test_list_page_out_of_range_or_not_a_number_returns_404(client, query):
    numbered_posts(11)
    fetch(client, LIST_URL.format(lang="sr") + query, status=404)


def test_list_card_of_news_shows_kind_label_date_and_excerpt_in_english(client):
    make_post(
        title_sr="Чланак 1",
        kind="news",
        excerpt_sr="Кратак опис",
        excerpt_en="Short anons",
        published_at=NOW,
    )
    (card,) = post_cards(page(client, LIST_URL.format(lang="en")))
    assert card.get("data-kind") == "news"
    assert "News" in card.text
    assert card.one("post-date").text == "20 November 2026"
    assert "Short anons" in card.text


def test_list_card_of_news_shows_kind_label_date_and_excerpt_in_serbian(client):
    make_post(title_sr="Чланак 1", kind="news", excerpt_sr="Кратак опис", published_at=NOW)
    (card,) = post_cards(page(client, LIST_URL.format(lang="sr")))
    assert "Вест" in card.text
    assert card.one("post-date").text == "20. новембар 2026"
    assert "Кратак опис" in card.text


def test_list_card_of_blog_post_has_blog_kind_label(client):
    make_post(title_sr="Чланак 1", kind="blog")
    (card,) = post_cards(page(client, LIST_URL.format(lang="sr")))
    assert card.get("data-kind") == "blog"
    assert "Блог" in card.text
    assert "Вест" not in card.text


def test_list_card_without_excerpt_shows_truncated_body_text_without_markup(client):
    make_post(title_sr="Чланак 1", excerpt_sr="", body_sr=f"<p>{'а' * 250}</p>")
    (card,) = post_cards(page(client, LIST_URL.format(lang="sr")))
    assert "а" * 199 + "…" in card.text
    assert "а" * 200 not in card.text
    assert "<p>" not in card.text


def test_list_card_date_is_the_local_belgrade_date(client):
    # 23:30Z on 19 November is already 00:30 on 20 November in Belgrade.
    make_post(title_sr="Чланак 1", published_at=datetime(2026, 11, 19, 23, 30, tzinfo=UTC))
    (card,) = post_cards(page(client, LIST_URL.format(lang="sr")))
    assert card.one("post-date").text == "20. новембар 2026"


def test_list_card_links_to_the_post(client):
    post = make_post(title_sr="Чланак 1", slug="prvi-clanak")
    (card,) = post_cards(page(client, LIST_URL.format(lang="sr")))
    hrefs = [
        (n.get("href") or "").removeprefix("http://testserver") for n in card.find_all(tag="a")
    ]
    assert post.get_absolute_url() in hrefs


def test_list_without_posts_shows_empty_state(client):
    make_post(status="draft")
    make_post(published_at=NOW + timedelta(days=1))
    root = page(client, LIST_URL.format(lang="en"))
    assert "There are no posts yet." in root.one("posts-empty").text
    assert post_cards(root) == []


def test_list_with_posts_has_no_empty_state(client):
    make_post()
    assert page(client, LIST_URL.format(lang="sr")).find_all("posts-empty") == []


def test_list_tag_list_has_only_tags_with_visible_posts(client):
    shown = make_tag(name_sr="Марс", name_en="Mars")
    draft_only = make_tag(name_sr="Нацрт", name_en="Draft")
    future_only = make_tag(name_sr="Будућност", name_en="Future")
    make_tag(name_sr="Празан", name_en="Empty")
    make_post(tags=[shown])
    make_post(status="draft", tags=[draft_only, shown])
    make_post(published_at=NOW + timedelta(days=1), tags=[future_only])
    tag_list = page(client, LIST_URL.format(lang="sr")).one("tag-list")
    links = tag_list.find_all("tag-link")
    assert [n.text for n in links] == ["Марс"]
    assert (links[0].get("href") or "").endswith(f"/sr/blog/tag/{shown.slug}/")


def test_list_tag_names_follow_the_page_language(client):
    make_post(tags=[make_tag(name_sr="Марс", name_en="Mars")])
    links = page(client, LIST_URL.format(lang="en")).one("tag-list").find_all("tag-link")
    assert [n.text for n in links] == ["Mars"]


def test_list_has_rss_link_to_the_feed_of_the_page_language(client):
    for lang in LANGS:
        href = href_of(page(client, LIST_URL.format(lang=lang)).one("rss-link"))
        assert href.removeprefix("http://testserver") == f"/{lang}/blog/rss.xml"


def test_list_english_falls_back_to_serbian_title_when_translation_is_empty(client):
    make_post(title_sr="Само на српском", title_en="")
    (card,) = post_cards(page(client, LIST_URL.format(lang="en")))
    assert "Само на српском" in card.text


# --- AC-24: tag page --------------------------------------------------------------------------


def test_tag_page_shows_only_visible_posts_with_this_tag(client):
    mars = make_tag(name_sr="Марс", name_en="Mars", slug="mars")
    other = make_tag(name_sr="Јупитер", name_en="Jupiter", slug="jupiter")
    make_post(title_sr="Чланак 1", published_at=NOW - timedelta(days=1), tags=[mars])
    make_post(title_sr="Чланак 2", published_at=NOW - timedelta(days=2), tags=[mars, other])
    make_post(title_sr="Чланак 3", tags=[other])
    make_post(title_sr="Чланак 4", status="draft", tags=[mars])
    make_post(title_sr="Чланак 5", published_at=NOW + timedelta(days=1), tags=[mars])
    root = page(client, TAG_URL.format(lang="sr", slug="mars"))
    assert len(root.find_all("page-tag")) == 1
    assert numbers_in("sr", post_cards(root)) == [1, 2]
    assert "Марс" in root.find_all(tag="h1")[0].text
    assert len(root.find_all(tag="h1")) == 1


@pytest.mark.parametrize("lang", LANGS)
def test_tag_page_exists_in_every_language_and_uses_the_translated_tag_name(client, lang):
    make_post(tags=[make_tag(name_sr="Марс", name_en="Mars", slug="mars")])
    root = page(client, TAG_URL.format(lang=lang, slug="mars"))
    expected = {"sr": "Марс", "sr-latn": "Mars", "en": "Mars"}[lang]
    assert expected in root.find_all(tag="h1")[0].text


def test_tag_page_unknown_tag_returns_404(client):
    make_tag(slug="mars")
    fetch(client, TAG_URL.format(lang="sr", slug="nema"), status=404)


def test_tag_page_with_only_draft_posts_is_200_with_empty_state(client):
    tag = make_tag(slug="mars")
    make_post(status="draft", tags=[tag])
    root = page(client, TAG_URL.format(lang="en", slug="mars"))
    assert "There are no posts yet." in root.one("posts-empty").text
    assert post_cards(root) == []


def test_tag_page_is_paginated_by_10(client):
    tag = make_tag(slug="mars")
    numbered_posts(11, tags=[tag])
    first = page(client, TAG_URL.format(lang="sr", slug="mars"))
    second = page(client, TAG_URL.format(lang="sr", slug="mars") + "?page=2")
    assert len(post_cards(first)) == 10
    assert numbers_in("sr", post_cards(second)) == [11]
    fetch(client, TAG_URL.format(lang="sr", slug="mars") + "?page=3", status=404)


# --- AC-24: post ------------------------------------------------------------------------------


def post_page(client, lang="sr", slug="clanak"):
    return page(client, POST_URL.format(lang=lang, slug=slug))


def test_post_page_shows_title_in_the_only_h1_and_root_testid(client):
    make_post(title_sr="Наслов вести", slug="clanak")
    root = post_page(client)
    assert [h.text for h in root.find_all(tag="h1")] == ["Наслов вести"]
    assert len(root.find_all("page-post")) == 1


def test_post_page_meta_has_date_and_author_in_english(client):
    make_post(slug="clanak", author_name_sr="Марко Марковић", author_name_en="Marko Markovic")
    en = post_page(client, "en").one("post-meta")
    assert "20 November 2026" in en.text
    assert "Marko Markovic" in en.text


def test_post_page_meta_has_date_and_author_in_serbian(client):
    make_post(slug="clanak", author_name_sr="Марко Марковић", author_name_en="Marko Markovic")
    meta = post_page(client).one("post-meta")
    assert "20. новембар 2026" in meta.text
    assert "Марко Марковић" in meta.text


def test_post_page_meta_without_author_has_date_only(client):
    make_post(slug="clanak", author_name_sr="", author_name_en="")
    meta = post_page(client).one("post-meta")
    assert "20. новембар 2026" in meta.text
    assert "None" not in meta.text


def test_post_page_body_written_around_save_is_sanitized_on_output(client):
    post = make_post(slug="clanak")
    Post.objects.filter(pk=post.pk).update(body_sr=DIRTY)  # bypasses save()
    body = post_page(client).one("post-body")
    assert [s.text for s in body.find_all(tag="strong")] == ["x"]
    assert body.find_all(tag="script") == []
    links = body.find_all(tag="a")
    assert [n.text for n in links] == ["y"]
    assert all("javascript:" not in (n.get("href") or "") for n in links)


def test_post_page_response_has_no_raw_script_or_javascript_url(client):
    post = make_post(slug="clanak")
    Post.objects.filter(pk=post.pk).update(body_sr=DIRTY)
    body = fetch(client, POST_URL.format(lang="sr", slug="clanak")).content.decode()
    assert "alert(1)" not in body
    assert "javascript:" not in body


def test_post_page_body_keeps_allowed_formatting(client):
    make_post(slug="clanak", body_sr="<h2>Део</h2><p>Текст <em>нагнут</em></p><ul><li>а</li></ul>")
    body = post_page(client).one("post-body")
    assert [h.text for h in body.find_all(tag="h2")] == ["Део"]
    assert [e.text for e in body.find_all(tag="em")] == ["нагнут"]
    assert [li.text for li in body.find_all(tag="li")] == ["а"]


def test_post_page_tags_are_links_to_tag_pages(client):
    mars = make_tag(name_sr="Марс", name_en="Mars", slug="mars")
    moon = make_tag(name_sr="Месец", name_en="Moon", slug="mesec")
    make_post(slug="clanak", tags=[mars, moon])
    links = post_page(client).one("post-tags").find_all("tag-link")
    assert sorted(
        (n.text, (n.get("href") or "").removeprefix("http://testserver")) for n in links
    ) == [
        ("Марс", "/sr/blog/tag/mars/"),
        ("Месец", "/sr/blog/tag/mesec/"),
    ]


def test_post_page_english_uses_english_text_with_fallback_to_serbian(client):
    make_post(slug="clanak", title_en="English title", body_sr="<p>Српски</p>", body_en="")
    root = post_page(client, "en")
    assert root.find_all(tag="h1")[0].text == "English title"
    assert "Српски" in root.one("post-body").text


@pytest.mark.parametrize(
    "kwargs",
    [{"status": "draft"}, {"published_at": NOW + timedelta(minutes=1)}],
    ids=["draft", "future"],
)
def test_post_page_not_visible_post_returns_404(client, kwargs):
    make_post(slug="clanak", **kwargs)
    fetch(client, POST_URL.format(lang="sr", slug="clanak"), status=404)


def test_post_page_unknown_slug_returns_404(client):
    make_post(slug="clanak")
    fetch(client, POST_URL.format(lang="sr", slug="nema"), status=404)


def test_post_page_cover_is_an_image_with_alt_size_and_lazy_loading(client):
    post = make_post(slug="clanak", cover_alt_sr="Слика вести")
    attach_cover(post, (10, 8))
    node = post_page(client).one("post-cover")
    img = node if node.tag == "img" else node.find_all(tag="img")[0]
    assert img.get("alt") == "Слика вести"
    assert (img.get("width"), img.get("height")) == ("10", "8")
    assert (img.get("src") or "").startswith("/media/blog/")
    assert img.get("loading") == "lazy"


def test_post_page_without_cover_has_no_cover_element(client):
    make_post(slug="clanak")
    assert post_page(client).find_all("post-cover") == []


def test_post_page_title_with_markup_is_escaped(client):
    make_post(slug="clanak", title_sr="<i>Нагласак</i> & <script>1</script>")
    root = post_page(client)
    assert root.find_all(tag="h1")[0].text == "<i>Нагласак</i> & <script>1</script>"
    assert root.find_all(tag="i") == []
