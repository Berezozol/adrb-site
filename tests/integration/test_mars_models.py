"""`MarsPhoto`, its migration and `store_rover_photos` (spec stage-5, 6.1, 6.5; AC-1, AC-2, AC-3,
AC-10, section 12.3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from django.apps import apps
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.utils import translation

from apps.mars.models import MarsPhoto, Rover
from apps.mars.services import StoreResult, store_rover_photos
from tests.mars_factories import (
    C,
    P,
    accepted_from,
    attach_preview,
    load_photos,
    make_m1,
    make_photo,
    utc,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]

T0 = utc(2026, 11, 22, 9)
T1 = T0 + timedelta(hours=3)


# --- AC-1: migration ---------------------------------------------------------------------------


def _tables() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.table_names(cursor))


def _columns() -> set[str]:
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, "mars_marsphoto")
    return {column.name for column in description}


def _constraints() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.get_constraints(cursor, "mars_marsphoto"))


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_preview_small_migration_is_reversible_and_can_be_applied_again():
    """AC-A7: the migration of `preview_small` rolls back and forward, the rows survive."""
    graph = MigrationExecutor(connection).loader.graph
    (leaf,) = graph.leaf_nodes("mars")
    (parent,) = graph.node_map[leaf].parents
    assert "preview_small" in _columns()
    photo = make_photo(1)
    try:
        call_command("migrate", "mars", parent[1], verbosity=0)
        assert "preview_small" not in _columns()
        assert "mars_photo_small_needs_preview" not in _constraints()
        assert MarsPhoto.objects.filter(api_id=1).exists()
    finally:
        call_command("migrate", verbosity=0)
    assert "preview_small" in _columns()
    assert "mars_photo_small_needs_preview" in _constraints()
    restored = MarsPhoto.objects.get(api_id=1)
    assert restored.preview.name == photo.preview.name
    assert restored.preview_small.name == ""


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrate_mars_zero_drops_the_table_and_migrate_restores_it():
    assert "mars_marsphoto" in _tables()
    try:
        call_command("migrate", "mars", "zero", verbosity=0)
        assert "mars_marsphoto" not in _tables()
    finally:
        call_command("migrate", verbosity=0)
    assert "mars_marsphoto" in _tables()


def test_makemigrations_check_reports_no_missing_migrations():
    call_command("makemigrations", check=True, dry_run=True, verbosity=0)


def test_order_index_exists_in_the_database():
    with connection.cursor() as cursor:
        constraints = connection.introspection.get_constraints(cursor, "mars_marsphoto")
    assert "mars_photo_rover_order_ix" in constraints
    assert constraints["mars_photo_rover_order_ix"]["columns"] == [
        "rover",
        "sol",
        "taken_at",
        "api_id",
    ]


# --- AC-2: constraints -------------------------------------------------------------------------


def _fails(constraint: str, **fields) -> None:
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        make_photo(**fields)
    assert constraint in str(caught.value)


def test_credit_empty_violates_mars_photo_credit_nonempty():
    _fails("mars_photo_credit_nonempty", api_id=1, credit="")


def test_api_id_duplicate_is_refused():
    make_photo(1)
    with pytest.raises(IntegrityError), transaction.atomic():
        make_photo(1, C)
    assert MarsPhoto.objects.count() == 1


def test_rover_spirit_violates_mars_photo_rover_valid():
    _fails("mars_photo_rover_valid", api_id=1, rover="spirit")


def test_preview_without_width_violates_mars_photo_preview_dims():
    photo = make_photo(1)
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        MarsPhoto.objects.filter(pk=photo.pk).update(preview_width=None)
    assert "mars_photo_preview_dims" in str(caught.value)


def test_preview_empty_with_sizes_violates_mars_photo_preview_dims():
    photo = make_photo(1)
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        MarsPhoto.objects.filter(pk=photo.pk).update(preview="")
    assert "mars_photo_preview_dims" in str(caught.value)


def test_preview_empty_and_sizes_null_is_saved():
    photo = make_photo(1, preview=False)
    photo.refresh_from_db()
    assert (photo.preview, photo.preview_width, photo.preview_height) == ("", None, None)
    assert photo.has_preview is False


def test_preview_with_both_sizes_is_saved_and_has_a_preview():
    photo = make_photo(1)
    photo.refresh_from_db()
    assert photo.has_preview is True
    assert (photo.preview_width, photo.preview_height) == (800, 600)


def test_small_preview_without_a_main_preview_violates_mars_photo_small_needs_preview():
    photo = make_photo(1, preview=False)
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        MarsPhoto.objects.filter(pk=photo.pk).update(preview_small="mars/perseverance/1-400.webp")
    assert "mars_photo_small_needs_preview" in str(caught.value)


def test_preview_with_a_small_one_is_saved_and_a_row_without_small_is_valid():
    with_small = make_photo(1, small=True)
    legacy = make_photo(2)
    with_small.refresh_from_db()
    legacy.refresh_from_db()
    assert with_small.preview_small.name == "mars/perseverance/1-400.webp"
    assert legacy.preview_small.name == ""
    assert legacy.has_preview is True


# --- model details -----------------------------------------------------------------------------


def test_str_is_rover_id_sol_and_camera():
    photo = make_photo(1723130, P, sol=2032, camera_code="SKYCAM")
    assert str(photo) == "perseverance 1723130 sol 2032 SKYCAM"


def test_rover_choices_are_the_two_rovers_in_order():
    assert [value for value, _ in Rover.choices] == ["perseverance", "curiosity"]


@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("https://mars.nasa.gov/x", "https://mars.nasa.gov/x"),
        ("http://mars.nasa.gov/x", "http://mars.nasa.gov/x"),
        ("javascript:alert(1)", ""),
        ("ftp://x", ""),
        ("", ""),
    ],
    ids=["https", "http", "javascript", "ftp", "empty"],
)
def test_nasa_url_returns_only_http_links(link, expected):
    assert make_photo(1, source_link=link).nasa_url == expected


def test_default_ordering_is_rover_then_sol_taken_at_and_api_id_descending():
    make_m1()
    rows = list(MarsPhoto.objects.values_list("rover", "api_id"))
    curiosity = [i for r, i in rows if r == C]
    perseverance = [i for r, i in rows if r == P]
    # the rover column sorts alphabetically: curiosity first
    assert [r for r, _ in rows] == [C] * len(curiosity) + [P] * len(perseverance)
    assert curiosity == [201, 202, 203, 204, 205, 206]
    # sol DESC, then taken_at DESC: 107/108 (sol 2033), 101/102 (2032), 109/103 (2031), 104/105
    assert perseverance == [107, 108, 101, 102, 109, 103, 104, 105]


def test_preview_path_is_built_from_rover_and_api_id_not_from_the_upload_name():
    photo = make_photo(1723130, preview=False)
    name = attach_preview(photo, small=True)
    assert name == "mars/perseverance/1723130.webp"
    assert photo.preview_small.name == "mars/perseverance/1723130-400.webp"
    assert default_storage.exists("mars/perseverance/1723130.webp")
    assert default_storage.exists("mars/perseverance/1723130-400.webp")


def test_app_verbose_name_follows_the_language():
    config = apps.get_app_config("mars")
    with translation.override("sr"):
        assert str(config.verbose_name) == "Марс"
    with translation.override("en"):
        assert str(config.verbose_name) == "Mars"


def test_admin_index_in_serbian_lists_the_section_mars(admin_client):
    admin_client.cookies["django_language"] = "sr"
    html = admin_client.get("/admin/").content.decode()
    assert "Марс" in html


# --- section 12.3: files go away with the row --------------------------------------------------


def test_deleting_a_row_removes_its_preview_file_after_commit(django_capture_on_commit_callbacks):
    photo = make_photo(7, preview=False)
    name = attach_preview(photo)
    with django_capture_on_commit_callbacks(execute=True):
        photo.delete()
    assert not default_storage.exists(name)


def test_deleting_a_row_removes_both_preview_files_after_commit(django_capture_on_commit_callbacks):
    """AC-A5."""
    photo = make_photo(7, preview=False)
    name = attach_preview(photo, small=True)
    small_name = photo.preview_small.name
    assert default_storage.exists(name) and default_storage.exists(small_name)
    with django_capture_on_commit_callbacks(execute=True):
        photo.delete()
    assert not default_storage.exists(name)
    assert not default_storage.exists(small_name)


def test_both_files_are_kept_until_the_transaction_commits(django_capture_on_commit_callbacks):
    photo = make_photo(7, preview=False)
    name = attach_preview(photo, small=True)
    small_name = photo.preview_small.name
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        photo.delete()
        assert default_storage.exists(name)
        assert default_storage.exists(small_name)
    for callback in callbacks:
        callback()
    assert not default_storage.exists(name)
    assert not default_storage.exists(small_name)


def test_queryset_delete_removes_both_files_of_each_row_and_keeps_the_others(
    django_capture_on_commit_callbacks,
):
    doomed = [make_photo(n, preview=False) for n in (7, 8)]
    kept = make_photo(9, preview=False)
    for photo in (*doomed, kept):
        attach_preview(photo, small=True)
    gone = [f.name for p in doomed for f in (p.preview, p.preview_small)]
    with django_capture_on_commit_callbacks(execute=True):
        MarsPhoto.objects.filter(api_id__in=[7, 8]).delete()
    assert not any(default_storage.exists(n) for n in gone)
    assert default_storage.exists(kept.preview.name)
    assert default_storage.exists(kept.preview_small.name)


def test_deleting_a_legacy_row_without_a_small_preview_removes_its_one_file(
    django_capture_on_commit_callbacks,
):
    photo = make_photo(7, preview=False)
    name = attach_preview(photo)
    assert photo.preview_small.name == ""
    with django_capture_on_commit_callbacks(execute=True):
        photo.delete()
    assert not default_storage.exists(name)


def test_queryset_delete_removes_the_preview_files(django_capture_on_commit_callbacks):
    names = [attach_preview(make_photo(n, preview=False)) for n in (7, 8)]
    kept = attach_preview(make_photo(9, preview=False))
    with django_capture_on_commit_callbacks(execute=True):
        MarsPhoto.objects.filter(api_id__in=[7, 8]).delete()
    assert not any(default_storage.exists(n) for n in names)
    assert default_storage.exists(kept)


def test_the_file_is_kept_until_the_transaction_commits(django_capture_on_commit_callbacks):
    photo = make_photo(7, preview=False)
    name = attach_preview(photo)
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        photo.delete()
        assert default_storage.exists(name)
    assert callbacks
    for callback in callbacks:
        callback()
    assert not default_storage.exists(name)


def test_deleting_a_row_without_preview_is_fine(django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        make_photo(7, preview=False).delete()
    assert MarsPhoto.objects.count() == 0


# --- AC-10: store_rover_photos -----------------------------------------------------------------


def test_store_recorded_page_creates_fifty_rows_with_the_fields_of_the_model():
    result = store_rover_photos(P, accepted_from(P), T0)
    assert result == StoreResult(created=50, updated=0, removed=0)
    assert MarsPhoto.objects.filter(rover=P).count() == 50
    raw = load_photos(P)["items"][0]
    row = MarsPhoto.objects.get(api_id=1723130)
    assert row.rover == P
    assert row.sol == 2032
    assert row.earth_date.isoformat() == "2026-11-07"
    assert row.taken_at == datetime(2026, 11, 7, 11, 12, 25, tzinfo=UTC)
    assert (row.camera_code, row.camera_name) == ("SKYCAM", "MEDA Skycam")
    assert row.credit == "NASA/JPL-Caltech/CAB"
    assert row.image_url == raw["images"]["medium"]
    assert row.full_image_url == raw["img_src"]
    assert row.source_link == raw["source"]["link"]
    assert row.fetched_at == T0
    assert not row.preview
    assert (row.preview_width, row.preview_height) == (None, None)
    assert row.is_hidden is False


def test_store_curiosity_uses_the_full_image_as_the_preview_source():
    store_rover_photos(C, accepted_from(C), T0)
    raw = load_photos(C)["items"][0]
    row = MarsPhoto.objects.get(api_id=raw["id"])
    assert row.image_url == raw["img_src"] == row.full_image_url


def test_store_same_set_again_updates_everything_and_keeps_hidden_and_preview():
    store_rover_photos(P, accepted_from(P), T0)
    hidden = MarsPhoto.objects.get(api_id=1723130)
    hidden.is_hidden = True
    hidden.save()
    prepared = MarsPhoto.objects.get(api_id=2)
    name = attach_preview(prepared, (640, 480))

    result = store_rover_photos(P, accepted_from(P), T1)

    assert result == StoreResult(created=0, updated=50, removed=0)
    assert MarsPhoto.objects.count() == 50
    assert set(MarsPhoto.objects.values_list("fetched_at", flat=True)) == {T1}
    assert MarsPhoto.objects.get(api_id=1723130).is_hidden is True
    prepared.refresh_from_db()
    assert (prepared.preview.name, prepared.preview_width, prepared.preview_height) == (
        name,
        640,
        480,
    )


def test_store_changed_set_removes_the_dropped_photos_with_their_files(
    django_capture_on_commit_callbacks,
):
    store_rover_photos(P, accepted_from(P), T0)
    payload = load_photos(P)
    dropped = [item["id"] for item in payload["items"][-10:]]
    names = [attach_preview(MarsPhoto.objects.get(api_id=i)) for i in dropped[:2]]
    kept = attach_preview(MarsPhoto.objects.get(api_id=payload["items"][0]["id"]))
    new = dict(payload["items"][0], id=9_999_999, sol=2033)
    payload["items"] = [new, *payload["items"][:40]]

    with django_capture_on_commit_callbacks(execute=True):
        result = store_rover_photos(P, accepted_from(P, payload), T1)

    assert result == StoreResult(created=1, updated=40, removed=10)
    assert MarsPhoto.objects.count() == 41
    assert not MarsPhoto.objects.filter(api_id__in=dropped).exists()
    assert MarsPhoto.objects.filter(api_id=9_999_999).exists()
    assert not any(default_storage.exists(n) for n in names)
    assert default_storage.exists(kept)


def test_store_changed_preview_source_resets_both_previews_and_deletes_their_files(
    django_capture_on_commit_callbacks,
):
    """AC-A5: a changed frame drops the main and the small preview."""
    store_rover_photos(P, accepted_from(P), T0)
    row = MarsPhoto.objects.get(api_id=1723130)
    name = attach_preview(row, small=True)
    small_name = row.preview_small.name
    payload = load_photos(P)
    medium = payload["items"][0]["images"]["medium"]
    payload["items"][0]["images"]["medium"] = medium.replace("_800.jpg", "_801.jpg")

    with django_capture_on_commit_callbacks(execute=True):
        store_rover_photos(P, accepted_from(P, payload), T1)

    row.refresh_from_db()
    assert row.image_url.endswith("_801.jpg")
    assert not row.preview
    assert not row.preview_small
    assert (row.preview_width, row.preview_height) == (None, None)
    assert not default_storage.exists(name)
    assert not default_storage.exists(small_name)


def test_store_unchanged_source_keeps_both_previews_and_their_files():
    store_rover_photos(P, accepted_from(P), T0)
    row = MarsPhoto.objects.get(api_id=1723130)
    name = attach_preview(row, small=True)
    small_name = row.preview_small.name

    store_rover_photos(P, accepted_from(P), T1)

    row.refresh_from_db()
    assert (row.preview.name, row.preview_small.name) == (name, small_name)
    assert default_storage.exists(name) and default_storage.exists(small_name)


def test_store_dropped_photo_loses_both_files(django_capture_on_commit_callbacks):
    store_rover_photos(P, accepted_from(P), T0)
    payload = load_photos(P)
    dropped = MarsPhoto.objects.get(api_id=payload["items"][-1]["id"])
    attach_preview(dropped, small=True)
    names = [dropped.preview.name, dropped.preview_small.name]
    payload["items"] = payload["items"][:-1]

    with django_capture_on_commit_callbacks(execute=True):
        store_rover_photos(P, accepted_from(P, payload), T1)

    assert not any(default_storage.exists(n) for n in names)


def test_store_does_not_touch_the_other_rover():
    store_rover_photos(C, accepted_from(C), T0)
    payload = load_photos(P)
    payload["items"] = payload["items"][:5]
    store_rover_photos(P, accepted_from(P, payload), T1)
    assert MarsPhoto.objects.filter(rover=C).count() == 50
    assert set(MarsPhoto.objects.filter(rover=C).values_list("fetched_at", flat=True)) == {T0}
    assert MarsPhoto.objects.filter(rover=P).count() == 5
