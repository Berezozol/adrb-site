"""ICC profile of an uploaded photo: size cap and header check (stage 9 rest, AC-19; spec P6.1).

The profiles are synthetic: only the parts the rule looks at (length, `size` field in bytes 0-3,
`acsp` signature in bytes 36-39) are real, the rest is zero padding.
"""

from __future__ import annotations

import io
import logging

import pytest
from PIL import Image

from apps.core.images import PHOTO_ICC_MAX_BYTES, strip_image_metadata

pytestmark = pytest.mark.unit

ONE_MIB = 1024 * 1024


def _profile(length: int, *, size_field: int | None = None, signature: bytes = b"acsp") -> bytes:
    """A fake ICC profile of `length` bytes with the header fields the rule checks."""
    data = bytearray(length)
    data[0:4] = (length if size_field is None else size_field).to_bytes(4, "big")
    if length >= 40:
        data[36:40] = signature
    return bytes(data)


def _jpeg(profile: bytes) -> io.BytesIO:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 80, 40)).save(buffer, format="JPEG", icc_profile=profile)
    buffer.seek(0)
    return buffer


def _bytes(result) -> bytes:
    result.seek(0)
    return result.read()


def _result_profile(result) -> bytes | None:
    with Image.open(io.BytesIO(_bytes(result))) as image:
        return image.info.get("icc_profile")


def test_icc_limit_is_one_mebibyte():
    assert PHOTO_ICC_MAX_BYTES == ONE_MIB


def test_icc_profile_at_the_limit_with_a_correct_header_is_kept(caplog):
    profile = _profile(ONE_MIB)

    with caplog.at_level(logging.WARNING, logger="apps.core.images"):
        result = strip_image_metadata(_jpeg(profile), "a.jpg")

    assert _result_profile(result) == profile
    assert "Dropped ICC profile" not in caplog.text


def test_icc_profile_one_byte_over_the_limit_is_dropped_and_the_photo_is_saved(caplog):
    with caplog.at_level(logging.WARNING, logger="apps.core.images"):
        result = strip_image_metadata(_jpeg(_profile(ONE_MIB + 1)), "a.jpg")

    assert _result_profile(result) is None
    with Image.open(io.BytesIO(_bytes(result))) as image:
        assert image.size == (64, 48)
    warnings = [r for r in caplog.records if r.name == "apps.core.images"]
    assert any(
        r.levelno == logging.WARNING and "Dropped ICC profile" in r.getMessage() for r in warnings
    )


@pytest.mark.parametrize(
    "profile",
    [
        _profile(127),
        _profile(2048, signature=b"xxxx"),
        _profile(2048, size_field=2047),
        _profile(2048, size_field=2049),
    ],
    ids=["too-short-127", "wrong-signature", "size-field-below-length", "size-field-above-length"],
)
def test_icc_profile_with_a_broken_header_is_dropped_with_a_warning(profile, caplog):
    with caplog.at_level(logging.WARNING, logger="apps.core.images"):
        result = strip_image_metadata(_jpeg(profile), "a.jpg")

    assert _result_profile(result) is None
    assert "Dropped ICC profile" in caplog.text


def test_icc_valid_small_profile_is_kept():
    profile = _profile(128)

    assert _result_profile(strip_image_metadata(_jpeg(profile), "a.jpg")) == profile


def test_icc_photo_without_a_profile_logs_no_warning(caplog):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48)).save(buffer, format="JPEG")
    buffer.seek(0)

    with caplog.at_level(logging.WARNING, logger="apps.core.images"):
        result = strip_image_metadata(buffer, "a.jpg")

    assert _result_profile(result) is None
    assert "Dropped ICC profile" not in caplog.text
