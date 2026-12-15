"""Admin of events and blog: lists, forms, validation, slugs, sanitizing, covers
(spec stage-3, 6.2; AC-16, AC-17). Time is frozen at NOW (2026-11-20 12:00 Belgrade).
"""

import io
import re

import pytest
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from modeltranslation.utils import build_css_class
from PIL import Image

from apps.blog.models import Post, Tag
from apps.events.models import Event
from tests.admin_helpers import assert_yes_no_cells
from tests.blog_factories import make_post, make_tag
from tests.events_factories import attach_cover, bg, make_event
from tests.html_helpers import parse
from tests.society_factories import image_bytes

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now"),
]

# The attribute (or class) that marks the rich-text editor widget on its <textarea>.
# Observed in the rendered admin form: django-prose-editor sets this attribute on the <textarea>.
EDITOR_WIDGET_MARKER = "data-django-prose-editor-configurable"

MAX_BYTES = 5 * 1024 * 1024
TABS_SCRIPT = "modeltranslation/js/tabbed_translation_fields.js"

EVENT_COLUMNS = ["title", "kind", "starts_at", "status", "has_cover"]
POST_COLUMNS = ["title", "kind", "status", "published_at", "is_visible", "author_name"]
TAG_COLUMNS = ["name", "slug", "post_count"]


def event_payload(**overrides):
    data = {
        "title_sr": "Предавање: Марс",
        "title_en": "Lecture: Mars",
        "slug": "",
        "kind": "lecture",
        "status": "published",
        "starts_at_0": "2026-12-05",
        "starts_at_1": "19:00:00",
        "ends_at_0": "2026-12-05",
        "ends_at_1": "21:00:00",
        "location_sr": "",
        "location_en": "",
        "price_rsd": "",
        "price_note_sr": "",
        "price_note_en": "",
        "registration_url": "",
        "summary_sr": "",
        "summary_en": "",
        "description_sr": "",
        "description_en": "",
        "cover_alt_sr": "",
        "cover_alt_en": "",
    }
    data.update(overrides)
    return data


def post_payload(**overrides):
    data = {
        "title_sr": "Ђачка школа",
        "title_en": "Student school",
        "slug": "",
        "kind": "news",
        "status": "published",
        "published_at_0": "2026-11-20",
        "published_at_1": "10:00:00",
        "author_name_sr": "",
        "author_name_en": "",
        "excerpt_sr": "",
        "excerpt_en": "",
        "body_sr": "<p>Текст</p>",
        "body_en": "",
        "cover_alt_sr": "",
        "cover_alt_en": "",
        # The observation photos inline (stage R4): the management form of an empty formset.
        "observation_photos-TOTAL_FORMS": "0",
        "observation_photos-INITIAL_FORMS": "0",
        "observation_photos-MIN_NUM_FORMS": "0",
        "observation_photos-MAX_NUM_FORMS": "12",
    }
    data.update(overrides)
    return data


def _form_errors(response):
    assert response.status_code == 200, "expected the form to be shown again with errors"
    return response.context["adminform"].form.errors


def _has_marker(node) -> bool:
    return (
        EDITOR_WIDGET_MARKER in node.attrs
        or EDITOR_WIDGET_MARKER in (node.get("class") or "").split()
    )


def _textarea(root, name):
    found = [n for n in root.find_all(tag="textarea") if n.get("name") == name]
    assert len(found) == 1, f"expected one <textarea name={name}>, got {len(found)}"
    return found[0]


