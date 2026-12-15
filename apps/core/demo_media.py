"""Demo photos: load them from ``content/demo/media.json`` and the files next to it, or remove them.

The manifest is in git, the files are not (demo content specification, 6.3; ADR 0017). Everything
is checked before anything is written; writing goes through the models' ``save()`` (metadata of
the photo is stripped) in one transaction; files written before a failure are deleted. A photo is
recognised as "from the manifest" by its source page, so photos uploaded by volunteers are never
touched.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import models, transaction

from .images import PHOTO_MAX_BYTES
from .licenses import PhotoLicense, validate_photo_credit

logger = logging.getLogger(__name__)

OBSERVATION_PHOTO = "blog.observationphoto"
_SHA256 = re.compile(r"[0-9a-f]{64}")

# target -> (model label, image field, field prefix of the authorship fields).
TARGETS: dict[str, tuple[str, str, str]] = {
    "society.person": ("society.person", "photo", "photo_"),
    "society.telescope": ("society.telescope", "photo", "photo_"),
    "blog.post": ("blog.post", "cover", "cover_"),
    "events.event": ("events.event", "cover", "cover_"),
    OBSERVATION_PHOTO: ("blog.post", "image", ""),
}

_BASE_KEYS = {"target", "pk", "file", "sha256", "credit", "license", "source_url", "download_url"}
_REQUIRED = _BASE_KEYS - {"download_url"}
_ALT_KEYS = {"alt_sr", "alt_en"}
_OBSERVATION_KEYS = _ALT_KEYS | {"caption_sr", "caption_en", "sort_order"}
_ALLOWED_KEYS = {
    "society.person": _BASE_KEYS,
    "society.telescope": _BASE_KEYS,
    "blog.post": _BASE_KEYS | _ALT_KEYS,
    "events.event": _BASE_KEYS | _ALT_KEYS,
    OBSERVATION_PHOTO: _BASE_KEYS | _OBSERVATION_KEYS,
}
_REQUIRED_KEYS = {
    "society.person": _REQUIRED,
    "society.telescope": _REQUIRED,
    "blog.post": _REQUIRED | _ALT_KEYS,
    "events.event": _REQUIRED | _ALT_KEYS,
    OBSERVATION_PHOTO: _REQUIRED | _ALT_KEYS,
}
_STRING_KEYS = (_BASE_KEYS - {"pk"}) | _OBSERVATION_KEYS - {"sort_order"}


class DemoMediaError(Exception):
    """The manifest or the files are wrong; the message names the entries. Nothing was written."""


@dataclass(frozen=True, slots=True)
class Entry:
    """One validated record of the manifest."""

    index: int
    target: str
    pk: int
    file: str
    sha256: str
    credit: str
    license: str
    source_url: str
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return f"{self.target} pk={self.pk} {self.file}"


@dataclass(frozen=True, slots=True)
class LoadResult:
    set: int
    skipped: int


def read_manifest(directory: Path) -> list[Entry]:
    """Read ``media.json`` in ``directory`` and check the schema and the authorship rules."""
    path = directory / "media.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise DemoMediaError(f"cannot read the manifest {path}: {exc}") from exc
    except ValueError as exc:
        raise DemoMediaError(f"the manifest {path.name} is not valid JSON: {exc}") from exc
    if not isinstance(raw, list):
        raise DemoMediaError(f"{path.name}: expected a JSON list of entries")
    entries: list[Entry] = []
    problems: list[str] = []
    for index, item in enumerate(raw):
        label = _label(index, item)
        try:
            entries.append(_parse_entry(index, item))
        except DemoMediaError as exc:
            problems.append(f"{label}: {exc}")
    if problems:
        raise DemoMediaError("; ".join(problems))
    return entries


def _label(index: int, item: Any) -> str:
    if not isinstance(item, dict):
        return f"entry #{index}"
    return f"{item.get('target')} pk={item.get('pk')} {item.get('file') or f'entry #{index}'}"


def _parse_entry(index: int, item: Any) -> Entry:
    if not isinstance(item, dict):
        raise DemoMediaError("an entry must be an object")
    target = item.get("target")
    if target not in TARGETS:
        raise DemoMediaError(f"unknown target {target!r}")
    keys = set(item)
    if extra := keys - _ALLOWED_KEYS[target]:
        raise DemoMediaError(f"unexpected keys {sorted(extra)}")
    if missing := _REQUIRED_KEYS[target] - keys:
        raise DemoMediaError(f"missing keys {sorted(missing)}")
    for key in _STRING_KEYS & keys:
        if not isinstance(item[key], str):
            raise DemoMediaError(f"{key} must be a string")
    pk = item["pk"]
    if not isinstance(pk, int) or isinstance(pk, bool):
        raise DemoMediaError("pk must be an integer")
    if "sort_order" in item and (
        not isinstance(item["sort_order"], int) or isinstance(item["sort_order"], bool)
    ):
        raise DemoMediaError("sort_order must be an integer")
    for key in ("file", "credit", "source_url", *(_ALT_KEYS & _REQUIRED_KEYS[target])):
        if not item[key].strip():
            raise DemoMediaError(f"{key} must not be empty")
    relative = PurePosixPath(item["file"])
    if relative.is_absolute() or ".." in relative.parts or "\\" in item["file"]:
        raise DemoMediaError("file must be a relative path inside the media folder")
    if not _SHA256.fullmatch(item["sha256"]):
        raise DemoMediaError("sha256 must be 64 lowercase hex digits")
    if item["license"] and item["license"] not in PhotoLicense.values:
        raise DemoMediaError(f"unknown license {item['license']!r}")
    errors = validate_photo_credit(
        True, item["credit"], item["license"], item["source_url"], prefix=""
    )
    if errors:
        messages = [f"{key}: {', '.join(error.messages)}" for key, error in errors.items()]
        raise DemoMediaError("; ".join(messages))
    return Entry(
        index=index,
        target=target,
        pk=pk,
        file=item["file"],
        sha256=item["sha256"],
        credit=item["credit"],
        license=item["license"],
        source_url=item["source_url"],
        extra={key: item[key] for key in _ALLOWED_KEYS[target] - _BASE_KEYS if key in item},
    )


def _model(entry: Entry) -> type[models.Model]:
    return apps.get_model(TARGETS[entry.target][0])


def _file_path(directory: Path, entry: Entry) -> Path:
    return directory / "media" / entry.file


def _plan(directory: Path, entries: list[Entry]) -> list[tuple[Entry, bytes]]:
    """Check files, hashes and targets; return the entries that must be written."""
    from apps.blog.models import ObservationPhoto  # local: the core app does not depend on blog

    problems: list[str] = []
    to_set: list[tuple[Entry, bytes]] = []
    seen: set[tuple[str, int, str]] = set()
    for entry in entries:
        try:
            data = _read_checked(directory, entry)
        except DemoMediaError as exc:
            problems.append(str(exc))
            continue
        target = _model(entry)._default_manager.filter(pk=entry.pk).first()
        if target is None:
            problems.append(f"{entry.name}: no record with this pk")
            continue
        if entry.target == OBSERVATION_PHOTO:
            exists = ObservationPhoto.objects.filter(
                post_id=entry.pk, source_url=entry.source_url
            ).exists()
            key = (entry.target, entry.pk, entry.source_url)
        else:
            _, image_field, prefix = TARGETS[entry.target]
            exists = bool(getattr(target, image_field))
            if exists and getattr(target, f"{prefix}source_url") != entry.source_url:
                problems.append(
                    f"{entry.name}: the record already has a photo that is not from the manifest"
                )
                continue
            key = (entry.target, entry.pk, "")
        if exists:
            continue
        if key in seen:
            problems.append(f"{entry.name}: the same record appears twice in the manifest")
            continue
        seen.add(key)
        to_set.append((entry, data))
    if problems:
        raise DemoMediaError("; ".join(problems))
    return to_set


def _save_or_delete_file(obj: Any, image_field: str) -> None:
    """``obj.save()``; if it fails after the storage already wrote the file, delete the file."""
    try:
        obj.save()
    except BaseException:
        stored = getattr(obj, image_field)
        if stored and getattr(stored, "_committed", False):
            with suppress(OSError):
                stored.storage.delete(stored.name)
        raise


def _read_checked(directory: Path, entry: Entry) -> bytes:
    """The bytes of the entry's file: a regular file inside ``media/``, small, with its hash."""
    media = (directory / "media").resolve()
    path = _file_path(directory, entry)
    if path.is_symlink():
        raise DemoMediaError(f"{entry.name}: the file is a symbolic link")
    if not path.is_file():
        raise DemoMediaError(f"{entry.name}: file not found ({path})")
    if not path.resolve().is_relative_to(media):
        raise DemoMediaError(f"{entry.name}: the file is outside the media folder")
    if path.stat().st_size > PHOTO_MAX_BYTES:
        raise DemoMediaError(f"{entry.name}: the file is larger than {PHOTO_MAX_BYTES} bytes")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != entry.sha256:
        raise DemoMediaError(f"{entry.name}: sha256 does not match the file")
    return data


