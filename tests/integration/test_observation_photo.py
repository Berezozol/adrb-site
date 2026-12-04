"""`blog.ObservationPhoto`, slugs of observation posts, migrations and volunteer-group rights
(stage R4: AC-1, AC-4, AC-9, AC-10, AC-12)."""

import io
import re

import pytest
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.db import connection, transaction
from PIL import Image

from apps.blog.models import ObservationPhoto, Post
from apps.core.groups import sync_volunteer_groups
from tests.group_helpers import BOARD_GROUP, EDITOR_GROUP, permissions_of
from tests.observation_factories import (
    make_observation,
    make_photo,
    png_bytes,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_observation_now"),
]


def stored(photo: ObservationPhoto) -> bytes:
    with photo.image.open("rb") as handle:
        return handle.read()


# --- AC-4: saving a photo -----------------------------------------------------------------------


def test_photo_png_is_stored_under_a_random_name_with_its_dimensions():
    photo = make_photo(make_observation(), size=(10, 8))
    assert re.fullmatch(r"blog/observations/[0-9a-f]{32}\.png", photo.image.name)
    photo.refresh_from_db()
    assert (photo.image_width, photo.image_height) == (10, 8)
    assert default_storage.exists(photo.image.name)


def test_photo_original_file_name_is_not_kept():
    photo = ObservationPhoto(post=make_observation(), alt_sr="а", credit_sr="б")
    photo.image.save("Moja slika sa GPS-om.png", ContentFile(png_bytes()), save=False)
    photo.save()
    assert "moja" not in photo.image.name.lower()


def test_photo_jpeg_is_saved_without_exif_and_gps_and_rotated_by_its_orientation():
    photo = make_photo(make_observation(), size=(8, 10), fmt="jpg")
    image = Image.open(io.BytesIO(stored(photo)))
    assert len(image.getexif()) == 0
    assert not image.getexif().get_ifd(0x8825)
    assert image.size == (10, 8)  # orientation 6 turns a portrait 8x10 into a landscape 10x8
    photo.refresh_from_db()
    assert (photo.image_width, photo.image_height) == (10, 8)


def test_photo_has_translatable_texts_and_a_default_order_by_sort_order_then_pk():
    post = make_observation()
    third = make_photo(post, sort_order=2)
    first = make_photo(post, sort_order=0)
    second = make_photo(post, sort_order=0)
    assert list(post.observation_photos.all()) == [first, second, third]
    assert (first.alt_sr, first.alt_en) == ("Месец кроз телескоп", "The Moon through a telescope")
    assert (first.credit_sr, first.credit_en) == ("Марко Марковић", "Marko Marković")


def test_photo_english_text_falls_back_to_serbian_when_empty():
    from django.utils import translation

    photo = make_photo(make_observation(), credit_en="", alt_en="")
    photo.refresh_from_db()
    with translation.override("en"):
        assert (photo.credit, photo.alt) == ("Марко Марковић", "Месец кроз телескоп")


def test_photo_is_deleted_with_its_post():
    post = make_observation()
    make_photo(post)
    make_photo(post)
    post.delete()
    assert ObservationPhoto.objects.count() == 0


def test_photo_has_the_index_of_the_spec():
    assert "blog_obsphoto_post_order_idx" in [i.name for i in ObservationPhoto._meta.indexes]
    assert "blog_post_observed_night_idx" in [i.name for i in Post._meta.indexes]


# --- AC-9: files follow the rows ------------------------------------------------------------------


def test_replacing_the_image_removes_the_old_file_after_commit_and_keeps_the_new(
    django_capture_on_commit_callbacks,
):
    photo = make_photo(make_observation())
    old = photo.image.name
    with django_capture_on_commit_callbacks(execute=True):
        photo.image.save("new.png", ContentFile(png_bytes((12, 9))), save=False)
        photo.save()
    photo.refresh_from_db()
    assert photo.image.name != old
    assert not default_storage.exists(old)
    assert default_storage.exists(photo.image.name)


def test_old_file_of_a_replaced_image_stays_until_the_transaction_commits(
    django_capture_on_commit_callbacks,
):
    photo = make_photo(make_observation())
    old = photo.image.name
    with django_capture_on_commit_callbacks(execute=False):
        photo.image.save("new.png", ContentFile(png_bytes((12, 9))), save=False)
        photo.save()
        assert default_storage.exists(old)


