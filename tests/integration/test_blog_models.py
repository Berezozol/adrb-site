"""Post and Tag models and visible_posts on the test database (spec stage-3; AC-3, AC-15).

NOW is 2026-11-20 12:00 Europe/Belgrade (fixture freeze_events_now).
"""

from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.blog.models import Post, Tag
from apps.blog.services import visible_posts
from tests.blog_factories import make_post, make_tag
from tests.events_factories import NOW, bg

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now"),
]


def _clean_and_save(obj):
    obj.full_clean()
    obj.save()
    return obj


# --- AC-3: slugs (table 6.3.5) ----------------------------------------------------------------


def test_post_empty_slug_is_filled_from_title():
    post = _clean_and_save(Post(title_sr="Ђачка школа", body_sr="<p>т</p>"))
    assert post.slug == "djacka-skola"


def test_post_taken_slug_gets_numeric_suffix():
    first = _clean_and_save(Post(title_sr="Ђачка школа", body_sr="<p>т</p>"))
    second = _clean_and_save(Post(title_sr="Ђачка школа", body_sr="<p>т</p>"))
    third = _clean_and_save(Post(title_sr="Ђачка школа", body_sr="<p>т</p>"))
    assert [first.slug, second.slug, third.slug] == [
        "djacka-skola",
        "djacka-skola-2",
        "djacka-skola-3",
    ]


def test_post_empty_slug_base_falls_back_to_post():
    first = _clean_and_save(Post(title_sr="!!!", body_sr="<p>т</p>"))
    second = _clean_and_save(Post(title_sr="???", body_sr="<p>т</p>"))
    assert (first.slug, second.slug) == ("post", "post-2")


def test_post_long_title_base_is_cut_to_100_chars_without_trailing_dash():
    post = _clean_and_save(Post(title_sr="а" * 99 + " б", body_sr="<p>т</p>"))
    assert post.slug == "a" * 99


def test_post_manual_slug_is_kept_and_title_change_does_not_touch_it():
    post = _clean_and_save(Post(title_sr="Ђачка школа", slug="moj-slug", body_sr="<p>т</p>"))
    post.title_sr = "Друго"
    post.save()
    post.refresh_from_db()
    assert post.slug == "moj-slug"


def test_post_generated_slug_does_not_change_when_title_changes():
    post = _clean_and_save(Post(title_sr="Ђачка школа", body_sr="<p>т</p>"))
    post.title_sr = "Потпуно друго"
    post.save()
    post.refresh_from_db()
    assert post.slug == "djacka-skola"


def test_post_duplicate_slug_violates_unique_constraint():
    make_post(slug="isti")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_post(slug="isti")


def test_tag_empty_slug_is_filled_from_name():
    tag = _clean_and_save(Tag(name_sr="Марс"))
    assert tag.slug == "mars"


def test_tag_taken_slug_gets_numeric_suffix_and_empty_base_falls_back_to_tag():
    assert _clean_and_save(Tag(name_sr="Марс")).slug == "mars"
    assert _clean_and_save(Tag(name_sr="Марс")).slug == "mars-2"
    assert _clean_and_save(Tag(name_sr="!!!")).slug == "tag"


def test_tag_slug_does_not_change_when_name_changes():
    tag = _clean_and_save(Tag(name_sr="Марс"))
    tag.name_sr = "Јупитер"
    tag.save()
    tag.refresh_from_db()
    assert tag.slug == "mars"


# --- model API --------------------------------------------------------------------------------


def test_post_defaults_are_news_and_draft_published_now():
    post = Post.objects.create(title_sr="Т", body_sr="<p>т</p>")
    assert (post.kind, post.status) == ("news", "draft")
    assert post.published_at == NOW


def test_post_str_and_absolute_url():
    post = make_post(title_sr="Ђачка школа")
    assert str(post) == "Ђачка школа"
    assert post.get_absolute_url() == "/sr/blog/djacka-skola/"


def test_tag_str_ordering_by_slug_and_absolute_url():
    zeta = make_tag(name_sr="Зета", name_en="Zeta")
    alfa = make_tag(name_sr="Алфа", name_en="Alpha")
    assert [t.slug for t in Tag.objects.all()] == ["alfa", "zeta"]
    assert str(alfa) == "Алфа"
    assert zeta.get_absolute_url() == "/sr/blog/tag/zeta/"


def test_post_tags_are_reachable_both_ways_through_related_name():
    tag = make_tag()
    post = make_post(tags=[tag])
    assert list(post.tags.all()) == [tag]
    assert list(tag.posts.all()) == [post]


def test_post_body_is_sanitized_on_save():
    post = make_post(
        body_sr='<p>a</p><script>x</script><img src=x onerror="y()">',
        body_en='<p style="color:red">b</p>',
    )
    post.refresh_from_db()
    assert post.body_sr == "<p>a</p>"
    assert post.body_en == "<p>b</p>"


def test_post_body_sr_is_required():
    post = Post(title_sr="Т", body_sr="")
    with pytest.raises(ValidationError) as exc_info:
        post.full_clean()
    # modeltranslation reports a missing required translation on the original field name
    assert {"body", "body_sr"} & set(exc_info.value.error_dict)


def test_post_declares_documented_index_and_ordering():
    assert "blog_post_status_pub_idx" in [i.name for i in Post._meta.indexes]
    assert list(Post._meta.ordering) == ["-published_at", "-pk"]


@pytest.mark.parametrize(
    ("status", "published_at", "visible"),
    [
        ("published", NOW, True),
        ("published", NOW + timedelta(minutes=1), False),
        ("published", NOW - timedelta(minutes=1), True),
        ("draft", NOW - timedelta(days=30), False),
    ],
    ids=["exactly-now", "one-minute-ahead", "one-minute-ago", "draft"],
)
def test_post_is_visible_depends_on_status_and_publication_time(status, published_at, visible):
    post = make_post(status=status, published_at=published_at)
    assert post.is_visible is visible


# --- AC-15: visibility (table 6.3.1) ----------------------------------------------------------


@pytest.fixture
def table_posts():
    return {
        "P1": make_post(title_sr="P1", published_at=NOW),
        "P2": make_post(title_sr="P2", published_at=NOW + timedelta(minutes=1)),
        "P3": make_post(title_sr="P3", published_at=bg(2026, 1, 1, 10)),
        "P4": make_post(title_sr="P4", status="draft", published_at=bg(2026, 1, 1, 10)),
    }


def test_visible_posts_table_returns_newest_first_without_future_and_drafts(table_posts):
    assert [p.title_sr for p in visible_posts(NOW)] == ["P1", "P3"]


def test_visible_posts_same_publication_time_are_ordered_by_pk_descending():
    first = make_post(title_sr="Први", published_at=bg(2026, 11, 1, 10))
    second = make_post(title_sr="Други", published_at=bg(2026, 11, 1, 10))
    assert [p.pk for p in visible_posts(NOW)] == [second.pk, first.pk]


def test_visible_posts_follow_the_given_time_not_the_clock(table_posts):
    assert [p.title_sr for p in visible_posts(NOW + timedelta(minutes=1))] == ["P2", "P1", "P3"]
    assert [p.title_sr for p in visible_posts(bg(2025, 12, 31))] == []
