"""`cleanup_media` on the real file storage: symbolic links are never followed or removed.

`MEDIA_ROOT` is a temporary directory; the "outside" files live next to it, beyond the storage.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

import pytest
from django.core.management import call_command

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

OLD = 1_600_000_000  # 2020-09-13: far older than any threshold


@pytest.fixture
def media_root(tmp_path, settings) -> Path:
    root = tmp_path / "media"
    (root / "blog").mkdir(parents=True)
    settings.MEDIA_ROOT = str(root)
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(root), "base_url": "/media/"},
        },
    }
    return root


@pytest.fixture
def outside(tmp_path) -> Path:
    directory = tmp_path / "outside"
    directory.mkdir()
    return directory


def make_old(path: Path) -> Path:
    path.write_bytes(b"data")
    os.utime(path, (OLD, OLD))
    return path


def symlink(target: Path, link: Path) -> None:
    try:
        link.symlink_to(target, target_is_directory=target.is_dir())
    except (OSError, NotImplementedError) as exc:  # pragma: no cover - platform dependent
        pytest.skip(f"symbolic links cannot be created here: {exc}")


def run(*args: str) -> list[str]:
    out = io.StringIO()
    call_command("cleanup_media", *args, stdout=out, stderr=out)
    return out.getvalue().splitlines()


def test_cleanup_media_symlinked_file_and_its_outside_target_are_kept(media_root, outside):
    target = make_old(outside / "secret.txt")
    symlink(target, media_root / "blog" / "link.jpg")
    orphan = make_old(media_root / "blog" / "orphan.jpg")

    lines = run()

    assert lines == ["blog/orphan.jpg", "deleted 1 file(s)"]
    assert not orphan.exists()
    assert (media_root / "blog" / "link.jpg").is_symlink()
    assert target.read_bytes() == b"data"


def test_cleanup_media_symlinked_directory_is_not_followed_and_outside_files_survive(
    media_root, outside
):
    first = make_old(outside / "one.jpg")
    second = make_old(outside / "two.jpg")
    symlink(outside, media_root / "blog" / "link")

    lines = run()

    assert lines == ["deleted 0 file(s)"]
    assert (media_root / "blog" / "link").is_symlink()
    assert first.exists()
    assert second.exists()


def test_cleanup_media_dry_run_does_not_list_files_behind_a_symlinked_directory(
    media_root, outside
):
    make_old(outside / "one.jpg")
    symlink(outside, media_root / "blog" / "link")

    assert run("--dry-run") == ["would delete 0 file(s)"]


def test_cleanup_media_symlink_loop_does_not_recurse_forever(media_root):
    make_old(media_root / "blog" / "orphan.jpg")
    symlink(media_root, media_root / "blog" / "loop")  # blog/loop -> media root (the parent)

    lines = run()

    assert lines == ["blog/orphan.jpg", "deleted 1 file(s)"]
    assert (media_root / "blog" / "loop").is_symlink()
