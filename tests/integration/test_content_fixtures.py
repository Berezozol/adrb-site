"""The real content/*.json files load on an empty database and are complete (AC-22).

If a file is missing the tests fail loudly (content-editor has not delivered it yet).
"""

import json
import re
import uuid
from io import StringIO

import pytest
from django.conf import settings
from django.core.management import call_command

from apps.blog.models import Post, Tag
from apps.core.html import sanitize_html
from apps.events.models import Event
from apps.society.models import (
    HistorySection,
    Meeting,
    OpeningHours,
    Person,
    PriceItem,
    Telescope,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

CONTENT_DIR = settings.BASE_DIR / "content"
FILES = ["founders", "telescopes", "prices", "schedule"]

# Translatable fields that must be filled in both languages (spec 6.1: required ones).
REQUIRED_TRANSLATED = {
    HistorySection: ["title", "body"],
    Person: ["name"],
    Telescope: ["name"],
    PriceItem: ["name"],
    Meeting: ["name", "recurrence"],
}
PHOTO_MODELS = [Person, Telescope]


@pytest.mark.parametrize("name", FILES)
def test_content_file_exists_and_is_a_json_list(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing: content-editor has not delivered it"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    for item in data:
        assert item["model"].startswith("society.")
        assert isinstance(item["pk"], int)


@pytest.mark.parametrize("name", FILES)
def test_content_file_has_no_wp_content_links(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing"
    assert "wp-content" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", FILES)
def test_content_file_photo_fields_are_empty(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing"
    for item in json.loads(path.read_text(encoding="utf-8")):
        assert item["fields"].get("photo", "") == "", item


@pytest.fixture
def loaded():
    out = StringIO()
    call_command("load_content", stdout=out)
    return out.getvalue()


def test_load_content_real_files_load_on_empty_database(loaded):
    # Reaching here means no CommandError / IntegrityError / ValidationError on loaddata.
    total = sum(
        m.objects.count()
        for m in (HistorySection, Person, Telescope, PriceItem, OpeningHours, Meeting)
    )
    expected = sum(
        len(json.loads((CONTENT_DIR / f"{n}.json").read_text(encoding="utf-8"))) for n in FILES
    )
    assert total == expected


@pytest.mark.parametrize("model", list(REQUIRED_TRANSLATED), ids=lambda m: m.__name__)
def test_content_required_translated_fields_filled_in_sr_and_en(loaded, model):
    for obj in model.objects.all():
        for field in REQUIRED_TRANSLATED[model]:
            for lang in ("sr", "en"):
                value = getattr(obj, f"{field}_{lang}")
                assert value and value.strip(), f"{model.__name__} pk={obj.pk}: {field}_{lang}"


@pytest.mark.parametrize("model", PHOTO_MODELS, ids=lambda m: m.__name__)
def test_content_loaded_objects_have_no_photo(loaded, model):
    assert not [o.pk for o in model.objects.all() if o.photo]


def test_content_hours_are_valid_after_load(loaded):
    for hours in OpeningHours.objects.all():
        hours.full_clean()


# --- Stage 3: content/events.json and content/blog.json (AC-34) -------------------------------


STAGE3_FILES = {"events": ["events.event"], "blog": ["blog.tag", "blog.post"]}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HTML_FIELDS = {"events.event": ["description"], "blog.post": ["body"]}
TITLE_FIELD = {"events.event": "title", "blog.post": "title", "blog.tag": "name"}


def _stage3_objects(name: str) -> list[dict]:
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing: content-editor has not delivered it"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    assert data, f"{path.name} is empty: a demo needs real events and posts"
    return data


@pytest.fixture
def loaded_stage3():
    call_command("load_content", "events", "blog", stdout=StringIO())


@pytest.mark.parametrize("name", list(STAGE3_FILES))
def test_stage3_file_has_only_its_models_and_integer_pks_from_one(name):
    data = _stage3_objects(name)
    assert {o["model"] for o in data} <= set(STAGE3_FILES[name])
    for label in STAGE3_FILES[name]:
        pks = [o["pk"] for o in data if o["model"] == label]
        assert pks == list(range(1, len(pks) + 1)), f"{label}: pks must run 1..N"


def test_blog_file_lists_tags_before_posts():
    models = [o["model"] for o in _stage3_objects("blog")]
    assert models == sorted(models, key=lambda m: m != "blog.tag")


@pytest.mark.parametrize("name", list(STAGE3_FILES))
def test_stage3_file_has_no_wp_content_links(name):
    path = CONTENT_DIR / f"{name}.json"
    assert path.is_file(), f"{path} is missing"
    assert "wp-content" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", list(STAGE3_FILES))
def test_stage3_file_titles_are_filled_in_both_languages(name):
    for obj in _stage3_objects(name):
        base = TITLE_FIELD[obj["model"]]
        for lang in ("sr", "en"):
            value = obj["fields"].get(f"{base}_{lang}")
            assert isinstance(value, str)
            assert value.strip(), f"{obj['model']} pk={obj['pk']}: {base}_{lang} is empty"


@pytest.mark.parametrize("name", list(STAGE3_FILES))
def test_stage3_file_slugs_are_latin_and_unique_per_model(name):
    data = _stage3_objects(name)
    for label in STAGE3_FILES[name]:
        slugs = [o["fields"].get("slug", "") for o in data if o["model"] == label]
        assert all(SLUG_RE.fullmatch(s) for s in slugs), f"{label}: bad slug in {slugs}"
        assert len(slugs) == len(set(slugs)), f"{label}: duplicate slugs"
    if name == "events":
        assert "arhiva" not in {o["fields"]["slug"] for o in data}


def test_events_file_uids_are_unique_uuid4_strings():
    uids = [o["fields"].get("uid") for o in _stage3_objects("events")]
    assert all(isinstance(u, str) for u in uids)
    parsed = [uuid.UUID(u) for u in uids]
    assert all(p.version == 4 for p in parsed)
    assert len(set(uids)) == len(uids)


@pytest.mark.parametrize(
    ("name", "label", "fields"),
    [
        ("events", "events.event", ["created_at", "updated_at", "starts_at", "ends_at"]),
        ("blog", "blog.post", ["created_at", "updated_at", "published_at"]),
    ],
    ids=["event", "post"],
)
def test_stage3_file_timestamps_are_iso_8601_utc(name, label, fields):
    for obj in _stage3_objects(name):
        if obj["model"] != label:
            continue
        for field in fields:
            value = obj["fields"].get(field)
            assert isinstance(value, str) and value, f"{label} pk={obj['pk']}: {field} is empty"
            assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z", value), (field, value)


@pytest.mark.parametrize(
    ("name", "label"), [("events", "events.event"), ("blog", "blog.post")], ids=["event", "post"]
)
def test_stage3_file_covers_are_empty_and_status_is_not_draft(name, label):
    for obj in _stage3_objects(name):
        if obj["model"] != label:
            continue
        assert obj["fields"].get("cover", "") == "", obj["pk"]
        assert obj["fields"].get("status") != "draft", obj["pk"]
        allowed = {"published", "cancelled"} if label == "events.event" else {"published"}
        assert obj["fields"]["status"] in allowed


@pytest.mark.parametrize("label", list(HTML_FIELDS), ids=["event", "post"])
def test_stage3_file_html_is_already_clean(label):
    name = "events" if label == "events.event" else "blog"
    for obj in _stage3_objects(name):
        if obj["model"] != label:
            continue
        for base in HTML_FIELDS[label]:
            for lang in ("sr", "en"):
                value = obj["fields"].get(f"{base}_{lang}", "")
                assert sanitize_html(value) == value, f"{label} pk={obj['pk']}: {base}_{lang}"


def test_stage3_post_bodies_are_filled_in_serbian_and_english():
    for obj in _stage3_objects("blog"):
        if obj["model"] == "blog.post":
            for lang in ("sr", "en"):
                assert obj["fields"][f"body_{lang}"].strip(), (obj["pk"], lang)


def test_stage3_real_files_load_on_empty_tables_and_match_the_object_counts(loaded_stage3):
    events = _stage3_objects("events")
    blog = _stage3_objects("blog")
    assert Event.objects.count() == len(events)
    assert Tag.objects.count() == sum(1 for o in blog if o["model"] == "blog.tag")
    assert Post.objects.count() == sum(1 for o in blog if o["model"] == "blog.post")


def test_stage3_loaded_events_are_valid_and_end_after_they_start(loaded_stage3):
    for event in Event.objects.all():
        event.full_clean()
        assert event.ends_at > event.starts_at
        assert event.status in {"published", "cancelled"}
        assert not event.cover


def test_stage3_loaded_posts_are_valid_and_have_no_cover(loaded_stage3):
    for post in Post.objects.all():
        post.full_clean()
        assert post.status == "published"
        assert not post.cover
    for tag in Tag.objects.all():
        tag.full_clean()
