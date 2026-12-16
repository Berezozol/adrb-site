"""Uploaded photos: validation (format, pixels, integrity), metadata stripping, file cleanup.

Validation (``validate_photo_image``) runs at form/``full_clean`` time, so a bad upload is a form
error and never a 500. ``save()`` only re-encodes an already validated image without metadata.
"""

from __future__ import annotations

import contextlib
import io
import logging
import uuid
import warnings
from pathlib import PurePosixPath
from typing import Any

from django.core.exceptions import ValidationError
from django.core.files import File
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import models, transaction
from django.utils.translation import gettext_lazy as _
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

# File extension -> the only Pillow format allowed under it.
EXTENSION_FORMATS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
_FORMATS = sorted(set(EXTENSION_FORMATS.values()))
MAX_PIXELS = 50_000_000
PHOTO_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
PHOTO_MAX_BYTES = 5 * 1024 * 1024
# An ICC profile larger than this (or with a broken header) is dropped; the photo is still accepted.
PHOTO_ICC_MAX_BYTES = 1024 * 1024
_ICC_HEADER_SIZE = 128
# Only data needed to render the picture correctly is kept; everything else is dropped.
_KEPT_INFO = ("icc_profile", "transparency")


def _extension(name: str) -> str:
    return PurePosixPath(name.replace("\\", "/")).suffix.lower().lstrip(".")


def validate_photo_size(photo: File[Any]) -> None:
    """Reject photos larger than 5 MB."""
    try:
        size = photo.size
    except (OSError, ValueError):
        # Stored file is missing or unreadable: nothing to validate.
        return
    if size > PHOTO_MAX_BYTES:
        raise ValidationError(
            _("The photo is larger than %(max)s MB."), code="photo_too_large", params={"max": 5}
        )


def random_image_path(folder: str, filename: str) -> str:
    """Upload path ``<folder>/<uuid4 hex>.<ext>`` (the original name is dropped)."""
    extension = _extension(filename)
    name = uuid.uuid4().hex
    return f"{folder}/{name}.{extension}" if extension else f"{folder}/{name}"


def _invalid() -> ValidationError:
    return ValidationError(_("The file is not a valid image."), code="invalid_image")


def _too_many_pixels() -> ValidationError:
    return ValidationError(
        _("The image is too large: at most %(max)s megapixels are allowed."),
        code="image_too_many_pixels",
        params={"max": MAX_PIXELS // 1_000_000},
    )


def validate_photo_image(photo: Any) -> None:
    """Check that a newly uploaded photo is a complete JPEG/PNG/WebP matching its extension.

    Already stored files (not a new upload) are skipped.
    """
    if not photo or getattr(photo, "_committed", True):
        return
    try:
        if photo.size > PHOTO_MAX_BYTES:
            # ``validate_photo_size`` reports it; no need to decode a huge file.
            return
    except (OSError, ValueError):
        pass
    expected = EXTENSION_FORMATS.get(_extension(photo.name))
    try:
        photo.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(photo, formats=_FORMATS) as image:
                if expected is None or image.format != expected:
                    raise ValidationError(
                        _("The image format does not match the file extension."),
                        code="image_format_mismatch",
                    )
                width, height = image.size
                if width * height > MAX_PIXELS:
                    raise _too_many_pixels()
                image.load()
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise _too_many_pixels() from exc
    except (OSError, SyntaxError, ValueError, EOFError) as exc:
        raise _invalid() from exc
    finally:
        with contextlib.suppress(OSError, ValueError):
            photo.seek(0)


def _safe_icc_profile(data: bytes | None) -> bytes | None:
    """Return ``data`` if it looks like a sane ICC profile, else None (and log a WARNING).

    Sane: at most PHOTO_ICC_MAX_BYTES, a full 128-byte header, the declared size (bytes 0-3,
    big-endian) equal to the real length and the ``acsp`` signature at bytes 36-39.
    """
    if not data:
        return None
    reason = ""
    if len(data) > PHOTO_ICC_MAX_BYTES:
        reason = "too large"
    elif len(data) < _ICC_HEADER_SIZE:
        reason = "shorter than the ICC header"
    elif int.from_bytes(data[0:4], "big") != len(data):
        reason = "declared size differs from the length"
    elif data[36:40] != b"acsp":
        reason = "wrong signature"
    if reason:
        logger.warning("Dropped ICC profile (%d bytes): %s", len(data), reason)
        return None
    return bytes(data)


def strip_image_metadata(data: Any, name: str = "photo") -> ContentFile[bytes]:
    """Return a re-encoded copy of an image without metadata, rotated by its EXIF orientation.

    The format stays the same (JPEG, PNG or WebP). The result keeps ``name`` as is, so the
    original extension is preserved. The ICC profile and PNG transparency are kept.
    """
    data.seek(0)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(data, formats=_FORMATS) as source:
                image_format = source.format or ""
                image = ImageOps.exif_transpose(source)
                image.load()
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise _too_many_pixels() from exc
    except (OSError, SyntaxError, ValueError) as exc:
        raise _invalid() from exc

    image.info = {key: value for key, value in image.info.items() if key in _KEPT_INFO}
    options: dict[str, Any] = {}
    if image_format in ("JPEG", "WEBP"):
        options["quality"] = 92
    if image_format == "JPEG":
        options["optimize"] = True
    icc_profile = _safe_icc_profile(image.info.get("icc_profile"))
    if icc_profile:
        options["icc_profile"] = icc_profile
    buffer = io.BytesIO()
    image.save(buffer, format=image_format, **options)
    return ContentFile(buffer.getvalue(), name=name)


def sanitize_photo_upload(instance: models.Model, field_name: str = "photo") -> None:
    """If a new photo is waiting to be saved on ``instance``, replace it with a clean copy."""
    photo = getattr(instance, field_name)
    if not photo or getattr(photo, "_committed", True):
        return
    cleaned = strip_image_metadata(photo.file, photo.name)
    logger.debug("Stripped metadata from uploaded photo for %r", instance)
    setattr(instance, field_name, cleaned)


def stored_photo_name(instance: models.Model, field_name: str = "photo") -> str:
    """Name of the photo file currently stored in the database for ``instance`` ("" if none)."""
    if instance.pk is None:
        return ""
    manager = type(instance)._default_manager
    return str(manager.filter(pk=instance.pk).values_list(field_name, flat=True).first() or "")


def delete_file_after_commit(storage: Storage, name: str) -> None:
    """Delete ``name`` from ``storage`` once the transaction commits; a missing file is fine."""
    if not name:
        return

    def _delete() -> None:
        try:
            storage.delete(name)
        except OSError:
            logger.warning("Could not delete photo file %s", name, exc_info=True)

    transaction.on_commit(_delete)
