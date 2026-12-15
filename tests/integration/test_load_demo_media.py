"""`load_demo_media`: load, skip, remove, check the manifest (demo content spec 6.3;
AC-8 .. AC-13). Files are generated with Pillow in a temporary directory; the media storage is a
fresh in-memory one for every test.
"""

from __future__ import annotations

import io
import json
from io import StringIO

import pytest
from django.core.files.storage import default_storage
from django.core.management import CommandError, call_command
from PIL import Image

from apps.blog.models import ObservationPhoto, Post
from apps.society.models import Person, Telescope
from tests.demo_media_helpers import (
    COVER_SOURCE,
    OBSERVATION_SOURCE,
    PERSON_SOURCE,
    TELESCOPE_SOURCE,
    broken,
    build_demo,
    storage_files,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]


@pytest.fixture
def enabled(settings):
    settings.DEMO_CONTENT_ENABLED = True


@pytest.fixture
def demo(tmp_path):
    return build_demo(tmp_path)


def run(demo, *args: str) -> str:
    out = StringIO()
    call_command("load_demo_media", "--path", str(demo.path), *args, stdout=out)
    return out.getvalue()


def snapshot() -> dict:
    """Everything the command may change: authorship fields, photos, observation photos, files."""
    return {
        "people": list(
            Person.objects.values_list("pk", "photo", "photo_credit", "photo_license",
                                       "photo_source_url")
        ),
        "telescopes": list(
            Telescope.objects.values_list("pk", "photo", "photo_credit", "photo_license",
                                          "photo_source_url")
        ),
        "posts": list(
            Post.objects.values_list("pk", "cover", "cover_credit", "cover_license",
                                     "cover_source_url", "cover_alt_sr", "cover_alt_en")
        ),
        "observation_photos": ObservationPhoto.objects.count(),
        "files": storage_files(),
    }  # fmt: skip


# --- AC-8: switched off -------------------------------------------------------------------------


@pytest.mark.parametrize("value", [False, None], ids=["false", "unset"])
def test_load_demo_media_without_the_flag_refuses_and_changes_nothing(settings, demo, value):
    settings.DEMO_CONTENT_ENABLED = value
    before = snapshot()
    with pytest.raises(CommandError, match=r"demo content is disabled"):
        run(demo)
    assert snapshot() == before


def test_load_demo_media_remove_without_the_flag_refuses_too(settings, demo):
    settings.DEMO_CONTENT_ENABLED = False
    with pytest.raises(CommandError, match=r"demo content is disabled"):
        run(demo, "--remove")


def test_demo_content_is_disabled_by_default(monkeypatch):
    """The default of the setting, with the variable absent from the environment."""
    import environ

    monkeypatch.delenv("DEMO_CONTENT_ENABLED", raising=False)
    assert environ.Env().bool("DEMO_CONTENT_ENABLED", default=False) is False


# --- AC-9: load ---------------------------------------------------------------------------------


def test_load_demo_media_sets_photos_and_authorship_on_four_targets(enabled, demo):
    assert run(demo).strip() == "media: 4 set, 0 skipped"

    person = Person.objects.get(pk=demo.person.pk)
    assert person.photo and default_storage.exists(person.photo.name)
    assert (person.photo_credit, person.photo_license, person.photo_source_url) == (
        "Jane Doe", "cc-by-sa-4.0", PERSON_SOURCE,
    )  # fmt: skip
    telescope = Telescope.objects.get(pk=demo.telescope.pk)
    assert telescope.photo
    assert (telescope.photo_credit, telescope.photo_license, telescope.photo_source_url) == (
        "АДРБ", "adrb", TELESCOPE_SOURCE,
    )  # fmt: skip
    post = Post.objects.get(pk=demo.post.pk)
    assert post.cover
    assert (post.cover_credit, post.cover_license, post.cover_source_url) == (
        "Marko Marković", "cc0", COVER_SOURCE,
    )  # fmt: skip
    assert post.cover_alt_sr == "Народна опсерваторија увече"
    assert post.cover_alt_en == "The People's Observatory at dusk"