# --- AC-16: lists -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url_name", "columns"),
    [
        ("admin:events_event_changelist", EVENT_COLUMNS),
        ("admin:blog_post_changelist", POST_COLUMNS),
        ("admin:blog_tag_changelist", TAG_COLUMNS),
    ],
    ids=["event", "post", "tag"],
)
def test_changelist_with_records_returns_200_and_configured_columns(
    admin_client, url_name, columns
):
    tag = make_tag()
    make_event()
    make_post(tags=[tag])
    r = admin_client.get(reverse(url_name))
    assert r.status_code == 200
    shown = [c for c in r.context["cl"].list_display if c != "action_checkbox"]
    # Stage R4 adds the observing night and the author to the columns of posts (the position
    # is not specified): the columns of stage 3 keep their order.
    assert [c for c in shown if c in columns] == columns
    assert len(shown) == len(columns) + (2 if "is_visible" in columns else 0)


def test_changelist_filters_and_search_fields_match_the_spec(admin_client):
    event_cl = admin_client.get(reverse("admin:events_event_changelist")).context["cl"]
    post_cl = admin_client.get(reverse("admin:blog_post_changelist")).context["cl"]
    assert list(event_cl.model_admin.list_filter) == ["kind", "status"]
    assert list(event_cl.model_admin.search_fields) == ["title_sr", "title_en", "slug"]
    assert event_cl.model_admin.date_hierarchy == "starts_at"
    # Stage R4 adds one class-based filter ("observation"); the three of stage 3 keep their order.
    filters = list(post_cl.model_admin.list_filter)
    assert [f for f in filters if isinstance(f, str)] == ["kind", "status", "tags"]
    assert len(filters) == 4
    assert list(post_cl.model_admin.search_fields) == ["title_sr", "title_en", "slug"]
    assert post_cl.model_admin.date_hierarchy == "published_at"


def test_event_changelist_search_by_slug_and_title_finds_only_matching_event(admin_client):
    make_event(title_sr="Предавање о Марсу", slug="mars-1")
    make_event(title_sr="Посматрање Јупитера", slug="jupiter-1")
    url = reverse("admin:events_event_changelist")
    by_title = admin_client.get(url, {"q": "Марсу"}).context["cl"].result_list
    by_slug = admin_client.get(url, {"q": "jupiter-1"}).context["cl"].result_list
    assert [e.slug for e in by_title] == ["mars-1"]
    assert [e.slug for e in by_slug] == ["jupiter-1"]


def test_event_changelist_has_cover_column_value_true_with_cover_false_without(admin_client):
    with_cover = make_event(title_sr="Са насловном")
    attach_cover(with_cover)
    make_event(title_sr="Без насловне")
    response = admin_client.get(reverse("admin:events_event_changelist"))
    assert_yes_no_cells(
        response, "has_cover", "title_sr", {"Са насловном": True, "Без насловне": False}
    )


def test_post_changelist_is_visible_column_value_true_for_published_false_for_future(admin_client):
    from datetime import timedelta

    from tests.events_factories import NOW

    make_post(title_sr="Видљива")
    make_post(title_sr="Будућа", published_at=NOW + timedelta(days=3))
    response = admin_client.get(reverse("admin:blog_post_changelist"))
    assert_yes_no_cells(response, "is_visible", "title_sr", {"Видљива": True, "Будућа": False})


def test_tag_changelist_post_count_column_counts_posts_of_the_tag(admin_client):
    tag = make_tag()
    make_post(tags=[tag])
    make_post(tags=[tag])
    root = parse(admin_client.get(reverse("admin:blog_tag_changelist")).content.decode())
    cells = [c for c in root.find_all(tag="td") if "field-post_count" in (c.get("class") or "")]
    assert [c.text for c in cells] == ["2"]


def test_post_form_tags_are_chosen_through_autocomplete(admin_client):
    make_tag(name_sr="Марс", name_en="Mars")
    r = admin_client.get(
        reverse("admin:autocomplete"),
        {"app_label": "blog", "model_name": "post", "field_name": "tags", "term": "Мар"},
    )
    assert r.status_code == 200
    assert [item["text"] for item in r.json()["results"]] == ["Марс"]


