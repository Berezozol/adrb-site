"""Builders for stage 5 tests: the set M1 (spec stage-5, 6.3.4), recorded fixtures, test images.

Contents:
- `Frame`, `m1_frames`, `m1_tie`, `m1_short` - database-free photos for the pure rules;
- `make_photo`, `make_m1`, `attach_preview` - `MarsPhoto` rows (the database and the media storage);
- `image_bytes` - JPEG/PNG/GIF images generated with Pillow in memory;
- loaders of the recorded Mars API fixtures (never rewritten) and respx helpers for the command.

The M1 table is written out here on purpose: the rules tests must not depend on the code that
is under test.
"""

from __future__ import annotations

import copy
import io
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from django.core.files.base import ContentFile
from PIL import Image

from apps.mars.models import MarsPhoto
from tests.conftest import MARS_NOW

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "upstream" / "mars_api"
MARS_API_BASE = "https://mars-api.test"
IMAGE_HOST = "https://mars.nasa.gov"

CAMERA_NAMES = {
    "SKYCAM": "MEDA Skycam",
    "SUPERCAM_RMI": "SuperCam Remote Micro Imager",
    "MCZ_LEFT": "Mast Camera Zoom - Left",
    "MCZ_RIGHT": "Mast Camera Zoom - Right",
    "NAVCAM_LEFT": "Navigation Camera - Left",
    "NAVCAM_RIGHT": "Navigation Camera - Right",
    "FRONT_HAZCAM_LEFT_A": "Front Hazard Avoidance Camera - Left A",
    "NAV_RIGHT_B": "Navigation Camera - Right B",
    "NAV_LEFT_B": "Navigation Camera - Left B",
    "FHAZ_RIGHT_B": "Front Hazard Avoidance Camera - Right B",
    "CHEMCAM_RMI": "ChemCam Remote Micro Imager",
    "MAST_LEFT": "Mast Camera - Left",
    "MARDI": "Mars Descent Imager",
}


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0):
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


# --- the set M1 (spec 6.3.4) -------------------------------------------------------------------


@dataclass(frozen=True)
class Frame:
    """A photo for the pure rules (matches `apps.mars.selection.PhotoLike`)."""

    api_id: int
    rover: str
    sol: int
    taken_at: datetime
    camera_code: str
    credit: str
    is_hidden: bool = False
    has_preview: bool = True
    # Size of the stored preview: the home page picks frames by it (`select_home`, 6.4).
    preview_width: int | None = 800
    preview_height: int | None = 600


P, C = "perseverance", "curiosity"
CAB = "NASA/JPL-Caltech/CAB"
LANL = "NASA/JPL-Caltech/LANL/CNES/IRAP"
ASU = "NASA/JPL-Caltech/ASU"
JPL = "NASA/JPL-Caltech"
MSSS = "NASA/JPL-Caltech/MSSS"
CHEMCAM = "NASA/JPL-Caltech/LANL/CNES/CNRS/IRAP/IAS/LPG"

# api_id, rover, sol, taken_at (Z), camera code, credit, hidden, has preview
M1_ROWS: list[tuple[int, str, int, datetime, str, str, bool, bool]] = [
    (101, P, 2032, utc(2026, 11, 7, 11, 12, 25), "SKYCAM", CAB, False, True),
    (102, P, 2032, utc(2026, 11, 7, 10, 0, 0), "SKYCAM", CAB, False, True),
    (103, P, 2031, utc(2026, 11, 6, 12, 16, 25), "SUPERCAM_RMI", LANL, False, True),
    (104, P, 2024, utc(2026, 10, 30, 9, 21, 53), "MCZ_LEFT", ASU, False, True),
    (105, P, 2024, utc(2026, 10, 30, 9, 21, 51), "MCZ_RIGHT", ASU, False, True),
    (106, P, 2033, utc(2026, 11, 8, 8, 0, 0), "NAVCAM_LEFT", "", False, True),
    (107, P, 2033, utc(2026, 11, 8, 7, 0, 0), "FRONT_HAZCAM_LEFT_A", JPL, True, True),
    (108, P, 2033, utc(2026, 11, 8, 6, 0, 0), "NAVCAM_RIGHT", JPL, False, False),
    (109, P, 2031, utc(2026, 11, 6, 13, 0, 0), "SUPERCAM_RMI", LANL, False, False),
    (201, C, 5079, utc(2026, 11, 19, 20, 11, 34), "NAV_RIGHT_B", JPL, False, True),
    (202, C, 5079, utc(2026, 11, 19, 20, 11, 33), "NAV_LEFT_B", JPL, False, True),
    (203, C, 5079, utc(2026, 11, 19, 19, 43, 43), "FHAZ_RIGHT_B", JPL, False, True),
    (204, C, 5078, utc(2026, 11, 18, 16, 14, 14), "CHEMCAM_RMI", CHEMCAM, False, True),
    (205, C, 5073, utc(2026, 11, 13, 17, 28, 56), "MAST_LEFT", MSSS, False, True),
    (206, C, 5070, utc(2026, 11, 10, 10, 0, 0), "MARDI", MSSS, False, True),
]

