"""`load_content --update` (demo content spec 6.3; AC-14): refresh the texts of loaded records."""

from __future__ import annotations

import copy
import json
from io import StringIO

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command

from apps.society.models import Person
from tests.integration.test_load_content import FIXTURES
from tests.society_factories import image_bytes

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]


def person(pk: int, name: str, role: str, order: int, **extra) -> dict:
    fields = {
        "name": name, "name_sr": name, "name_en": f"{name} (en)", "role": role, "order": order,
        "bio": "Старо", "bio_sr": "Старо", "bio_en": "Old bio",
    }  # fmt: skip
    return {"model": "society.person", "pk": pk, "fields": {**fields, **extra}}


@pytest.fixture
def founders() -> list[dict]:
    section = FIXTURES["founders"][0]
    return [section] + [person(pk, f"Особа {pk}", "board", pk) for pk in range(1, 6)]


@pytest.fixture
def content_dir(tmp_path, founders):
    directory = tmp_path / "content"
    directory.mkdir()
    (directory / "founders.json").write_text(json.dumps(founders), encoding="utf-8")
    return directory


def write(directory, objects) -> None:
    (directory / "founders.json").write_text(json.dumps(objects), encoding="utf-8")


def run(directory, *args: str) -> str:
    out = StringIO()
    call_command("load_content", "founders", "--path", str(directory), *args, stdout=out)
    return out.getvalue()


def test_update_changes_the_text_and_keeps_the_photo_and_authorship(content_dir, founders):
    run(content_dir)
    target = Person.objects.get(pk=5)
    target.photo.save("own.png", ContentFile(image_bytes()), save=False)
    target.photo_credit = "Jane Doe"
    target.photo_license = "cc-by-sa-4.0"
    target.photo_source_url = "https://commons.wikimedia.org/wiki/File:X.jpg"
    target.save()
    photo_name = Person.objects.get(pk=5).photo.name
    other_bio = Person.objects.get(pk=4).bio_en

    changed = copy.deepcopy(founders)
    changed[-1]["fields"]["bio_en"] = "New bio of the fifth person"
    write(content_dir, changed)
    output = run(content_dir, "--update")

    assert output.strip() == f"founders: {len(changed)} objects updated"
    updated = Person.objects.get(pk=5)
    assert updated.bio_en == "New bio of the fifth person"
    assert updated.photo.name == photo_name and photo_name
    assert (updated.photo_credit, updated.photo_license, updated.photo_source_url) == (
        "Jane Doe", "cc-by-sa-4.0", "https://commons.wikimedia.org/wiki/File:X.jpg",
    )  # fmt: skip
    assert Person.objects.get(pk=4).bio_en == other_bio
    assert Person.objects.count() == 5


def test_update_changes_only_the_keys_that_are_in_the_file(content_dir, founders):
    run(content_dir)
    Person.objects.filter(pk=2).update(year_from=1900, year_to=1950, order=77)
    write(content_dir, founders)  # the file has no year_from/year_to and order=2
    run(content_dir, "--update")
    row = Person.objects.get(pk=2)
    assert (row.year_from, row.year_to) == (1900, 1950)  # not in the file: untouched
    assert row.order == 2  # in the file: overwritten


def test_update_with_a_pk_missing_in_the_database_refuses_everything(content_dir, founders):
    run(content_dir)
    changed = copy.deepcopy(founders)
    changed[1]["fields"]["bio_en"] = "Changed before the failure"
    changed.append(person(99, "Нова особа", "board", 99))
    write(content_dir, changed)
    with pytest.raises(CommandError, match=r"\b99\b"):
        run(content_dir, "--update")
    assert Person.objects.get(pk=1).bio_en == "Old bio"
    assert not Person.objects.filter(pk=99).exists()


def test_update_still_refuses_a_photo_in_the_file(content_dir, founders):
    run(content_dir)
    changed = copy.deepcopy(founders)
    changed[-1]["fields"]["photo"] = "society/people/x.jpg"
    write(content_dir, changed)
    with pytest.raises(CommandError, match="photo"):
        run(content_dir, "--update")


def test_update_does_not_combine_with_demo(content_dir):
    run(content_dir)
    with pytest.raises(CommandError, match=r"(?i)--demo|demo"):
        run(content_dir, "--update", "--demo")


def test_load_without_update_into_a_filled_table_is_still_refused(content_dir):
    run(content_dir)
    with pytest.raises(CommandError, match="not empty"):
        run(content_dir)
    assert Person.objects.get(pk=5).bio_en == "Old bio"


def test_update_on_an_empty_database_refuses_because_the_records_do_not_exist(content_dir):
    with pytest.raises(CommandError, match=r"(?i)exist|pk|not found|missing"):
        run(content_dir, "--update")
    assert Person.objects.count() == 0


@pytest.mark.parametrize(
    ("key", "value"),
    [("photo", ""), ("photo_source_url", "http://evil.example/x")],
    ids=["empty-photo", "http-photo-source"],
)
def test_update_refuses_photo_keys_and_leaves_the_photo_and_credit_untouched(
    content_dir, founders, key, value
):
    run(content_dir)
    target = Person.objects.get(pk=5)
    target.photo.save("own.png", ContentFile(image_bytes()), save=False)
    target.photo_credit = "Jane Doe"
    target.photo_license = "cc-by-sa-4.0"
    target.photo_source_url = "https://commons.wikimedia.org/wiki/File:X.jpg"
    target.save()
    before = Person.objects.filter(pk=5).values(
        "photo", "photo_credit", "photo_license", "photo_source_url", "bio_en"
    )[0]

    changed = copy.deepcopy(founders)
    changed[-1]["fields"][key] = value
    changed[-1]["fields"]["bio_en"] = "Must not be applied"
    write(content_dir, changed)
    with pytest.raises(CommandError):
        run(content_dir, "--update")

    after = Person.objects.filter(pk=5).values(
        "photo", "photo_credit", "photo_license", "photo_source_url", "bio_en"
    )[0]
    assert after == before
    assert after["photo"] and default_storage.exists(after["photo"])
