"""load_content --demo: the demo fixtures load next to the main content (stage R2, AC-8, AC-9).

AC-8 runs on small fixtures in a temporary directory and on the real `content/` + `content/demo/`;
AC-9 checks the real `content/demo/*.json` files and the objects they create.
"""

import json
import re
import uuid
from copy import deepcopy
from datetime import UTC, date, datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

from apps.blog.models import Post, Tag
from apps.events.models import Event
from apps.society.models import Meeting
from tests.integration.test_load_content import FIXTURES as MAIN_FIXTURES

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

BELGRADE = ZoneInfo("Europe/Belgrade")
DEMO_DIR = settings.BASE_DIR / "content" / "demo"
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=BELGRADE)

NOTE_SR = "Пример за демонстрацију сајта: датум и програм нису потврђени."
NOTE_EN = "Demo example: the date and programme are not confirmed."
POST_NOTE_SR = "Пример текста за демонстрацију сајта."
POST_NOTE_EN = "Demo text for showing the site."


def _event(pk: int, slug: str, uid: str, **fields):
    base = {
        "title": "Пример",
        "title_sr": "Посматрање (пример)",
        "title_en": "Observation (example)",
        "slug": slug,
        "kind": "observation",
        "status": "published",
        "starts_at": "2026-12-12T18:00:00Z",
        "ends_at": "2026-12-12T21:00:00Z",
        "summary_sr": NOTE_SR,
        "summary_en": NOTE_EN,
        "cover": "",
        "uid": uid,
        "sequence": 0,
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-01T10:00:00Z",
    }
    return {"model": "events.event", "pk": pk, "fields": {**base, **fields}}


SMALL_DEMO = {
    "schedule": [
        {
            "model": "society.meeting",
            "pk": 101,
            "fields": {
                "name": "Састанак (пример)",
                "name_sr": "Састанак (пример)",
                "name_en": "Meeting (example)",
                "recurrence": "сваке среде (пример, није потврђено)",
                "recurrence_sr": "сваке среде (пример, није потврђено)",
                "recurrence_en": "every Wednesday (example, not confirmed)",
                "starts_at": "18:00:00",
                "order": 101,
            },
        }
    ],
    "events": [_event(101, "demo-posmatranje-2026-12-12", "7d8f0e0a-52c4-4f3b-9d0e-1a2b3c4d5e6f")],
    "blog": [
        {
            "model": "blog.tag",
            "pk": 101,
            "fields": {
                "name": "Небо",
                "name_sr": "Небо",
                "name_en": "Sky",
                "slug": "demo-nebo",
            },
        },
        {
            "model": "blog.post",
            "pk": 101,
            "fields": {
                "title": "Небо у децембру",
                "title_sr": "Небо у децембру",
                "title_en": "The sky in December",
                "slug": "demo-nebo-u-decembru",
                "kind": "blog",
                "status": "published",
                "published_at": "2026-12-01T08:00:00Z",
                "excerpt_sr": POST_NOTE_SR,
                "excerpt_en": POST_NOTE_EN,
                "body": "<p>Текст</p>",
                "body_sr": "<p>Текст</p>",
                "body_en": "<p>Text</p>",
                "cover": "",
                "tags": [101],
                "created_at": "2026-12-01T08:00:00Z",
                "updated_at": "2026-12-01T08:00:00Z",
            },
        },
    ],
}


def _write(directory, fixtures):
    directory.mkdir(parents=True, exist_ok=True)
    for name, objects in fixtures.items():
        (directory / f"{name}.json").write_text(json.dumps(objects), encoding="utf-8")
    return directory


@pytest.fixture
def main_dir(tmp_path):
    return _write(tmp_path / "content", MAIN_FIXTURES)


@pytest.fixture
def demo_dir(tmp_path):
    return _write(tmp_path / "content" / "demo", deepcopy(SMALL_DEMO))