def test_load_demo_media_creates_one_observation_photo_with_all_fields(enabled, demo):
    run(demo)
    photos = list(ObservationPhoto.objects.filter(post=demo.observation))
    assert len(photos) == 1
    photo = photos[0]
    assert photo.image and default_storage.exists(photo.image.name)
    assert (photo.license, photo.source_url) == ("cc-by-4.0", OBSERVATION_SOURCE)
    assert photo.credit_sr == "Ana Anić"
    assert (photo.alt_sr, photo.alt_en) == ("Месец изнад Београда", "The Moon over Belgrade")
    assert photo.caption_sr == "Пример: Месец, 28. новембар"
    assert photo.caption_en == "Example: the Moon, 28 November"
    assert photo.sort_order == 1
    assert (photo.image_width, photo.image_height) == (20, 14)
    photo.full_clean()


def test_load_demo_media_saved_files_have_no_exif_and_no_gps(enabled, demo):
    run(demo)
    for name in (
        Person.objects.get(pk=demo.person.pk).photo.name,
        ObservationPhoto.objects.get().image.name,
    ):
        with default_storage.open(name, "rb") as handle:
            image = Image.open(io.BytesIO(handle.read()))
        assert len(image.getexif()) == 0, name
        assert not image.getexif().get_ifd(0x8825), name


def test_load_demo_media_one_file_can_serve_two_people(enabled, demo):
    from tests.society_factories import make_person

    second = make_person(name_sr="Други", name_en="Second")
    entry = dict(demo.manifest[0], pk=second.pk, source_url=PERSON_SOURCE)
    demo.write_manifest([demo.manifest[0], entry])
    assert run(demo).strip() == "media: 2 set, 0 skipped"
    assert Person.objects.get(pk=second.pk).photo
    assert Person.objects.get(pk=demo.person.pk).photo


# --- AC-10: any error stops everything ----------------------------------------------------------


def failing_cases(demo):
    """(id, manifest, index of the broken entry); the broken entry is after a valid one."""
    manifest = demo.manifest
    return [
        pytest.param(broken(manifest, 3, sha256="0" * 64), 3, id="wrong-sha256"),
        pytest.param(broken(manifest, 3, file="observations/missing.jpg"), 3, id="missing-file"),
        pytest.param(broken(manifest, 3, pk=987654), 3, id="no-such-record"),
        pytest.param(broken(manifest, 3, license="cc-by-4.0", source_url=""), 3, id="rule-source"),
        pytest.param(broken(manifest, 1, credit=""), 1, id="rule-credit"),
        pytest.param(
            broken(manifest, 0, source_url="http://commons.wikimedia.org/x"), 0, id="rule-https"
        ),
        pytest.param(broken(manifest, 2, license="gpl"), 2, id="unknown-license"),
        pytest.param(broken(manifest, 2, unexpected="x"), 2, id="extra-key"),
        pytest.param(broken(manifest, 3, sha256=None), 3, id="missing-key"),
        pytest.param(broken(manifest, 0, target="auth.user"), 0, id="unknown-target"),
    ]


@pytest.mark.parametrize("case", range(10))
def test_load_demo_media_each_kind_of_error_names_the_entry_and_changes_nothing(
    enabled, demo, case
):
    param = failing_cases(demo)[case]
    manifest, index = param.values
    demo.write_manifest(manifest)
    before = snapshot()
    with pytest.raises(CommandError) as exc_info:
        run(demo)
    message = str(exc_info.value)
    assert manifest[index]["file"] in message, message
    assert snapshot() == before


def test_load_demo_media_target_that_already_has_a_foreign_photo_is_an_error(enabled, demo):
    from django.core.files.base import ContentFile

    from tests.society_factories import image_bytes

    demo.telescope.photo.save("own.png", ContentFile(image_bytes()), save=False)
    demo.telescope.photo_credit = "Volunteer"
    demo.telescope.photo_source_url = "https://example.org/own"
    demo.telescope.save()
    before = snapshot()
    with pytest.raises(CommandError) as exc_info:
        run(demo)
    assert "telescopes/zeiss.png" in str(exc_info.value)
    assert snapshot() == before
    assert Telescope.objects.get(pk=demo.telescope.pk).photo_credit == "Volunteer"