def test_anonymous_cannot_open_events_and_blog_admin(client):
    for name in ("admin:events_event_changelist", "admin:blog_post_changelist"):
        r = client.get(reverse(name))
        assert r.status_code == 302
        assert "login" in r["Location"]


# --- AC-16: forms -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url_name", "translated", "editors"),
    [
        (
            "admin:events_event_add",
            ["title", "location", "price_note", "summary", "description", "cover_alt"],
            ["description"],
        ),
        (
            "admin:blog_post_add",
            ["title", "author_name", "excerpt", "body", "cover_alt"],
            ["body"],
        ),
        ("admin:blog_tag_add", ["name"], []),
    ],
    ids=["event", "post", "tag"],
)
def test_add_form_has_language_tabs_and_editor_widgets_only_on_html_fields(
    admin_client, url_name, translated, editors
):
    r = admin_client.get(reverse(url_name))
    assert r.status_code == 200
    html = r.content.decode()
    root = parse(html)
    assert TABS_SCRIPT in html
    controls = {
        n.get("name"): n for n in root.descendants() if n.tag in {"input", "textarea", "select"}
    }
    for field in translated:
        for lang in ("sr", "en"):
            node = controls[f"{field}_{lang}"]
            classes = (node.get("class") or "").split()
            assert {"mt", build_css_class(f"{field}_{lang}", "mt-field")} <= set(classes)
            assert ("mt-default" in classes) is (lang == "sr")
            assert _has_marker(node) is (field in editors), f"{field}_{lang}"
    for field in editors:
        assert _textarea(root, f"{field}_sr").tag == "textarea"
        assert _textarea(root, f"{field}_en").tag == "textarea"


def test_event_form_shows_readonly_values_and_labels_without_inputs(admin_client):
    event = make_event()
    admin_client.cookies["django_language"] = "en"
    r = admin_client.get(reverse("admin:events_event_change", args=[event.pk]))
    html = r.content.decode()
    root = parse(html)
    names = {n.get("name") for n in root.descendants() if n.tag in {"input", "textarea", "select"}}
    assert not {"uid", "sequence", "created_at", "updated_at"} & names
    assert str(event.uid) in root.text
    assert "Calendar ID" in root.text
    assert "Revision" in root.text


def test_event_form_has_split_datetime_inputs_for_starts_and_ends(admin_client):
    root = parse(admin_client.get(reverse("admin:events_event_add")).content.decode())
    ids = {n.get("id") for n in root.descendants() if n.get("id")}
    assert {"id_starts_at_0", "id_starts_at_1", "id_ends_at_0", "id_ends_at_1"} <= ids


# --- AC-16: event POST ------------------------------------------------------------------------


def test_event_add_valid_post_saves_local_belgrade_time_as_utc(admin_client):
    r = admin_client.post(reverse("admin:events_event_add"), event_payload())
    assert r.status_code == 302
    event = Event.objects.get()
    assert event.starts_at == bg(2026, 12, 5, 19)
    assert event.ends_at == bg(2026, 12, 5, 21)
    assert (event.starts_at.hour, event.ends_at.hour) == (18, 20)  # winter: UTC+1


def test_event_add_summer_local_time_is_stored_with_two_hour_offset(admin_client):
    payload = event_payload(starts_at_0="2027-03-28", ends_at_0="2027-03-28", ends_at_1="21:00:00")
    assert admin_client.post(reverse("admin:events_event_add"), payload).status_code == 302
    event = Event.objects.get()
    assert (event.starts_at.hour, event.ends_at.hour) == (17, 19)


@pytest.mark.parametrize(
    ("ends_0", "ends_1"),
    [("2026-12-05", "19:00:00"), ("2026-12-05", "18:00:00"), ("2026-12-04", "21:00:00")],
    ids=["ends-equal-to-starts", "ends-before-starts", "ends-day-before"],
)
def test_event_add_ends_not_after_starts_is_form_error_and_creates_nothing(
    admin_client, ends_0, ends_1
):
    r = admin_client.post(
        reverse("admin:events_event_add"), event_payload(ends_at_0=ends_0, ends_at_1=ends_1)
    )
    assert _form_errors(r)
    assert Event.objects.count() == 0