M1_DISPLAY = {P: [101, 103, 104], C: [201, 203, 204, 205, 206]}
# Home page (spec 2026-12-14, 6.4): only MCZ/MAST/NAV/FRONT_HAZCAM/FHAZ frames of >= 600 px and
# aspect <= 2.0 are fit; of M1 that is MCZ 104 for Perseverance and MAST 205, NAV 201, FHAZ 203 for
# Curiosity (rank of the prefix decides the order); Perseverance is short, Curiosity tops it up.
M1_HOME = [104, 205, 201, 203]
M1_NOT_SHOWN = [102, 105, 106, 107, 108, 109, 202]
M1_NO_NASA_LINK = 103  # the one photo of M1 without `source_link`


def m1_frames(**changes_by_id: Any) -> list[Frame]:
    """The set M1 as `Frame`s; keyword `f<api_id>=dict(...)` changes one frame (e.g. f202=...)."""
    frames = [Frame(*row) for row in M1_ROWS]
    result = []
    for frame in frames:
        changes = changes_by_id.get(f"f{frame.api_id}")
        result.append(replace(frame, **changes) if changes else frame)
    return result


def m1_tie() -> list[Frame]:
    """M1-tie: 201 and 202 were taken at the same second (20:11:34): 202 wins by `api_id`."""
    return m1_frames(f202={"taken_at": utc(2026, 11, 19, 20, 11, 34)})


def m1_short() -> list[Frame]:
    """M1-short: M1 without 202-206 (Curiosity has the single photo 201)."""
    return [f for f in m1_frames() if f.api_id not in {202, 203, 204, 205, 206}]


def ids(frames: Iterable[Any]) -> list[int]:
    return [f.api_id for f in frames]


# --- rows in the database ----------------------------------------------------------------------


def preview_name(rover: str, api_id: int) -> str:
    return f"mars/{rover}/{api_id}.jpg"


def preview_small_name(rover: str, api_id: int) -> str:
    return f"mars/{rover}/{api_id}-400.webp"


def make_photo(
    api_id: int,
    rover: str = P,
    *,
    sol: int = 2032,
    taken_at: datetime | None = None,
    camera_code: str = "SKYCAM",
    camera_name: str | None = None,
    credit: str = JPL,
    source_link: str | None = None,
    preview: bool = True,
    small: bool = False,
    hidden: bool = False,
    fetched_at: datetime | None = None,
    image_url: str | None = None,
) -> MarsPhoto:
    """A `MarsPhoto` row. `preview=True` only names the file (800x600), it is not written.

    The named preview is a legacy `.jpg`; `small=True` also names a `-400.webp` file (needs
    `preview=True`: the database refuses a small preview without the main one).
    """
    taken_at = taken_at or utc(2026, 11, 7, 11, 12, 25)
    return MarsPhoto.objects.create(
        api_id=api_id,
        rover=rover,
        sol=sol,
        earth_date=taken_at.date(),
        taken_at=taken_at,
        camera_code=camera_code,
        camera_name=camera_name or CAMERA_NAMES.get(camera_code, camera_code),
        credit=credit,
        image_url=image_url or f"{IMAGE_HOST}/img/{api_id}_800.jpg",
        full_image_url=f"{IMAGE_HOST}/img/{api_id}.png",
        source_link=f"{IMAGE_HOST}/raw/{api_id}" if source_link is None else source_link,
        preview=preview_name(rover, api_id) if preview else "",
        preview_small=preview_small_name(rover, api_id) if small else "",
        preview_width=800 if preview else None,
        preview_height=600 if preview else None,
        is_hidden=hidden,
        fetched_at=fetched_at or (MARS_NOW.astimezone(UTC) - timedelta(hours=2)),
    )


def make_m1(
    *,
    fetched_at: datetime | None = None,
    fetched_at_by_rover: dict[str, datetime] | None = None,
    only: Iterable[str] | None = None,
) -> list[MarsPhoto]:
    """M1 in the database (without 106: a photo without `credit` cannot be stored).

    `fetched_at` - for all rows (default MARS_NOW - 2 h); `fetched_at_by_rover` overrides it for
    a rover; `only` keeps the listed rovers only.
    """
    rovers = set(only) if only is not None else {P, C}
    rows = []
    for api_id, rover, sol, taken_at, code, credit, hidden, has_preview in M1_ROWS:
        if api_id == 106 or rover not in rovers:
            continue
        when = (fetched_at_by_rover or {}).get(rover, fetched_at)
        rows.append(
            make_photo(
                api_id,
                rover,
                sol=sol,
                taken_at=taken_at,
                camera_code=code,
                credit=credit,
                source_link="" if api_id == M1_NO_NASA_LINK else None,
                preview=has_preview,
                hidden=hidden,
                fetched_at=when,
            )
        )
    return rows


