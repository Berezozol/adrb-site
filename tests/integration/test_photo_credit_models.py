"""Photo authorship fields: migrations and `clean()` (demo content spec 6.1, 6.2; AC-1, AC-2)."""

from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection

from tests.blog_factories import make_post
from tests.observation_factories import make_observation, make_photo
from tests.society_factories import image_bytes, make_person, make_telescope

pytestmark = [pytest.mark.integration]

NEW_COLUMNS = {
    "society_person": {"photo_credit", "photo_license", "photo_source_url"},
    "society_telescope": {"photo_credit", "photo_license", "photo_source_url"},
    "blog_post": {"cover_credit", "cover_license", "cover_source_url"},
    "blog_observationphoto": {"license", "source_url"},
}
SOCIETY_NEW = "0002_photo_credit"
BLOG_NEW = "0003_photo_credit"


def columns(table: str) -> set[str]:
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, table)
    return {column.name for column in description}


def upload() -> SimpleUploadedFile:
    return SimpleUploadedFile("pic.png", image_bytes("PNG", (12, 9)), content_type="image/png")


# --- AC-1: migrations ---------------------------------------------------------------------------


@pytest.mark.django_db
def test_migrated_database_has_the_authorship_columns():
    for table, expected in NEW_COLUMNS.items():
        assert expected <= columns(table), table


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrations_roll_back_to_the_previous_state_and_forward_again():
    try:
        call_command("migrate", "society", "0001", verbosity=0)
        call_command("migrate", "blog", "0002", verbosity=0)
        for table, expected in NEW_COLUMNS.items():
            assert not expected & columns(table), table
        call_command("migrate", "society", SOCIETY_NEW, verbosity=0)
        call_command("migrate", "blog", BLOG_NEW, verbosity=0)
        for table, expected in NEW_COLUMNS.items():
            assert expected <= columns(table), table
    finally:
        call_command("migrate", verbosity=0)
    assert NEW_COLUMNS["blog_post"] <= columns("blog_post")


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrations_keep_existing_rows_and_leave_the_new_fields_empty():
    person = make_person()
    post = make_post()
    try:
        call_command("migrate", "society", "0001", verbosity=0)
        call_command("migrate", "blog", "0002", verbosity=0)
        call_command("migrate", verbosity=0)
    finally:
        call_command("migrate", verbosity=0)
    person.refresh_from_db()
    post.refresh_from_db()
    assert (person.photo_credit, person.photo_license, person.photo_source_url) == ("", "", "")
    assert (post.cover_credit, post.cover_license, post.cover_source_url) == ("", "", "")


# --- AC-2: a photo needs an author --------------------------------------------------------------


def credit_error(exc_info, field: str):
    errors = exc_info.value.error_dict[field]
    assert len(errors) == 1
    return errors[0]


@pytest.mark.django_db
def test_person_with_photo_and_no_credit_fails_full_clean_on_the_credit_field():
    person = make_person()
    person.photo = upload()
    with pytest.raises(ValidationError) as exc_info:
        person.full_clean()
    assert credit_error(exc_info, "photo_credit").code == "photo_credit_required"


@pytest.mark.django_db
def test_telescope_with_photo_and_no_credit_fails_full_clean_on_the_credit_field():
    telescope = make_telescope()
    telescope.photo = upload()
    with pytest.raises(ValidationError) as exc_info:
        telescope.full_clean()
    assert credit_error(exc_info, "photo_credit").code == "photo_credit_required"


@pytest.mark.django_db
def test_post_with_cover_and_no_credit_fails_full_clean_on_the_cover_credit_field():
    post = make_post()
    post.cover = upload()
    with pytest.raises(ValidationError) as exc_info:
        post.full_clean()
    assert credit_error(exc_info, "cover_credit").code == "photo_credit_required"


@pytest.mark.django_db
@pytest.mark.parametrize("model", ["person", "telescope"])
def test_photo_with_credit_and_a_free_license_needs_a_source(model):
    obj = make_person() if model == "person" else make_telescope()
    obj.photo = upload()
    obj.photo_credit = "Jane Doe"
    obj.photo_license = "cc-by-sa-4.0"
    with pytest.raises(ValidationError) as exc_info:
        obj.full_clean()
    assert credit_error(exc_info, "photo_source_url").code == "photo_source_required"
    obj.photo_source_url = "https://commons.wikimedia.org/wiki/File:X.jpg"
    obj.full_clean()


@pytest.mark.django_db
def test_cover_with_http_source_fails_with_the_https_code_even_for_own_photos():
    post = make_post()
    post.cover = upload()
    post.cover_credit = "Marko"
    post.cover_source_url = "http://example.org/x"
    with pytest.raises(ValidationError) as exc_info:
        post.full_clean()
    assert credit_error(exc_info, "cover_source_url").code == "photo_source_https"


@pytest.mark.django_db
def test_own_photo_of_a_volunteer_needs_only_the_author():
    person = make_person()
    person.photo = upload()
    person.photo_credit = "Marko Marković"
    person.full_clean()  # no license, no source: "own photo", allowed


@pytest.mark.django_db
def test_person_without_photo_ignores_empty_authorship():
    make_person().full_clean()
    make_telescope().full_clean()
    make_post().full_clean()


@pytest.mark.django_db
def test_observation_photo_with_a_free_license_and_no_source_fails_on_the_source_field():
    photo = make_photo(make_observation())
    photo.license = "cc-by-4.0"
    photo.source_url = ""
    with pytest.raises(ValidationError) as exc_info:
        photo.full_clean()
    assert credit_error(exc_info, "source_url").code == "photo_source_required"
    photo.source_url = "https://commons.wikimedia.org/wiki/File:Y.jpg"
    photo.full_clean()


@pytest.mark.django_db
def test_attribution_properties_return_the_value_or_none():
    person = make_person()
    assert person.photo_attribution is None
    person.photo_credit = "Jane Doe"
    person.photo_license = "cc-by-4.0"
    person.photo_source_url = "https://commons.wikimedia.org/wiki/File:X.jpg"
    assert person.photo_attribution.license_label == "CC BY 4.0"
    telescope = make_telescope(photo_credit="АДРБ", photo_license="adrb")
    assert telescope.photo_attribution.credit == "АДРБ"
    post = make_post(cover_credit="Jane", cover_license="cc0")
    assert post.cover_attribution.license_url.endswith("/zero/1.0/")
    assert make_post(title_sr="Друга вест", title_en="Other news").cover_attribution is None
    photo = make_photo(make_observation(), license="pd")
    assert photo.attribution is not None and photo.attribution.license == "pd"
