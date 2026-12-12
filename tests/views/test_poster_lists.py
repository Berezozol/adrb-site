"""Inner pages without a grid of cards (N8, AC-78 and AC-79).

Events (`/dogadjaji/`, `/dogadjaji/arhiva/`) are a poster like on the home page: `ul.event-list`
with the modifier `event-list--poster`, a date column `event-date` in every row. The blog
(`/blog/`, `/blog/posmatranja/`, a tag page) is an editorial list: `ul.post-list` with the
modifier `post-list--editorial`. How it looks (rules, widths, the cover on the right) is checked
in `e2e/`; here: classes, order, testids that must stay. Time is frozen at 2026-11-20 12:00.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import pytest

from tests.blog_factories import make_post, make_tag
from tests.events_factories import NOW, attach_cover, bg, make_event
from tests.html_helpers import Node, by_class, classes, parse
from tests.observation_factories import make_observation

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]


def page(client, path: str) -> Node:
    response = client.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code}"
    return parse(response.content.decode())


def lists(root: Node, name: str) -> list[Node]:
    return [n for n in root.descendants() if n.tag == "ul" and name in classes(n)]


# --- AC-78: the events are a poster -----------------------------------------------------------


@pytest.fixture
def upcoming_and_past():
    """Three upcoming events (one cancelled) and two past ones, numbered by the start order."""
    for n, (start, status) in enumerate(
        [
            (bg(2026, 11, 21, 19), "published"),
            (bg(2026, 11, 25, 19), "cancelled"),
            (bg(2026, 12, 2, 19), "published"),
        ],
        start=1,
    ):
        make_event(
            title_sr=f"Предавање {n}",
            title_en=f"Lecture {n}",
            starts_at=start,
            ends_at=start + timedelta(hours=2),
            status=status,
        )
    for n, start in [(4, bg(2026, 11, 10, 19)), (5, bg(2026, 10, 3, 19))]:
        make_event(
            title_sr=f"Предавање {n}",
            title_en=f"Lecture {n}",
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("path", ["dogadjaji/", "dogadjaji/arhiva/"], ids=["list", "archive"])
def test_events_page_has_one_poster_list(client, upcoming_and_past, lang, path):
    root = page(client, f"/{lang}/{path}")
    (listing,) = lists(root, "event-list")
    assert {"event-list", "event-list--poster"} <= set(classes(listing))
    assert lists(root, "event-list--poster") == [listing]


@pytest.mark.parametrize("path", ["dogadjaji/", "dogadjaji/arhiva/"], ids=["list", "archive"])
def test_events_poster_rows_are_the_event_cards_in_the_list_and_each_has_a_date_column(
    client, upcoming_and_past, path
):
    root = page(client, f"/sr/{path}")
    (listing,) = lists(root, "event-list")
    rows = root.find_all("event-card")
    assert len(rows) >= 2
    for row in rows:
        assert listing in _ancestors(row)
        date_column = row.one("event-date")
        assert "event-date" in classes(date_column)
        assert date_column.get("aria-hidden") == "true"
        assert [n.text for n in by_class(date_column, "event-date-day")] != []
        assert [n.text for n in by_class(date_column, "event-date-month")] != []


def test_events_list_keeps_the_order_and_the_cancelled_row(client, upcoming_and_past):
    rows = page(client, "/en/dogadjaji/").find_all("event-card")
    assert [r.get("data-status") for r in rows] == ["published", "cancelled", "published"]
    assert [[n.text for n in by_class(r, "event-date-day")] for r in rows] == [
        ["21"],
        ["25"],
        ["2"],
    ]


def test_events_archive_lists_the_past_events_newest_first_in_the_poster(client, upcoming_and_past):
    rows = page(client, "/en/dogadjaji/arhiva/").find_all("event-card")
    assert [[n.text for n in by_class(r, "event-date-day")] for r in rows] == [["10"], ["3"]]


def test_events_poster_row_with_a_cover_keeps_it(client):
    event = make_event(starts_at=bg(2026, 11, 21, 19), ends_at=bg(2026, 11, 21, 21))
    attach_cover(event)
    row = page(client, "/sr/dogadjaji/").one("event-card")
    assert [n for n in row.descendants() if n.tag == "img"] != []


def test_events_empty_list_has_no_poster_list(client):
    root = page(client, "/sr/dogadjaji/")
    assert lists(root, "event-list--poster") == []


# --- AC-79: the blog is an editorial list -----------------------------------------------------


@pytest.fixture
def posts():
    tag = make_tag(name_sr="Марс", name_en="Mars", slug="mars")
    for n in (1, 2, 3):
        make_post(
            title_sr=f"Чланак {n}",
            title_en=f"Article {n}",
            published_at=NOW - timedelta(days=n),
            tags=[tag],
        )


@pytest.fixture
def observations():
    for n in (1, 2):
        make_observation(
            date(2026, 11, 10 + n),
            title_sr=f"Посматрање {n}",
            title_en=f"Observing {n}",
            published_at=NOW - timedelta(days=n),
        )


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("path", ["blog/", "blog/tag/mars/"], ids=["list", "tag"])
def test_blog_pages_have_one_editorial_post_list(client, posts, lang, path):
    root = page(client, f"/{lang}/{path}")
    (listing,) = lists(root, "post-list")
    assert {"post-list", "post-list--editorial"} <= set(classes(listing))
    assert lists(root, "post-list--editorial") == [listing]


@pytest.mark.parametrize("lang", LANGS)
def test_observation_records_page_has_one_editorial_post_list(client, observations, lang):
    root = page(client, f"/{lang}/blog/posmatranja/")
    (listing,) = lists(root, "post-list")
    assert "post-list--editorial" in classes(listing)
    assert len(root.find_all("post-card")) == 2


@pytest.mark.parametrize("path", ["blog/", "blog/tag/mars/"], ids=["list", "tag"])
def test_blog_post_cards_are_in_the_list_in_newest_first_order(client, posts, path):
    root = page(client, f"/en/{path}")
    (listing,) = lists(root, "post-list")
    cards = root.find_all("post-card")
    assert all(listing in _ancestors(c) for c in cards)
    assert [re.search(r"Article \d", c.text).group() for c in cards] == [  # type: ignore[union-attr]
        "Article 1",
        "Article 2",
        "Article 3",
    ]


def test_blog_list_without_posts_has_no_editorial_list(client):
    assert lists(page(client, "/sr/blog/"), "post-list--editorial") == []


def test_blog_editorial_row_keeps_the_cover_the_kind_and_the_date(client):
    post = make_post(
        title_sr="Чланак 1", title_en="Article 1", kind="news", published_at=NOW - timedelta(days=1)
    )
    attach_cover(post)
    card = page(client, "/en/blog/").one("post-card")
    assert [n for n in card.descendants() if n.tag == "img"] != []
    assert card.get("data-kind") == "news"
    assert "News" in card.text
    assert card.one("post-date").text == "19 November 2026"


def _ancestors(node: Node) -> list[Node]:
    found: list[Node] = []
    parent = node.parent
    while parent is not None:
        found.append(parent)
        parent = parent.parent
    return found
