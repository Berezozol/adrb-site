"""`make_preview`: shrink a downloaded picture into two clean WebP files, 800 and 400 px.

Spec stage-5 6.4.2 (AC-21) as changed by the audit-P2 refinement (R1, AC-A2): WebP instead of
JPEG, a second smaller copy, no metadata, never enlarged.
"""

from __future__ import annotations

import io
import struct
import zlib

import pytest
from PIL import Image

from apps.mars.previews import (
    PREVIEW_MAX_SIZE,
    PREVIEW_SMALL_MAX_SIZE,
    make_preview,
    make_small_preview,
)
from apps.mars.sources.images import MarsImageError
from tests.mars_factories import image_bytes

pytestmark = pytest.mark.unit


def _open(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def test_preview_sizes_are_800_and_400():
    assert PREVIEW_MAX_SIZE == 800
    assert PREVIEW_SMALL_MAX_SIZE == 400


@pytest.mark.parametrize(
    ("fmt", "size", "mode", "main_size", "small_size"),
    [
        ("PNG", (2048, 2048), "RGB", (800, 800), (400, 400)),
        ("JPEG", (1024, 1024), "L", (800, 800), (400, 400)),
        ("JPEG", (1200, 900), "RGB", (800, 600), (400, 300)),
        ("PNG", (1056, 1024), "RGB", (800, 776), (400, 388)),
        ("PNG", (400, 1600), "RGB", (200, 800), (100, 400)),
        ("PNG", (800, 800), "RGB", (800, 800), (400, 400)),
        ("JPEG", (600, 400), "RGB", (600, 400), (400, 267)),
        ("PNG", (700, 500), "L", (700, 500), (400, 286)),
    ],
    ids=[
        "png-big",
        "jpeg-gray-big",
        "jpeg-4x3",
        "png-wide",
        "png-tall",
        "exactly-800",
        "between-400-and-800",
        "png-gray-between",
    ],
)
def test_make_preview_gives_two_webp_files_fitted_into_800_and_400(
    fmt, size, mode, main_size, small_size
):
    previews = make_preview(image_bytes(fmt, size, mode))
    for result, expected in ((previews.main, main_size), (previews.small, small_size)):
        image = _open(result.content)
        assert image.format == "WEBP"
        assert abs(image.width - expected[0]) <= 1
        assert abs(image.height - expected[1]) <= 1
        assert (result.width, result.height) == image.size


@pytest.mark.parametrize(
    ("size", "small_size"),
    [((300, 200), (300, 200)), ((400, 400), (400, 400)), ((50, 30), (50, 30))],
    ids=["300x200", "exactly-400", "tiny"],
)
def test_make_preview_picture_smaller_than_400_is_not_enlarged_in_either_copy(size, small_size):
    previews = make_preview(image_bytes("PNG", size))
    assert (previews.main.width, previews.main.height) == size
    assert (previews.small.width, previews.small.height) == small_size


def test_make_preview_content_is_sniffed_not_the_declared_name_or_format():
    # a PNG and a JPEG of the same picture give the same sizes: the input format does not matter
    png = make_preview(image_bytes("PNG", (1000, 500)))
    jpeg = make_preview(image_bytes("JPEG", (1000, 500)))
    assert (png.main.width, png.main.height) == (jpeg.main.width, jpeg.main.height) == (800, 400)
    assert (png.small.width, png.small.height) == (jpeg.small.width, jpeg.small.height)


def _transparent_png(mode: str) -> bytes:
    """A fully transparent 1000x1000 PNG, as RGBA or as a palette image with a transparent index."""
    buffer = io.BytesIO()
    if mode == "RGBA":
        Image.new("RGBA", (1000, 1000), (200, 80, 40, 0)).save(buffer, format="PNG")
    else:
        Image.new("P", (1000, 1000), 0).save(buffer, format="PNG", transparency=0)
    return buffer.getvalue()


@pytest.mark.parametrize("mode", ["RGBA", "P"], ids=["rgba", "palette"])
def test_make_preview_transparent_png_is_flattened_onto_white_rgb_in_both_copies(mode):
    source = Image.open(io.BytesIO(_transparent_png(mode)))
    assert source.mode == mode  # the input really is transparent
    previews = make_preview(_transparent_png(mode))
    for result in (previews.main, previews.small):
        image = _open(result.content)
        assert image.format == "WEBP"
        assert image.mode == "RGB"  # no alpha channel is left
        for point in ((0, 0), (image.width // 2, image.height // 2), (image.width - 1, 0)):
            r, g, b = image.getpixel(point)
            assert min(r, g, b) >= 250


def test_make_preview_opaque_png_keeps_its_colour():
    image = _open(make_preview(image_bytes("PNG", (900, 900), color=(200, 80, 40))).main.content)
    r, g, b = image.convert("RGB").getpixel((450, 450))
    assert max(abs(r - 200), abs(g - 80), abs(b - 40)) < 12


@pytest.mark.parametrize("which", ["main", "small"])
def test_make_preview_drops_exif_and_icc_profile_from_both_copies(which):
    source = image_bytes("JPEG", (900, 900), exif=True, icc=True)
    assert Image.open(io.BytesIO(source)).info.get("icc_profile")
    assert len(Image.open(io.BytesIO(source)).getexif()) > 0
    content = getattr(make_preview(source), which).content
    result = _open(content)
    assert len(result.getexif()) == 0
    for key in ("icc_profile", "exif", "xmp"):
        assert key not in result.info
    assert b"ADRB test camera" not in content
    assert b"secret comment" not in content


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
        image_bytes("WEBP", (50, 50)),
        image_bytes("JPEG", (500, 500))[:300],
    ],
    ids=["empty", "html", "zeros", "gif", "webp-is-not-a-download-format", "truncated-jpeg"],
)
def test_make_preview_not_a_jpeg_or_png_raises_mars_image_error(data):
    with pytest.raises(MarsImageError):
        make_preview(data)


# --- make_small_preview: the local step without a network (AC-A4) -------------------------------


@pytest.mark.parametrize("fmt", ["JPEG", "WEBP"])
def test_make_small_preview_builds_a_400_webp_from_a_local_preview(fmt):
    small = make_small_preview(image_bytes(fmt, (800, 600)))
    image = _open(small.content)
    assert image.format == "WEBP"
    assert (image.width, image.height) == (small.width, small.height)
    assert abs(image.width - 400) <= 1
    assert abs(image.height - 300) <= 1


@pytest.mark.parametrize("fmt", ["JPEG", "WEBP"])
def test_make_small_preview_more_than_fifty_megapixels_is_refused(fmt):
    # 8000 x 7000 = 56 Mpx of one flat colour: tiny as a file, a bomb once decoded
    with pytest.raises(MarsImageError):
        make_small_preview(image_bytes(fmt, (8000, 7000)))


@pytest.mark.parametrize(
    "data",
    [image_bytes("PNG", (500, 500)), image_bytes("GIF", (50, 50), "P")],
    ids=["png", "gif"],
)
def test_make_small_preview_format_outside_jpeg_and_webp_is_refused(data):
    with pytest.raises(MarsImageError):
        make_small_preview(data)


def test_make_small_preview_drops_exif_and_icc_profile_of_a_local_jpeg():
    source = image_bytes("JPEG", (900, 900), exif=True, icc=True)
    assert Image.open(io.BytesIO(source)).info.get("icc_profile")
    content = make_small_preview(source).content
    result = _open(content)
    assert len(result.getexif()) == 0
    for key in ("icc_profile", "exif", "xmp"):
        assert key not in result.info
    assert b"ADRB test camera" not in content
    assert b"secret comment" not in content


def test_make_small_preview_does_not_enlarge_a_small_local_preview():
    small = make_small_preview(image_bytes("JPEG", (320, 240)))
    assert (small.width, small.height) == (320, 240)


@pytest.mark.parametrize(
    "data",
    [b"", b"\x00" * 64, image_bytes("JPEG", (500, 500))[:300]],
    ids=["empty", "zeros", "truncated-jpeg"],
)
def test_make_small_preview_broken_local_file_raises_mars_image_error(data):
    with pytest.raises(MarsImageError):
        make_small_preview(data)