def _load(directory, *names, demo=False):
    out = StringIO()
    args = [*names, "--path", str(directory)]
    if demo:
        args.append("--demo")
    call_command("load_content", *args, stdout=out)
    return out.getvalue()


def _snapshot():
    return {
        "events": sorted(Event.objects.values_list("pk", "slug", "title_sr")),
        "posts": sorted(Post.objects.values_list("pk", "slug", "title_sr")),
        "tags": sorted(Tag.objects.values_list("pk", "slug")),
        "meetings": sorted(Meeting.objects.values_list("pk", "name_sr")),
    }


# --- AC-8: temporary directory ----------------------------------------------------------------


def test_demo_fixtures_default_names_are_schedule_events_blog():
    from apps.core.management.commands.load_content import DEMO_FIXTURES

    assert tuple(DEMO_FIXTURES) == ("schedule", "events", "blog")


def test_load_content_demo_loads_next_to_the_main_content_with_both_pk_ranges(main_dir, demo_dir):
    _load(main_dir)
    out = _load(demo_dir, demo=True)
    assert out.splitlines() == [
        "schedule: 1 objects loaded",
        "events: 1 objects loaded",
        "blog: 2 objects loaded",
    ]
    assert sorted(Event.objects.values_list("pk", flat=True)) == [1, 101]
    assert sorted(Tag.objects.values_list("pk", flat=True)) == [1, 101]
    assert sorted(Post.objects.values_list("pk", flat=True)) == [1, 101]
    assert sorted(Meeting.objects.values_list("pk", flat=True)) == [1, 101]
    demo_post = Post.objects.get(pk=101)
    assert [t.slug for t in demo_post.tags.all()] == ["demo-nebo"]
    assert (demo_post.title_sr, demo_post.title_en) == ("Небо у децембру", "The sky in December")
    assert Event.objects.get(pk=101).title_en == "Observation (example)"


def test_load_content_demo_leaves_the_main_objects_unchanged(main_dir, demo_dir):
    _load(main_dir)
    Event.objects.filter(pk=1).update(title_sr="Исправљено у админци")
    _load(demo_dir, demo=True)
    assert Event.objects.get(pk=1).title_sr == "Исправљено у админци"
    assert Meeting.objects.get(pk=1).name_sr == "Састанак"


def test_load_content_demo_into_empty_tables_also_works(demo_dir):
    _load(demo_dir, demo=True)
    assert (Event.objects.count(), Post.objects.count(), Meeting.objects.count()) == (1, 1, 1)


def test_load_content_demo_second_run_raises_and_changes_nothing(main_dir, demo_dir):
    _load(main_dir)
    _load(demo_dir, demo=True)
    Event.objects.filter(pk=101).update(title_sr="Исправљено (пример)")
    before = _snapshot()
    with pytest.raises(CommandError):
        _load(demo_dir, demo=True)
    assert _snapshot() == before
    assert Event.objects.get(pk=101).title_sr == "Исправљено (пример)"


@pytest.mark.parametrize(
    ("file", "label", "fields"),
    [
        ("events", "events.event", {"slug": "predavanje-mars-2027-03-28"}),
        ("blog", "blog.post", {"slug": "vest"}),
        ("blog", "blog.tag", {"slug": "mars"}),
    ],
    ids=["event-slug", "post-slug", "tag-slug"],
)
def test_load_content_demo_taken_slug_raises_and_loads_nothing(
    main_dir, demo_dir, file, label, fields
):
    _load(main_dir)
    path = demo_dir / f"{file}.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    next(o for o in objects if o["model"] == label)["fields"].update(fields)
    path.write_text(json.dumps(objects), encoding="utf-8")
    before = _snapshot()
    with pytest.raises(CommandError, match=fields["slug"]):
        _load(demo_dir, demo=True)
    assert _snapshot() == before