def _set_field_target(entry: Entry, data: bytes, written: list[tuple[Storage, str]]) -> None:
    _, image_field, prefix = TARGETS[entry.target]
    obj: Any = _model(entry)._default_manager.get(pk=entry.pk)
    setattr(obj, image_field, ContentFile(data, name=PurePosixPath(entry.file).name))
    setattr(obj, f"{prefix}credit", entry.credit)
    setattr(obj, f"{prefix}license", entry.license)
    setattr(obj, f"{prefix}source_url", entry.source_url)
    if "alt_sr" in entry.extra:
        obj.cover_alt_sr = entry.extra["alt_sr"]
        obj.cover_alt_en = entry.extra["alt_en"]
    obj.full_clean()
    _save_or_delete_file(obj, image_field)
    stored = getattr(obj, image_field)
    written.append((stored.storage, str(stored.name)))


def _create_observation_photo(
    entry: Entry, data: bytes, written: list[tuple[Storage, str]]
) -> None:
    from apps.blog.models import ObservationPhoto

    extra = entry.extra
    photo = ObservationPhoto(
        post_id=entry.pk,
        image=ContentFile(data, name=PurePosixPath(entry.file).name),
        credit_sr=entry.credit,
        credit_en=entry.credit,
        alt_sr=extra["alt_sr"],
        alt_en=extra["alt_en"],
        caption_sr=extra.get("caption_sr", ""),
        caption_en=extra.get("caption_en", ""),
        sort_order=extra.get("sort_order", 0),
        license=entry.license,
        source_url=entry.source_url,
    )
    photo.full_clean()
    _save_or_delete_file(photo, "image")
    written.append((photo.image.storage, str(photo.image.name)))


