"""Delete uploaded files that no model row refers to (left by rolled-back saves and crashes)."""

from __future__ import annotations

import logging
import os
from datetime import timedelta
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.core.files.storage import Storage, default_storage
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.db import models
from django.utils import timezone

logger = logging.getLogger(__name__)

# Only these top-level directories of the media storage are scanned.
CLEANUP_MEDIA_DIRS = ("blog", "events", "society", "mars")
DEFAULT_MIN_AGE_HOURS = 24


def referenced_names() -> set[str]:
    """Names stored in any ``FileField`` (``ImageField`` included) of any model."""
    names: set[str] = set()
    for model in apps.get_models():
        for field in model._meta.get_fields():
            if isinstance(field, models.FileField):
                values = model._default_manager.exclude(**{field.name: ""}).values_list(
                    field.name, flat=True
                )
                names.update(str(value) for value in values if value)
    return names


def is_unsafe_path(storage: Storage, name: str) -> bool:
    """True for a symlink or a path that resolves outside ``MEDIA_ROOT`` (file storages only)."""
    if not hasattr(storage, "path"):
        return False
    try:
        path = storage.path(name)
    except SuspiciousOperation:
        return True
    if os.path.islink(path):
        return True
    root = os.path.realpath(getattr(storage, "location", settings.MEDIA_ROOT))
    real = os.path.realpath(path)
    return real != root and not real.startswith(root + os.sep)


def list_files(storage: Storage, directory: str) -> list[str]:
    """Names of all files under ``directory`` (recursive), skipping dot files and symlinks."""
    if is_unsafe_path(storage, directory):
        return []
    try:
        subdirs, files = storage.listdir(directory)
    except FileNotFoundError:
        return []
    found = [
        f"{directory}/{name}"
        for name in files
        if not name.startswith(".") and not is_unsafe_path(storage, f"{directory}/{name}")
    ]
    for subdir in subdirs:
        found.extend(list_files(storage, f"{directory}/{subdir}"))
    return found


class Command(BaseCommand):
    help = "Delete media files that no model refers to and that are older than --min-age-hours."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--dry-run", action="store_true", help="only list what would go")
        parser.add_argument(
            "--min-age-hours",
            type=int,
            default=DEFAULT_MIN_AGE_HOURS,
            help=f"keep younger files (default {DEFAULT_MIN_AGE_HOURS})",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        dry_run: bool = options["dry_run"]
        min_age_hours: int = options["min_age_hours"]
        if min_age_hours < 0:
            raise CommandError("--min-age-hours must not be negative")
        storage = default_storage
        threshold = timezone.now() - timedelta(hours=min_age_hours)
        used = referenced_names()

        candidates: list[str] = []
        for directory in CLEANUP_MEDIA_DIRS:
            for name in list_files(storage, directory):
                if name in used:
                    continue
                try:
                    modified = storage.get_modified_time(name)
                except FileNotFoundError:
                    continue  # vanished since listing: not a candidate
                if modified <= threshold:
                    candidates.append(name)
        candidates.sort()

        deleted = 0
        failed = 0
        for name in candidates:
            if dry_run:
                self.stdout.write(name)
                deleted += 1
                continue
            try:
                storage.delete(name)
            except FileNotFoundError:
                continue  # already gone: nothing to delete, not an error
            except OSError as exc:
                failed += 1
                logger.warning("cleanup_media: cannot delete %s: %s", name, exc)
                self.stdout.write(f"{name} failed: {exc}")
            else:
                self.stdout.write(name)
                deleted += 1
        self.stdout.write(f"{'would delete' if dry_run else 'deleted'} {deleted} file(s)")
        if failed:
            raise CommandError(f"{failed} file(s) could not be deleted")