@pytest.mark.parametrize(
    ("file", "label"),
    [("events", "events.event"), ("blog", "blog.post"), ("schedule", "society.meeting")],
    ids=["event-pk", "post-pk", "meeting-pk"],
)
def test_load_content_demo_taken_pk_raises_and_loads_nothing(main_dir, demo_dir, file, label):
    _load(main_dir)
    path = demo_dir / f"{file}.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    next(o for o in objects if o["model"] == label)["pk"] = 1
    path.write_text(json.dumps(objects), encoding="utf-8")
    before = _snapshot()
    with pytest.raises(CommandError):
        _load(demo_dir, demo=True)
    assert _snapshot() == before


def test_load_content_demo_conflict_in_a_later_file_blocks_the_earlier_files(main_dir, demo_dir):
    _load(main_dir)
    path = demo_dir / "blog.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    objects[0]["pk"] = 1  # the tag pk of the main content
    path.write_text(json.dumps(objects), encoding="utf-8")
    before = _snapshot()
    with pytest.raises(CommandError):
        _load(demo_dir, demo=True)
    assert _snapshot() == before
    assert not Meeting.objects.filter(pk=101).exists()
    assert not Event.objects.filter(pk=101).exists()


@pytest.mark.parametrize("file", ["events", "blog"])
def test_load_content_demo_still_refuses_a_cover(main_dir, demo_dir, file):
    path = demo_dir / f"{file}.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    next(o for o in objects if o["model"] in {"events.event", "blog.post"})["fields"]["cover"] = (
        "x.png"
    )
    path.write_text(json.dumps(objects), encoding="utf-8")
    with pytest.raises(CommandError, match="cover"):
        _load(demo_dir, demo=True)
    assert (Event.objects.count(), Post.objects.count()) == (0, 0)


def test_load_content_demo_still_refuses_a_model_outside_the_whitelist(demo_dir):
    path = demo_dir / "events.json"
    objects = json.loads(path.read_text(encoding="utf-8"))
    objects.append({"model": "auth.user", "pk": 9, "fields": {"username": "intruder"}})
    path.write_text(json.dumps(objects), encoding="utf-8")
    with pytest.raises(CommandError):
        _load(demo_dir, demo=True)
    assert Event.objects.count() == 0


def test_load_content_without_demo_flag_still_refuses_nonempty_tables(main_dir, demo_dir):
    _load(main_dir)
    before = _snapshot()
    with pytest.raises(CommandError, match="not empty"):
        _load(
            demo_dir, "schedule", "events", "blog"
        )  # same files, no --demo: the old rule "table must be empty"
    assert _snapshot() == before


def test_load_content_without_demo_flag_loads_into_empty_tables_as_before(main_dir):
    out = _load(main_dir, "events", "blog")
    assert out.splitlines() == ["events: 1 objects loaded", "blog: 2 objects loaded"]


# --- AC-8: the real directories ---------------------------------------------------------------


def test_load_content_demo_real_files_load_over_the_real_main_content():
    call_command("load_content", stdout=StringIO())
    main_events = Event.objects.count()
    main_posts = Post.objects.count()
    main_tags = Tag.objects.count()
    main_pks = set(Event.objects.values_list("pk", flat=True))
    out = StringIO()
    call_command("load_content", "--demo", stdout=out)
    assert out.getvalue().splitlines() == [
        "schedule: 2 objects loaded",
        "events: 6 objects loaded",
        "blog: 8 objects loaded",
    ]
    assert Event.objects.count() == main_events + 6
    assert Post.objects.count() == main_posts + 4
    assert Tag.objects.count() == main_tags + 4
    assert Meeting.objects.count() == 2
    assert main_pks.isdisjoint(
        Event.objects.filter(title_sr__contains="(пример)").values_list("pk", flat=True)
    )


def test_load_content_demo_real_files_second_run_raises_and_changes_nothing():
    call_command("load_content", stdout=StringIO())
    call_command("load_content", "--demo", stdout=StringIO())
    before = _snapshot()
    with pytest.raises(CommandError):
        call_command("load_content", "--demo", stdout=StringIO())
    assert _snapshot() == before


