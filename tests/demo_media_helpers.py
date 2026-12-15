"""Builders for the `load_demo_media` tests (demo content spec 6.3): a manifest of four entries,
real image files in a temporary directory (Pillow; a JPEG with EXIF/GPS for the metadata check),
and the state of the in-memory media storage before and after a run.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.core.files.storage import default_storage
from PIL import Image

from tests.blog_factories import make_post
from tests.observation_factories import jpeg_with_exif_bytes, make_observation
from tests.society_factories import make_person, make_telescope

PERSON_SOURCE = "https://commons.wikimedia.org/wiki/File:Jane_Doe.jpg"
TELESCOPE_SOURCE = "https://adrb.org/teleskopi/zeiss/"
COVER_SOURCE = "https://commons.wikimedia.org/wiki/File:Belgrade_Observatory.jpg"
OBSERVATION_SOURCE = "https://commons.wikimedia.org/wiki/File:Moon_over_Belgrade.jpg"


def solid_image(fmt: str, color: tuple[int, int, int], size: tuple[int, int] = (16, 12)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format=fmt)
    return buffer.getvalue()


@dataclass
class Demo:
    """A manifest directory plus the records it points to."""

    path: Path
    manifest: list[dict[str, Any]]
    person: Any
    telescope: Any
    post: Any
    observation: Any

    def write_manifest(self, manifest: list[dict[str, Any]] | None = None) -> None:
        data = self.manifest if manifest is None else manifest
        (self.path / "media.json").write_text(json.dumps(data, ensure_ascii=False), "utf-8")

    def file_of(self, index: int) -> Path:
        return self.path / "media" / self.manifest[index]["file"]


def sha256_of(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_demo(tmp_path: Path) -> Demo:
    """Records + files + manifest of four entries: person, telescope, post cover, observation."""
    person = make_person()
    telescope = make_telescope()
    post = make_post()
    observation = make_observation()
    root = tmp_path / "demo"
    files = {
        "people/jane-doe.jpg": jpeg_with_exif_bytes((16, 12)),
        "telescopes/zeiss.png": solid_image("PNG", (10, 10, 10)),
        "posts/cover.webp": solid_image("WEBP", (200, 100, 20)),
        "observations/moon.jpg": jpeg_with_exif_bytes((20, 14), orientation=1),
    }
    for name, data in files.items():
        target = root / "media" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    manifest: list[dict[str, Any]] = [
        {
            "target": "society.person",
            "pk": person.pk,
            "file": "people/jane-doe.jpg",
            "sha256": sha256_of(files["people/jane-doe.jpg"]),
            "credit": "Jane Doe",
            "license": "cc-by-sa-4.0",
            "source_url": PERSON_SOURCE,
            "download_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Jane_Doe.jpg",
        },
        {
            "target": "society.telescope",
            "pk": telescope.pk,
            "file": "telescopes/zeiss.png",
            "sha256": sha256_of(files["telescopes/zeiss.png"]),
            "credit": "АДРБ",
            "license": "adrb",
            "source_url": TELESCOPE_SOURCE,
            "download_url": "https://adrb.org/wp-content/uploads/zeiss.png",
        },
        {
            "target": "blog.post",
            "pk": post.pk,
            "file": "posts/cover.webp",
            "sha256": sha256_of(files["posts/cover.webp"]),
            "credit": "Marko Marković",
            "license": "cc0",
            "source_url": COVER_SOURCE,
            "download_url": "https://upload.wikimedia.org/wikipedia/commons/b/b2/Cover.webp",
            "alt_sr": "Народна опсерваторија увече",
            "alt_en": "The People's Observatory at dusk",
        },
        {
            "target": "blog.observationphoto",
            "pk": observation.pk,
            "file": "observations/moon.jpg",
            "sha256": sha256_of(files["observations/moon.jpg"]),
            "credit": "Ana Anić",
            "license": "cc-by-4.0",
            "source_url": OBSERVATION_SOURCE,
            "download_url": "https://upload.wikimedia.org/wikipedia/commons/c/c3/Moon.jpg",
            "alt_sr": "Месец изнад Београда",
            "alt_en": "The Moon over Belgrade",
            "caption_sr": "Пример: Месец, 28. новембар",
            "caption_en": "Example: the Moon, 28 November",
            "sort_order": 1,
        },
    ]
    demo = Demo(root, manifest, person, telescope, post, observation)
    demo.write_manifest()
    return demo


def broken(manifest: list[dict[str, Any]], index: int, **changes: Any) -> list[dict[str, Any]]:
    """A copy of the manifest with the entry `index` changed (a value of None drops the key)."""
    result = copy.deepcopy(manifest)
    for key, value in changes.items():
        if value is None:
            result[index].pop(key, None)
        else:
            result[index][key] = value
    return result


def storage_files() -> set[str]:
    """Names of all files in the default (in-memory in tests) storage."""

    def walk(prefix: str) -> set[str]:
        directories, files = default_storage.listdir(prefix)
        found = {f"{prefix}/{name}".lstrip("/") for name in files}
        for directory in directories:
            found |= walk(f"{prefix}/{directory}".lstrip("/"))
        return found

    return walk("")