@pytest.mark.parametrize(
    ("starts_0", "starts_1", "ends_1"),
    [("2026-03-29", "02:30:00", "04:00:00"), ("2026-10-25", "02:30:00", "04:00:00")],
    ids=["nonexistent-time-dst-start", "ambiguous-time-dst-end"],
)
def test_event_add_local_time_in_dst_change_is_form_error(admin_client, starts_0, starts_1, ends_1):
    payload = event_payload(
        starts_at_0=starts_0, starts_at_1=starts_1, ends_at_0=starts_0, ends_at_1=ends_1
    )
    errors = _form_errors(admin_client.post(reverse("admin:events_event_add"), payload))
    assert "starts_at" in errors
    assert Event.objects.count() == 0


def test_event_add_empty_slug_is_filled_from_title_and_local_start_date(admin_client):
    payload = event_payload(starts_at_0="2027-03-28", ends_at_0="2027-03-28")
    assert admin_client.post(reverse("admin:events_event_add"), payload).status_code == 302
    assert Event.objects.get().slug == "predavanje-mars-2027-03-28"


def test_event_add_reserved_slug_arhiva_is_form_error(admin_client):
    errors = _form_errors(
        admin_client.post(reverse("admin:events_event_add"), event_payload(slug="arhiva"))
    )
    assert "slug" in errors
    assert Event.objects.count() == 0


def test_event_add_slug_with_unsafe_characters_is_form_error(admin_client):
    errors = _form_errors(
        admin_client.post(reverse("admin:events_event_add"), event_payload(slug="a b/c"))
    )
    assert "slug" in errors


def test_event_add_unsafe_registration_url_is_form_error(admin_client):
    errors = _form_errors(
        admin_client.post(
            reverse("admin:events_event_add"), event_payload(registration_url="javascript:alert(1)")
        )
    )
    assert "registration_url" in errors


def test_event_add_description_is_sanitized_in_database(admin_client):
    payload = event_payload(
        description_sr="<p>a</p><script>x</script>", description_en='<p onclick="y()">b</p>'
    )
    assert admin_client.post(reverse("admin:events_event_add"), payload).status_code == 302
    event = Event.objects.get()
    assert event.description_sr == "<p>a</p>"
    assert event.description_en == "<p>b</p>"


def test_event_change_of_time_through_admin_raises_sequence(admin_client):
    event = make_event(slug="dogadjaj")
    payload = event_payload(
        title_sr=event.title_sr, slug="dogadjaj", starts_at_0="2026-12-06", ends_at_0="2026-12-06"
    )
    r = admin_client.post(reverse("admin:events_event_change", args=[event.pk]), payload)
    assert r.status_code == 302
    event.refresh_from_db()
    assert event.sequence == 1
    assert event.starts_at == bg(2026, 12, 6, 19)


# --- AC-16: post and tag POST -----------------------------------------------------------------


def test_post_add_body_is_sanitized_in_database(admin_client):
    payload = post_payload(body_sr="<p>a</p><script>x</script>")
    assert admin_client.post(reverse("admin:blog_post_add"), payload).status_code == 302
    assert Post.objects.get().body_sr == "<p>a</p>"


def test_post_add_empty_slug_is_filled_from_title(admin_client):
    assert admin_client.post(reverse("admin:blog_post_add"), post_payload()).status_code == 302
    assert Post.objects.get().slug == "djacka-skola"


def test_post_add_saves_tags_and_publication_time_in_belgrade_time(admin_client):
    tag = make_tag()
    payload = post_payload(tags=[tag.pk])
    assert admin_client.post(reverse("admin:blog_post_add"), payload).status_code == 302
    post = Post.objects.get()
    assert list(post.tags.all()) == [tag]
    assert post.published_at == bg(2026, 11, 20, 10)