def test_load_demo_media_rolls_back_the_database_when_a_late_save_fails(enabled, demo, monkeypatch):
    """A failure after some files were already written removes those files and the rows."""
    before = snapshot()
    original = ObservationPhoto.full_clean

    def boom(self, *args, **kwargs):
        raise RuntimeError("simulated failure on the last entry")

    monkeypatch.setattr(ObservationPhoto, "full_clean", boom)
    with pytest.raises((CommandError, RuntimeError)):
        run(demo)
    monkeypatch.setattr(ObservationPhoto, "full_clean", original)
    assert snapshot() == before


# --- AC-11: idempotent --------------------------------------------------------------------------


def test_load_demo_media_second_run_skips_everything_and_adds_nothing(enabled, demo):
    run(demo)
    after_first = snapshot()
    assert run(demo).strip() == "media: 0 set, 4 skipped"
    assert snapshot() == after_first
    assert ObservationPhoto.objects.count() == 1


# --- AC-12: remove ------------------------------------------------------------------------------


def test_load_demo_media_remove_empties_photos_and_authorship_and_deletes_the_observation_photo(
    enabled, demo, django_capture_on_commit_callbacks
):
    before_all = snapshot()
    run(demo)
    with django_capture_on_commit_callbacks(execute=True):
        assert run(demo, "--remove").strip() == "media: 4 removed"
    person = Person.objects.get(pk=demo.person.pk)
    assert not person.photo
    assert (person.photo_credit, person.photo_license, person.photo_source_url) == ("", "", "")
    telescope = Telescope.objects.get(pk=demo.telescope.pk)
    assert not telescope.photo and telescope.photo_credit == ""
    post = Post.objects.get(pk=demo.post.pk)
    assert not post.cover
    assert (post.cover_credit, post.cover_license, post.cover_source_url) == ("", "", "")
    assert ObservationPhoto.objects.count() == 0
    assert snapshot() == before_all  # the files are gone from the storage too


def test_load_demo_media_remove_leaves_a_photo_uploaded_by_a_volunteer(
    enabled, demo, django_capture_on_commit_callbacks
):
    from django.core.files.base import ContentFile

    from tests.society_factories import image_bytes

    run(demo)
    telescope = Telescope.objects.get(pk=demo.telescope.pk)
    telescope.photo.save("own.png", ContentFile(image_bytes()), save=False)
    telescope.photo_credit = "Volunteer"
    telescope.photo_license = ""
    telescope.photo_source_url = "https://example.org/own"
    telescope.save()
    with django_capture_on_commit_callbacks(execute=True):
        assert run(demo, "--remove").strip() == "media: 3 removed"
    telescope.refresh_from_db()
    assert telescope.photo and default_storage.exists(telescope.photo.name)
    assert telescope.photo_credit == "Volunteer"
    assert not Person.objects.get(pk=demo.person.pk).photo


def test_load_demo_media_remove_keeps_observation_photos_of_other_sources(enabled, demo):
    from tests.observation_factories import make_photo

    run(demo)
    foreign = make_photo(demo.observation, source_url="https://example.org/mine")
    run(demo, "--remove")
    assert list(ObservationPhoto.objects.values_list("pk", flat=True)) == [foreign.pk]


def test_load_demo_media_remove_on_a_clean_database_removes_nothing(enabled, demo):
    assert run(demo, "--remove").strip() == "media: 0 removed"


def test_load_demo_media_load_again_after_remove_works(enabled, demo):
    run(demo)
    run(demo, "--remove")
    assert run(demo).strip() == "media: 4 set, 0 skipped"


# --- AC-13: the manifest of the repository ------------------------------------------------------


def test_check_manifest_of_a_valid_manifest_needs_no_flag_and_no_files(settings, demo):
    settings.DEMO_CONTENT_ENABLED = False
    for file in (demo.path / "media").rglob("*.*"):
        file.unlink()
    out = StringIO()
    call_command("load_demo_media", "--path", str(demo.path), "--check-manifest", stdout=out)
    assert out.getvalue().strip() == "manifest: 4 entries are valid"
    assert Person.objects.get(pk=demo.person.pk).photo.name == ""  # nothing was loaded


