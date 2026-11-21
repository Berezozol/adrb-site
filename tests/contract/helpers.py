"""Contract properties shared by recorded-fixture and live tests (AC-5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from apps.mars.sources.mars_api import MarsApiPhotoPage

BASE_URL = "https://mars-api.test"
FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "upstream" / "mars_api"


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def assert_full_photo_page_properties(page: MarsApiPhotoPage, rover: str, limit: int = 50) -> None:
    assert 0 < len(page.items) <= limit
    for photo in page.items:
        assert photo.sample_type == "full", photo.id
        assert photo.rover == rover, photo.id
        assert photo.img_src == photo.images.full, photo.id
        assert photo.credit, f"photo {photo.id} has empty credit"
        assert isinstance(photo.credit, str)
        assert (photo.width is None) == (photo.height is None), photo.id
        if photo.width is not None and photo.height is not None:
            assert isinstance(photo.width, int) and photo.width > 0, photo.id
            assert isinstance(photo.height, int) and photo.height > 0, photo.id
    keys = [(p.sol, p.taken_at) for p in page.items]
    assert keys == sorted(keys, reverse=True), "order must be sol DESC, taken_at DESC"