def test_deleting_a_photo_removes_its_file(django_capture_on_commit_callbacks):
    photo = make_photo(make_observation())
    name = photo.image.name
    with django_capture_on_commit_callbacks(execute=True):
        photo.delete()
    assert not default_storage.exists(name)


def test_deleting_a_post_with_three_photos_removes_all_three_files(
    django_capture_on_commit_callbacks,
):
    post = make_observation()
    names = [make_photo(post, sort_order=n).image.name for n in range(3)]
    assert len(set(names)) == 3
    with django_capture_on_commit_callbacks(execute=True):
        post.delete()
    assert [default_storage.exists(n) for n in names] == [False] * 3


def test_a_rolled_back_deletion_keeps_the_file(django_capture_on_commit_callbacks):
    photo = make_photo(make_observation())
    name, pk = photo.image.name, photo.pk
    with (
        django_capture_on_commit_callbacks(execute=True),
        pytest.raises(RuntimeError),
        transaction.atomic(),
    ):
        photo.delete()
        raise RuntimeError("roll back")
    assert default_storage.exists(name)
    assert ObservationPhoto.objects.filter(pk=pk).exists()


def test_saving_a_photo_without_a_new_file_keeps_the_file(django_capture_on_commit_callbacks):
    photo = make_photo(make_observation())
    name = photo.image.name
    with django_capture_on_commit_callbacks(execute=True):
        photo.sort_order = 5
        photo.save()
    photo.refresh_from_db()
    assert photo.image.name == name
    assert default_storage.exists(name)


# --- AC-12: slugs of posts ------------------------------------------------------------------------


def test_slug_generated_from_the_title_posmatranja_skips_the_reserved_word():
    post = Post(title_sr="Посматрања", body_sr="<p>т</p>")
    post.full_clean()
    post.save()
    assert post.slug == "posmatranja-2"


# --- AC-10: rights of the volunteer groups ------------------------------------------------------


def test_editor_group_gets_the_four_rights_on_observation_photos_and_board_the_same():
    sync_volunteer_groups()
    wanted = {f"blog.{a}_observationphoto" for a in ("add", "change", "delete", "view")}
    for name in (EDITOR_GROUP, BOARD_GROUP):
        assert wanted <= permissions_of(Group.objects.get(name=name)), name


def test_groups_have_18_and_45_rights_after_sync():
    assert sync_volunteer_groups() == {EDITOR_GROUP: 18, BOARD_GROUP: 45}


@pytest.mark.parametrize("name", [EDITOR_GROUP, BOARD_GROUP])
def test_no_volunteer_group_has_user_rights_or_rights_on_profiles(name):
    sync_volunteer_groups()
    rights = permissions_of(Group.objects.get(name=name))
    assert not {r for r in rights if r.startswith("auth.")}
    assert not {r for r in rights if r.endswith("_userprofile")}


# --- AC-1: migrations ---------------------------------------------------------------------------


def tables() -> set[str]:
    with connection.cursor() as cursor:
        return set(connection.introspection.table_names(cursor))


def columns(table: str) -> set[str]:
    with connection.cursor() as cursor:
        return {c.name for c in connection.introspection.get_table_description(cursor, table)}


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migration_blog_0001_drops_photos_night_and_author_and_migrate_restores_them():
    assert "blog_observationphoto" in tables()
    assert {"observed_night", "author_id"} <= columns("blog_post")
    try:
        call_command("migrate", "blog", "0001", verbosity=0)
        assert "blog_observationphoto" not in tables()
        assert not {"observed_night", "author_id"} & columns("blog_post")
        assert "blog_post" in tables()
    finally:
        call_command("migrate", verbosity=0)
    assert "blog_observationphoto" in tables()
    assert {"observed_night", "author_id"} <= columns("blog_post")


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migration_core_0004_drops_the_profile_table_and_migrate_restores_it():
    assert "core_userprofile" in tables()
    try:
        call_command("migrate", "core", "0004", verbosity=0)
        assert "core_userprofile" not in tables()
        assert "core_sourcestatus" in tables()
    finally:
        call_command("migrate", verbosity=0)
    assert "core_userprofile" in tables()


@pytest.mark.django_db
def test_makemigrations_check_reports_no_missing_migrations():
    call_command("makemigrations", check=True, dry_run=True, verbosity=0)