def load_demo_media(directory: Path) -> LoadResult:
    """Set the photos of the manifest; entries whose photo is already there are skipped."""
    entries = read_manifest(directory)
    to_set = _plan(directory, entries)
    written: list[tuple[Storage, str]] = []
    try:
        with transaction.atomic():
            for entry, data in to_set:
                setter: Callable[..., None] = (
                    _create_observation_photo
                    if entry.target == OBSERVATION_PHOTO
                    else _set_field_target
                )
                try:
                    setter(entry, data, written)
                except ValidationError as exc:
                    raise DemoMediaError(f"{entry.name}: {'; '.join(exc.messages)}") from exc
    except Exception:
        for storage, name in written:
            with suppress(OSError):
                storage.delete(name)
        raise
    result = LoadResult(set=len(to_set), skipped=len(entries) - len(to_set))
    logger.info("Demo media loaded: %s set, %s skipped", result.set, result.skipped)
    return result


def remove_demo_media(directory: Path) -> int:
    """Take the manifest's photos off the records (files go after the commit); returns the count.

    Only a photo whose source page equals the entry's is removed; others are left alone.
    """
    from apps.blog.models import ObservationPhoto

    entries = read_manifest(directory)
    removed = 0
    with transaction.atomic():
        for entry in entries:
            if entry.target == OBSERVATION_PHOTO:
                photos = list(
                    ObservationPhoto.objects.filter(post_id=entry.pk, source_url=entry.source_url)
                )
                for photo in photos:
                    photo.delete()
                removed += 1 if photos else 0
                continue
            _, image_field, prefix = TARGETS[entry.target]
            obj: Any = _model(entry)._default_manager.filter(pk=entry.pk).first()
            if (
                obj is None
                or not getattr(obj, image_field)
                or getattr(obj, f"{prefix}source_url") != entry.source_url
            ):
                continue
            setattr(obj, image_field, "")
            for suffix in ("credit", "license", "source_url"):
                setattr(obj, f"{prefix}{suffix}", "")
            if "alt_sr" in entry.extra:
                obj.cover_alt_sr = None
                obj.cover_alt_en = None
            obj.save()
            removed += 1
    logger.info("Demo media removed: %s", removed)
    return removed