def test_post_add_without_serbian_body_is_form_error(admin_client):
    errors = _form_errors(
        admin_client.post(reverse("admin:blog_post_add"), post_payload(body_sr=""))
    )
    assert "body_sr" in errors
    assert Post.objects.count() == 0


def test_tag_add_empty_slug_is_filled_from_name(admin_client):
    payload = {"name_sr": "Марс", "name_en": "Mars", "slug": ""}
    assert admin_client.post(reverse("admin:blog_tag_add"), payload).status_code == 302
    assert Tag.objects.get().slug == "mars"


# --- AC-17: covers ----------------------------------------------------------------------------

MODELS = {
    "event": {
        "model": Event,
        "add": "admin:events_event_add",
        "change": "admin:events_event_change",
        "delete": "admin:events_event_delete",
        "changelist": "admin:events_event_changelist",
        "folder": "events",
        "payload": event_payload,
        "make": lambda **kw: make_event(**kw),
    },
    "post": {
        "model": Post,
        "add": "admin:blog_post_add",
        "change": "admin:blog_post_change",
        "delete": "admin:blog_post_delete",
        "changelist": "admin:blog_post_changelist",
        "folder": "blog",
        "payload": post_payload,
        "make": lambda **kw: make_post(**kw),
    },
}
BOTH = pytest.mark.parametrize("kind", ["event", "post"])


def _upload(admin_client, kind, upload, **extra):
    spec = MODELS[kind]
    payload = spec["payload"](cover=upload, cover_credit="Test Author", **extra)
    return admin_client.post(reverse(spec["add"]), payload)


def _jpeg_with_exif() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "TestCamCo"
    exif[0x0110] = "TestCam 9000"
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (44.0, 49.0, 24.0)
    gps[3] = "E"
    gps[4] = (20.0, 27.0, 1.0)
    buffer = io.BytesIO()
    Image.new("RGB", (10, 8), (10, 120, 200)).save(buffer, format="JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def _png_over_limit() -> bytes:
    return image_bytes("PNG") + b"\0" * (MAX_BYTES + 1)


@BOTH
def test_cover_png_upload_saves_uuid_name_and_dimensions(admin_client, kind):
    upload = SimpleUploadedFile("Moja afisa.png", image_bytes("PNG", (10, 8)), "image/png")
    assert _upload(admin_client, kind, upload).status_code == 302
    obj = MODELS[kind]["model"].objects.get()
    assert re.fullmatch(rf"{MODELS[kind]['folder']}/[0-9a-f]{{32}}\.png", obj.cover.name)
    assert (obj.cover_width, obj.cover_height) == (10, 8)


@BOTH
def test_cover_jpeg_upload_strips_exif_and_gps(admin_client, kind):
    upload = SimpleUploadedFile("camera.jpg", _jpeg_with_exif(), "image/jpeg")
    assert _upload(admin_client, kind, upload).status_code == 302
    obj = MODELS[kind]["model"].objects.get()
    with obj.cover.open("rb") as stored:
        exif = Image.open(io.BytesIO(stored.read())).getexif()
    assert 0x010F not in exif
    assert 0x0110 not in exif
    assert not exif.get_ifd(0x8825)


@BOTH
@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("anim.gif", image_bytes("GIF")),
        ("big.png", _png_over_limit()),
        ("vector.svg", b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="8"/>'),
        ("fake.png", b"plain text, not an image"),
    ],
    ids=["gif", "over-5mb", "svg", "text-named-png"],
)
def test_cover_invalid_upload_is_form_error_and_saves_nothing(
    admin_client, kind, filename, content
):
    r = _upload(admin_client, kind, SimpleUploadedFile(filename, content))
    assert "cover" in _form_errors(r)
    assert MODELS[kind]["model"].objects.count() == 0