def test_load_content_demo_real_files_do_not_collide_with_main_content_slugs_and_pks():
    def objects(directory, name):
        return json.loads((directory / f"{name}.json").read_text(encoding="utf-8"))

    # The main schedule.json holds opening hours, the demo one holds meetings: the models differ,
    # so for "schedule" the per-model comparison below finds nothing to collide with.
    for name in ("events", "blog", "schedule"):
        main = objects(settings.BASE_DIR / "content", name)
        demo = objects(DEMO_DIR, name)
        for label in {o["model"] for o in demo}:
            main_pks = {o["pk"] for o in main if o["model"] == label}
            demo_pks = {o["pk"] for o in demo if o["model"] == label}
            assert main_pks.isdisjoint(demo_pks), label
            assert min(demo_pks) >= 101, label
            main_slugs = {o["fields"].get("slug") for o in main if o["model"] == label}
            demo_slugs = [o["fields"].get("slug") for o in demo if o["model"] == label]
            assert main_slugs.isdisjoint(demo_slugs), label


# --- AC-9: the real demo fixtures -------------------------------------------------------------


def _demo_objects(name: str) -> list[dict]:
    path = DEMO_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing: content-editor has not delivered it"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, list) and data
    return data


@pytest.fixture
def demo_loaded():
    call_command("load_content", stdout=StringIO())
    call_command("load_content", "--demo", stdout=StringIO())


def _demo_events():
    return Event.objects.filter(pk__gte=101).order_by("starts_at")


def local(dt: datetime) -> tuple[int, int, int, int, int]:
    value = dt.astimezone(BELGRADE)
    return (value.year, value.month, value.day, value.hour, value.minute)


EXPECTED_EVENTS = [
    ("observation", (2026, 12, 12, 19, 0), (2026, 12, 12, 22, 0), "Тераса"),
    ("lecture", (2026, 12, 18, 18, 0), (2026, 12, 18, 19, 30), "планетаријум"),
    ("observation", (2026, 12, 19, 19, 0), (2026, 12, 19, 22, 0), "Тераса"),
    ("lecture", (2027, 1, 15, 18, 0), (2027, 1, 15, 19, 30), "планетаријум"),
    ("observation", (2027, 1, 16, 19, 0), (2027, 1, 16, 22, 0), "Тераса"),
    ("course", (2027, 1, 30, 17, 0), (2027, 1, 30, 18, 30), "планетаријум"),
]


def test_demo_events_are_the_six_planned_dates_kinds_and_places_in_belgrade_time(demo_loaded):
    events = list(_demo_events())
    assert len(events) == 6
    assert [(e.kind, local(e.starts_at), local(e.ends_at)) for e in events] == [
        (kind, start, end) for kind, start, end, _ in EXPECTED_EVENTS
    ]
    for event, (*_, place) in zip(events, EXPECTED_EVENTS, strict=True):
        assert place.lower() in event.location_sr.lower(), (event.slug, event.location_sr)


def test_demo_events_are_published_in_the_future_and_in_december_to_january(demo_loaded):
    for event in _demo_events():
        assert event.status == "published"
        assert event.starts_at > NOW
        assert (
            event.starts_at.astimezone(BELGRADE).year,
            event.starts_at.astimezone(BELGRADE).month,
        ) in {
            (2026, 12),
            (2027, 1),
        }
        assert event.price_rsd is None
        assert not event.cover


def test_demo_events_titles_carry_the_example_mark_in_both_languages(demo_loaded):
    for event in _demo_events():
        assert event.title_sr.endswith(" (пример)"), event.title_sr
        assert event.title_en.endswith(" (example)"), event.title_en
        assert len(event.title_sr) > len(" (пример)") + 5


def test_demo_events_summary_starts_with_the_note(demo_loaded):
    for event in _demo_events():
        assert event.summary_sr.startswith(NOTE_SR), event.summary_sr
        assert event.summary_en.startswith(NOTE_EN), event.summary_en


