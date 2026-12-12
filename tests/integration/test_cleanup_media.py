"""`cleanup_media`: removes orphaned media files (spec stage 9, AC-29 .. AC-33).

The media storage is the in-memory one (`isolated_media`); the clock is frozen, and the age of a
file is set by creating it while the clock stands in the past.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import pytest
import time_machine
from django.core.files.base import ContentFile
from django.core.files.storage import InMemoryStorage, default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import transaction

from apps.blog.models import ObservationPhoto, Post
from tests.blog_factories import make_post
from tests.events_factories import make_event
from tests.mars_factories import C
from tests.mars_factories import make_photo as make_mars_photo
from tests.observation_factories import make_observation, png_bytes
from tests.society_factories import make_person

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
ORPHANS = ["blog/b.jpg", "society/telescopes/t.jpg"]  # old and unreferenced
REFERENCED = [
    "blog/a.jpg",
    "blog/observations/o.jpg",
    "events/e.jpg",
    "society/people/p.jpg",
    "mars/perseverance/1.jpg",
]


@pytest.fixture(autouse=True)
def frozen_now():
    with time_machine.travel(NOW, tick=False) as traveller:
        yield traveller


def put(name: str, age_hours: float) -> None:
    """Write a valid image into the storage as if it had been uploaded `age_hours` ago."""
    with time_machine.travel(NOW - timedelta(hours=age_hours), tick=False):
        saved = default_storage.save(name, ContentFile(png_bytes()))
    assert saved == name


def stored_files(prefix: str = "") -> list[str]:
    directories, files = default_storage.listdir(prefix)
    found = [f"{prefix}{name}" for name in files]
    for directory in directories:
        found += stored_files(f"{prefix}{directory}/")
    return sorted(found)


def run(*args: str) -> list[str]:
    out = io.StringIO()
    call_command("cleanup_media", *args, stdout=out, stderr=out)
    return out.getvalue().splitlines()


@pytest.fixture
def media_set() -> None:
    """The set of AC-29: five referenced files, four orphans (one too young) and a dot file."""
    for name in REFERENCED:
        put(name, 48)
    make_post(cover="blog/a.jpg")
    ObservationPhoto.objects.create(
        post=make_observation(), image="blog/observations/o.jpg", alt="Moon", credit="Marko"
    )
    make_event(cover="events/e.jpg")
    make_person(photo="society/people/p.jpg")
    make_mars_photo(1)
    for name in ORPHANS:
        put(name, 48)
    put("blog/c.jpg", 1)
    put("other/z.jpg", 48)
    put(".gitkeep", 48)


# --- AC-29: dry run ----------------------------------------------------------------------------


def test_cleanup_media_dry_run_lists_old_orphans_in_order_and_changes_nothing(media_set):
    before = stored_files()

    lines = run("--dry-run")

    assert lines == ["blog/b.jpg", "society/telescopes/t.jpg", "would delete 2 file(s)"]
    assert stored_files() == before


def test_cleanup_media_referenced_files_by_every_model_are_kept(media_set):
    run()

    remaining = stored_files()
    for name in REFERENCED:
        assert name in remaining


def test_cleanup_media_young_file_other_directory_and_dot_file_are_not_touched(media_set):
    run()

    remaining = stored_files()
    assert "blog/c.jpg" in remaining
    assert "other/z.jpg" in remaining
    assert ".gitkeep" in remaining


# --- AC-A6: the small Mars previews are referenced files ---------------------------------------


def test_cleanup_media_keeps_the_small_preview_of_a_mars_row_and_deletes_a_stray_one():
    for name in ("mars/perseverance/5.jpg", "mars/perseverance/5-400.webp"):
        put(name, 48)
    put("mars/perseverance/6-400.webp", 48)  # no row points at it
    make_mars_photo(5, small=True)

    assert run("--dry-run") == ["mars/perseverance/6-400.webp", "would delete 1 file(s)"]
    assert run() == ["mars/perseverance/6-400.webp", "deleted 1 file(s)"]

    assert stored_files("mars/perseverance/") == [
        "mars/perseverance/5-400.webp",
        "mars/perseverance/5.jpg",
    ]


def test_cleanup_media_old_small_preview_is_kept_when_only_the_small_field_names_it():
    """The small file is referenced through `preview_small` alone, not through the main one."""
    put("mars/curiosity/9.webp", 48)
    put("mars/curiosity/9-400.webp", 48)
    make_mars_photo(9, C, small=True)
    # the main field names a different file: the main .webp is an orphan, the small one is not
    assert run() == ["mars/curiosity/9.webp", "deleted 1 file(s)"]
    assert stored_files("mars/curiosity/") == ["mars/curiosity/9-400.webp"]


# --- AC-30: deleting ---------------------------------------------------------------------------


def test_cleanup_media_deletes_exactly_the_old_orphans_and_is_idempotent(media_set):
    lines = run()

    assert lines == ["blog/b.jpg", "society/telescopes/t.jpg", "deleted 2 file(s)"]
    assert stored_files() == sorted([*REFERENCED, "blog/c.jpg", "other/z.jpg", ".gitkeep"])
    assert run() == ["deleted 0 file(s)"]


def test_cleanup_media_nothing_to_do_prints_only_the_summary():
    assert run("--dry-run") == ["would delete 0 file(s)"]


# --- AC-31: the age threshold ------------------------------------------------------------------


def test_cleanup_media_min_age_zero_deletes_the_young_orphan_too(media_set):
    lines = run("--min-age-hours", "0")

    assert lines == [
        "blog/b.jpg",
        "blog/c.jpg",
        "society/telescopes/t.jpg",
        "deleted 3 file(s)",
    ]
    assert "blog/c.jpg" not in stored_files()


def test_cleanup_media_negative_min_age_raises_command_error(media_set):
    before = stored_files()

    with pytest.raises(CommandError):
        run("--min-age-hours=-1")

    assert stored_files() == before


def test_cleanup_media_default_age_is_24_hours():
    put("blog/young.jpg", 23)
    put("blog/old.jpg", 25)

    assert run() == ["blog/old.jpg", "deleted 1 file(s)"]
    assert stored_files() == ["blog/young.jpg"]


def test_cleanup_media_file_exactly_at_the_threshold_is_deleted():
    put("blog/edge.jpg", 24)

    assert run() == ["blog/edge.jpg", "deleted 1 file(s)"]


def test_cleanup_media_file_vanishing_before_the_age_check_is_skipped_and_the_run_continues(
    media_set, monkeypatch
):
    original = InMemoryStorage.get_modified_time

    def vanishing(self, name):
        if name == "blog/b.jpg":
            raise FileNotFoundError(name)
        return original(self, name)

    monkeypatch.setattr(InMemoryStorage, "get_modified_time", vanishing)

    lines = run()

    assert lines == ["society/telescopes/t.jpg", "deleted 1 file(s)"]
    assert "society/telescopes/t.jpg" not in stored_files()
    assert "blog/b.jpg" in stored_files()


# --- AC-32: a rolled-back upload ---------------------------------------------------------------


def test_cleanup_media_rolled_back_upload_leaves_a_file_that_is_removed_after_a_day():
    with pytest.raises(RuntimeError), transaction.atomic():
        make_post(cover=SimpleUploadedFile("cover.png", png_bytes()))
        raise RuntimeError("the admin form failed after the file was written")

    assert Post.objects.count() == 0
    leftover = stored_files()
    assert len(leftover) == 1
    assert leftover[0].startswith("blog/")

    with time_machine.travel(NOW + timedelta(hours=25), tick=False):
        lines = run()

    assert lines == [leftover[0], "deleted 1 file(s)"]
    assert stored_files() == []


# --- AC-33: a failing delete -------------------------------------------------------------------


def test_cleanup_media_delete_error_does_not_stop_the_rest_and_fails_the_command(
    media_set, monkeypatch
):
    original = InMemoryStorage.delete

    def flaky_delete(self, name):
        if name == "blog/b.jpg":
            raise OSError("disk error")
        return original(self, name)

    monkeypatch.setattr(InMemoryStorage, "delete", flaky_delete)
    out = io.StringIO()

    with pytest.raises((CommandError, SystemExit)):
        call_command("cleanup_media", stdout=out, stderr=out)

    lines = out.getvalue().splitlines()
    failed = [line for line in lines if line.startswith("blog/b.jpg")]
    assert len(failed) == 1
    assert "failed" in failed[0]
    assert "disk error" in failed[0]
    remaining = stored_files()
    assert "society/telescopes/t.jpg" not in remaining
    assert "blog/b.jpg" in remaining
    for name in REFERENCED:
        assert name in remaining
