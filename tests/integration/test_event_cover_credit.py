"""`Event` cover authorship: migration and `clean()` (demo content spec; AC-31, AC-32)."""

from __future__ import annotations

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connection

from tests.events_factories import make_event
from tests.society_factories import image_bytes

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("isolated_media")]

NEW = {"cover_credit", "cover_license", "cover_source_url"}


def columns() -> set[str]:
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, "events_event")
    return {column.name for column in description}


def upload() -> SimpleUploadedFile:
    return SimpleUploadedFile("c.png", image_bytes("PNG", (12, 9)), "image/png")


@pytest.mark.django_db
def test_migrated_database_has_the_event_cover_authorship_columns():
    assert columns() >= NEW


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_event_migration_rolls_back_to_0001_and_forward_again():
    try:
        call_command("migrate", "events", "0001", verbosity=0)
        assert not NEW & columns()
        call_command("migrate", "events", "0002_cover_credit", verbosity=0)
        assert columns() >= NEW
    finally:
        call_command("migrate", verbosity=0)


@pytest.mark.django_db
def test_event_with_cover_and_no_credit_fails_on_the_credit_field():
    event = make_event()
    event.cover = upload()
    with pytest.raises(ValidationError) as exc_info:
        event.full_clean()
    assert exc_info.value.error_dict["cover_credit"][0].code == "photo_credit_required"


@pytest.mark.django_db
def test_event_cover_with_http_source_fails_with_the_https_code():
    event = make_event()
    event.cover = upload()
    event.cover_credit = "Jane"
    event.cover_source_url = "http://example.org/x"
    with pytest.raises(ValidationError) as exc_info:
        event.full_clean()
    assert exc_info.value.error_dict["cover_source_url"][0].code == "photo_source_https"


@pytest.mark.django_db
def test_event_cover_with_free_license_needs_a_source_and_passes_with_one():
    event = make_event()
    event.cover = upload()
    event.cover_credit = "Jane"
    event.cover_license = "cc-by-4.0"
    with pytest.raises(ValidationError) as exc_info:
        event.full_clean()
    assert exc_info.value.error_dict["cover_source_url"][0].code == "photo_source_required"
    event.cover_source_url = "https://commons.wikimedia.org/wiki/File:Y.jpg"
    event.full_clean()
    assert event.cover_attribution.license_label == "CC BY 4.0"