def test_demo_events_have_unique_uuid4_uids_and_slugs():
    data = _demo_objects("events")
    uids = [o["fields"]["uid"] for o in data]
    assert all(uuid.UUID(u).version == 4 for u in uids)
    assert len(set(uids)) == len(uids) == 6
    slugs = [o["fields"]["slug"] for o in data]
    assert all(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s) for s in slugs)
    assert len(set(slugs)) == 6
    assert [o["pk"] for o in data] == list(range(101, 107))
    for o in data:
        for field in ("starts_at", "ends_at"):
            assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", o["fields"][field])


def test_demo_events_are_valid_models(demo_loaded):
    for event in _demo_events():
        event.full_clean()
        assert event.ends_at > event.starts_at


def test_demo_meetings_are_at_least_two_and_marked_as_examples(demo_loaded):
    meetings = list(Meeting.objects.all())
    assert len(meetings) >= 2
    assert {m.name_sr for m in meetings} >= {
        "Састанак чланова (пример)",
        "Посматрачко вече за чланове (пример)",
    }
    for meeting in meetings:
        assert "(пример" in meeting.name_sr
        assert "(пример, није потврђено)" in meeting.recurrence_sr
        assert "example" in meeting.name_en.lower()
        assert "example" in meeting.recurrence_en.lower()
        meeting.full_clean()


EXPECTED_POST_TITLES = [
    "Небо у децембру 2026.",
    "Геминиди 2026.",
    "Марс се приближава: опозиција 19. фебруара 2027.",
    "Краткодневица и перихел",
]


def test_demo_blog_has_four_tags_and_four_posts_in_both_languages(demo_loaded):
    demo_posts = Post.objects.filter(pk__gte=101)
    titles = sorted(p.title_sr for p in demo_posts)
    assert len(titles) == 4
    assert all(any(t.startswith(expected) for t in titles) for expected in EXPECTED_POST_TITLES), (
        titles
    )
    for post in demo_posts:
        assert post.title_sr.endswith(" (пример)"), post.title_sr
        assert post.title_en.endswith(" (example)"), post.title_en
    assert Tag.objects.filter(pk__gte=101).count() == 4
    for tag in Tag.objects.filter(pk__gte=101):
        assert tag.name_sr.strip() and tag.name_en.strip()
        assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", tag.slug)
        assert tag.posts.exists(), f"tag {tag.slug} has no demo post"
    for post in demo_posts:
        assert post.kind == "blog"
        assert post.status == "published"
        assert post.tags.count() >= 1
        assert post.author_name == ""
        assert not post.cover
        assert (
            date(2026, 11, 20) <= post.published_at.astimezone(BELGRADE).date() <= date(2026, 12, 1)
        )
        for field in ("title", "body", "excerpt"):
            for lang in ("sr", "en"):
                assert getattr(post, f"{field}_{lang}").strip(), (post.slug, field, lang)
        assert post.excerpt_sr.startswith(POST_NOTE_SR)
        assert post.excerpt_en.startswith(POST_NOTE_EN)
        post.full_clean()


def test_demo_blog_posts_do_not_set_tags_outside_the_demo_set(demo_loaded):
    demo_tag_pks = set(Tag.objects.filter(pk__gte=101).values_list("pk", flat=True))
    for post in Post.objects.filter(pk__gte=101):
        assert {t.pk for t in post.tags.all()} <= demo_tag_pks


def test_demo_fixtures_have_no_wp_content_links_or_photo_fields():
    for name in ("schedule", "events", "blog"):
        text = (DEMO_DIR / f"{name}.json").read_text(encoding="utf-8")
        assert "wp-content" not in text
        for obj in json.loads(text):
            assert not obj["fields"].get("cover")
            assert not obj["fields"].get("photo")


def test_demo_fixtures_are_valid_utc_datetimes():
    for obj in _demo_objects("blog"):
        if obj["model"] == "blog.post":
            value = obj["fields"]["published_at"]
            assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value), value
            assert datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo == UTC