@pytest.mark.parametrize(
    ("index", "changes"),
    [
        (0, {"license": "cc-by-4.0", "source_url": ""}),
        (1, {"credit": ""}),
        (2, {"source_url": "http://example.org/x"}),
        (3, {"surprise": 1}),
    ],
    ids=["source-required", "credit-required", "https", "extra-key"],
)
def test_check_manifest_reports_schema_and_rule_violations(demo, index, changes):
    demo.write_manifest(broken(demo.manifest, index, **changes))
    with pytest.raises(CommandError):
        call_command(
            "load_demo_media", "--path", str(demo.path), "--check-manifest", stdout=StringIO()
        )


def test_the_manifest_of_the_repository_passes_the_check_without_files():
    call_command("load_demo_media", "--check-manifest", stdout=StringIO())


def test_the_manifest_of_the_repository_has_alt_texts_in_both_languages():
    from django.conf import settings

    manifest = json.loads((settings.BASE_DIR / "content/demo/media.json").read_text("utf-8"))
    assert manifest, "the demo manifest is empty"
    for entry in manifest:
        if entry["target"] in ("blog.post", "events.event", "blog.observationphoto"):
            where = f"{entry['target']} pk={entry['pk']} {entry['file']}"
            assert entry.get("alt_sr", "").strip(), where
            assert entry.get("alt_en", "").strip(), where
        assert entry["file"] and len(entry["sha256"]) == 64 and entry["credit"].strip()


def test_the_manifest_of_the_repository_has_https_sources_and_no_repeated_entries():
    from django.conf import settings

    manifest = json.loads((settings.BASE_DIR / "content/demo/media.json").read_text("utf-8"))
    keys = [(e["target"], e["pk"], e["source_url"]) for e in manifest]
    assert len(keys) == len(set(keys))
    assert all(entry["source_url"].startswith("https://") for entry in manifest)


# --- AC-34: an event cover as the fifth target --------------------------------------------------


@pytest.fixture
def demo_with_event(demo):
    from tests.demo_media_helpers import sha256_of, solid_image
    from tests.events_factories import make_event

    event = make_event()
    data = solid_image("JPEG", (90, 40, 160), (20, 12))
    target = demo.path / "media" / "events" / "lecture.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    entry = {
        "target": "events.event",
        "pk": event.pk,
        "file": "events/lecture.jpg",
        "sha256": sha256_of(data),
        "credit": "Jane Doe",
        "license": "cc-by-4.0",
        "source_url": "https://commons.wikimedia.org/wiki/File:Lecture.jpg",
        "download_url": "https://upload.wikimedia.org/wikipedia/commons/d/d4/Lecture.jpg",
        "alt_sr": "Предавање у дворани",
        "alt_en": "A lecture in the hall",
    }
    demo.write_manifest([*demo.manifest, entry])
    demo.event = event
    return demo


def test_load_demo_media_sets_the_cover_of_an_event(enabled, demo_with_event):
    from apps.events.models import Event

    assert run(demo_with_event).strip() == "media: 5 set, 0 skipped"
    event = Event.objects.get(pk=demo_with_event.event.pk)
    assert event.cover and default_storage.exists(event.cover.name)
    assert (event.cover_credit, event.cover_license) == ("Jane Doe", "cc-by-4.0")
    assert event.cover_source_url == "https://commons.wikimedia.org/wiki/File:Lecture.jpg"
    assert (event.cover_alt_sr, event.cover_alt_en) == (
        "Предавање у дворани", "A lecture in the hall",
    )  # fmt: skip
    assert run(demo_with_event).strip() == "media: 0 set, 5 skipped"


def test_load_demo_media_remove_clears_the_event_cover(
    enabled, demo_with_event, django_capture_on_commit_callbacks
):
    from apps.events.models import Event

    run(demo_with_event)
    with django_capture_on_commit_callbacks(execute=True):
        assert run(demo_with_event, "--remove").strip() == "media: 5 removed"
    event = Event.objects.get(pk=demo_with_event.event.pk)
    assert not event.cover
    assert (event.cover_credit, event.cover_license, event.cover_source_url) == ("", "", "")
    assert not event.cover_alt_sr and not event.cover_alt_en