# --- images ------------------------------------------------------------------------------------


def image_bytes(
    fmt: str = "JPEG",
    size: tuple[int, int] = (1200, 900),
    mode: str = "RGB",
    *,
    color: Any = None,
    exif: bool = False,
    icc: bool = False,
) -> bytes:
    """An image generated in memory (JPEG/PNG/GIF), optionally with EXIF and an ICC profile."""
    if color is None:
        color = {"RGB": (200, 80, 40), "L": 128, "RGBA": (200, 80, 40, 0), "P": 3}.get(mode, 0)
    image = Image.new(mode, size, color)
    options: dict[str, Any] = {}
    if exif:
        data = Image.Exif()
        data[0x010F] = "ADRB test camera"  # Make
        data[0x9286] = "secret comment"  # UserComment-ish tag, only to be stripped
        options["exif"] = data.tobytes()
    if icc:
        from PIL import ImageCms

        options["icc_profile"] = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    buffer = io.BytesIO()
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def attach_preview(
    photo: MarsPhoto, size: tuple[int, int] = (800, 600), *, small: bool = False
) -> str:
    """Write a real preview file to the media storage and point the row at it; returns the name.

    With `small=True` a real `preview_small` file is written too (use `photo.preview_small.name`).
    """
    photo.preview.save("any-name.webp", ContentFile(image_bytes("WEBP", size)), save=False)
    photo.preview_width, photo.preview_height = size
    if small:
        photo.preview_small.save(
            "any-name.webp",
            ContentFile(image_bytes("WEBP", (size[0] // 2, size[1] // 2))),
            save=False,
        )
    photo.save()
    return photo.preview.name


def make_legacy_preview(photo: MarsPhoto, size: tuple[int, int] = (800, 600)) -> str:
    """Give the row a pre-WebP preview: a real JPEG at `mars/<rover>/<id>.jpg`, no small copy.

    The old files are removed first, so the row looks exactly like one made before decision R1.
    """
    storage = photo.preview.storage
    for old in (photo.preview.name, photo.preview_small.name):
        if old and storage.exists(old):
            storage.delete(old)
    name = storage.save(
        preview_name(photo.rover, photo.api_id), ContentFile(image_bytes("JPEG", size))
    )
    photo.preview = name
    photo.preview_small = ""
    photo.preview_width, photo.preview_height = size
    photo.save()
    return name


# --- recorded fixtures (read-only) -------------------------------------------------------------


def load_photos(rover: str, name: str | None = None) -> dict[str, Any]:
    """A fresh copy of `photos_full_<rover>.json` (or another fixture by name), safe to mutate."""
    path = FIXTURE_DIR / (name or f"photos_full_{rover}.json")
    return copy.deepcopy(json.loads(path.read_text(encoding="utf-8")))


def accepted_from(rover: str, payload: dict[str, Any] | None = None):
    """`accept_photos` of a (possibly modified) recorded page: the input of `store_rover_photos`."""
    from apps.mars.services import accept_photos
    from apps.mars.sources.mars_api import _parse_page

    page = _parse_page(payload if payload is not None else load_photos(rover))
    return accept_photos(rover, page)


def source_url(rover: str, api_id: int) -> str:
    """Where the preview of a recorded photo is downloaded from: medium, large, then img_src."""
    for item in load_photos(rover)["items"]:
        if item["id"] == api_id:
            images = item["images"]
            return images["medium"] or images["large"] or item["img_src"]
    raise KeyError(api_id)


# Spec 6.3.4 "Фикстуры": the previews of the first run, in the order of the downloads.
FIRST_RUN_IDS = {P: [1723130, 2, 1731], C: [1732097, 1731053, 1724399, 1721234, 196, 8]}


def json_response(status: int, body: object, **headers: str) -> httpx.Response:
    return httpx.Response(status, json=body, headers=headers)


MarsRoutes = dict[str, Any]


def mock_mars_api(
    router: Any, responses: dict[str, Callable[[], httpx.Response] | Any]
) -> MarsRoutes:
    """Register the photos route of each rover; the value is a Response, a side effect or a list."""
    routes = {}
    for rover in (P, C):
        route = router.get(f"{MARS_API_BASE}/api/v2/rovers/{rover}/photos")
        value = responses[rover]
        if isinstance(value, list):
            route.mock(side_effect=value)
        elif isinstance(value, httpx.Response):
            route.mock(return_value=value)
        else:
            route.mock(side_effect=value)
        routes[rover] = route
    return routes