@BOTH
def test_cover_replacement_deletes_old_file_and_keeps_new(
    admin_client, django_capture_on_commit_callbacks, kind
):
    spec = MODELS[kind]
    obj = spec["make"]()
    old = attach_cover(obj)
    assert default_storage.exists(old)
    payload = spec["payload"](
        title_sr=obj.title_sr,
        slug=obj.slug,
        cover=SimpleUploadedFile("new.png", image_bytes("PNG", (12, 9))),
        cover_credit="Test Author",
    )
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(reverse(spec["change"], args=[obj.pk]), payload)
    assert r.status_code == 302
    obj.refresh_from_db()
    assert obj.cover.name != old
    assert not default_storage.exists(old)
    assert default_storage.exists(obj.cover.name)


@BOTH
def test_cover_rejected_replacement_keeps_old_file(
    admin_client, django_capture_on_commit_callbacks, kind
):
    spec = MODELS[kind]
    obj = spec["make"]()
    old = attach_cover(obj)
    payload = spec["payload"](
        title_sr=obj.title_sr, slug=obj.slug, cover=SimpleUploadedFile("bad.png", b"not an image")
    )
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(reverse(spec["change"], args=[obj.pk]), payload)
    assert "cover" in _form_errors(r)
    obj.refresh_from_db()
    assert obj.cover.name == old
    assert default_storage.exists(old)


@BOTH
def test_cover_clear_checkbox_deletes_file(admin_client, django_capture_on_commit_callbacks, kind):
    spec = MODELS[kind]
    obj = spec["make"]()
    old = attach_cover(obj)
    payload = spec["payload"](title_sr=obj.title_sr, slug=obj.slug, **{"cover-clear": "on"})
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(reverse(spec["change"], args=[obj.pk]), payload)
    assert r.status_code == 302
    obj.refresh_from_db()
    assert not obj.cover
    assert not default_storage.exists(old)


@BOTH
def test_record_deletion_deletes_cover_file(admin_client, django_capture_on_commit_callbacks, kind):
    spec = MODELS[kind]
    obj = spec["make"]()
    old = attach_cover(obj)
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(reverse(spec["delete"], args=[obj.pk]), {"post": "yes"})
    assert r.status_code == 302
    assert spec["model"].objects.count() == 0
    assert not default_storage.exists(old)


@BOTH
def test_bulk_delete_in_changelist_deletes_all_cover_files(
    admin_client, django_capture_on_commit_callbacks, kind
):
    spec = MODELS[kind]
    objects = [spec["make"](title_sr=label) for label in ("Први", "Други")]
    names = [attach_cover(o) for o in objects]
    assert names[0] != names[1]
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(
            reverse(spec["changelist"]),
            {
                "action": "delete_selected",
                "_selected_action": [o.pk for o in objects],
                "post": "yes",
            },
        )
    assert r.status_code == 302
    assert spec["model"].objects.count() == 0
    assert all(not default_storage.exists(n) for n in names)


@BOTH
def test_deleting_record_without_cover_does_not_fail(
    admin_client, django_capture_on_commit_callbacks, kind
):
    spec = MODELS[kind]
    obj = spec["make"]()
    with django_capture_on_commit_callbacks(execute=True):
        r = admin_client.post(reverse(spec["delete"], args=[obj.pk]), {"post": "yes"})
    assert r.status_code == 302
    assert spec["model"].objects.count() == 0


@BOTH
def test_cover_upload_without_an_author_is_refused_on_the_credit_field(admin_client, kind):
    """A cover needs an author (demo content spec, AC-2, AC-32): nothing is saved without it."""
    spec = MODELS[kind]
    payload = spec["payload"](cover=SimpleUploadedFile("c.png", image_bytes("PNG"), "image/png"))
    r = admin_client.post(reverse(spec["add"]), payload)
    assert "cover_credit" in _form_errors(r)
    assert spec["model"].objects.count() == 0
