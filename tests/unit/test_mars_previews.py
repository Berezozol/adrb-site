"""`make_preview`: shrink a downloaded picture into a clean JPEG (spec stage-5, 6.4.2; AC-21)."""

from __future__ import annotations

import io
import struct
import zlib

import pytest
from PIL import Image

from apps.mars.previews import PREVIEW_MAX_SIZE, make_preview
from apps.mars.sources.images import MarsImageError
from tests.mars_factories import image_bytes

pytestmark = pytest.mark.unit


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def test_preview_max_size_is_800():
    assert PREVIEW_MAX_SIZE == 800


@pytest.mark.parametrize(
    ("fmt", "size", "mode", "expected_size", "expected_mode"),
    [
        ("PNG", (2048, 2048), "RGB", (800, 800), "RGB"),
        ("JPEG", (1024, 1024), "L", (800, 800), "L"),
        ("JPEG", (600, 400), "RGB", (600, 400), "RGB"),
        ("PNG", (1056, 1024), "RGB", (800, 776), "RGB"),
        ("PNG", (400, 1600), "RGB", (200, 800), "RGB"),
        ("PNG", (800, 800), "RGB", (800, 800), "RGB"),
        ("PNG", (700, 500), "L", (700, 500), "L"),
    ],
    ids=[
        "png-big",
        "jpeg-gray-big",
        "jpeg-small-not-enlarged",
        "png-wide",
        "png-tall",
        "exactly-800",
        "png-gray-small",
    ],
)
def test_make_preview_result_is_a_jpeg_fitted_into_800(
    fmt, size, mode, expected_size, expected_mode
):
    preview = make_preview(image_bytes(fmt, size, mode))
    image = _open(preview.content)
    assert image.format == "JPEG"
    assert image.mode == expected_mode
    assert abs(image.width - expected_size[0]) <= 1
    assert abs(image.height - expected_size[1]) <= 1
    assert (preview.width, preview.height) == image.size


def test_make_preview_result_is_a_progressive_jpeg():
    image = _open(make_preview(image_bytes("PNG", (1000, 1000))).content)
    assert image.info.get("progressive") or image.info.get("progression")


@pytest.mark.parametrize("mode", ["RGBA", "P"], ids=["rgba", "palette"])
def test_make_preview_picture_with_alpha_or_palette_becomes_rgb_on_white(mode):
    # a fully transparent picture: the alpha is flattened onto white, not onto black
    image = _open(make_preview(image_bytes("PNG", (100, 100), mode)).content)
    assert image.mode == "RGB"
    if mode == "RGBA":
        r, g, b = image.getpixel((50, 50))
        assert min(r, g, b) >= 250


def test_make_preview_drops_exif_and_icc_profile():
    source = image_bytes("JPEG", (900, 900), exif=True, icc=True)
    assert Image.open(io.BytesIO(source)).info.get("icc_profile")
    assert len(Image.open(io.BytesIO(source)).getexif()) > 0
    result = _open(make_preview(source).content)
    assert len(result.getexif()) == 0
    assert "icc_profile" not in result.info
    assert "exif" not in result.info


def _png_header_only(width: int, height: int) -> bytes:
    """A PNG signature and IHDR, nothing more: the pixels cannot be decoded at all."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    chunk = b"IHDR" + ihdr
    crc = struct.pack(">I", zlib.crc32(chunk))
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", len(ihdr)) + chunk + crc


def test_make_preview_more_than_fifty_megapixels_is_refused_before_decoding():
    with pytest.raises(MarsImageError):
        make_preview(_png_header_only(8000, 7000))  # 56 Mpx


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"<html><body>Not found</body></html>",
        b"\x00" * 100,
        image_bytes("GIF", (50, 50), "P"),
        image_bytes("JPEG", (500, 500))[:300],
    ],
    ids=["empty", "html", "zeros", "gif", "truncated-jpeg"],
)
def test_make_preview_not_a_jpeg_or_png_raises_mars_image_error(data):
    with pytest.raises(MarsImageError):
        make_preview(data)
