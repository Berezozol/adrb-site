"""Pinned images and request-body limits, read as text (stage 9 rest, AC-17; spec P4, P5.1).

No Docker is needed: the Dockerfile, the compose file and the Caddyfile are plain text.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from apps.blog.models import OBSERVATION_PHOTOS_MAX
from apps.core.images import PHOTO_MAX_BYTES

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PINNED = re.compile(r"^[a-z0-9][\w./-]*:[\w.-]+@sha256:[0-9a-f]{64}$")


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _dockerfile_images() -> list[str]:
    """Every external image reference: `FROM <image>` and `COPY --from=<image>` (not stages)."""
    stages: set[str] = set()
    images: list[str] = []
    for raw in _read("Dockerfile").splitlines():
        line = raw.strip()
        from_match = re.match(r"FROM\s+(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", line, re.IGNORECASE)
        if from_match:
            if from_match.group(1) not in stages:
                images.append(from_match.group(1))
            if from_match.group(2):
                stages.add(from_match.group(2))
            continue
        copy_match = re.match(r"COPY\s+(?:--\S+\s+)*?--from=(\S+)", line, re.IGNORECASE)
        if copy_match and copy_match.group(1) not in stages:
            images.append(copy_match.group(1))
    return images


def _compose_images() -> list[str]:
    return [
        match.group(1).strip().strip("\"'")
        for match in re.finditer(r"^\s*image:\s*(\S+)", _read("docker-compose.yml"), re.MULTILINE)
    ]


def test_dockerfile_has_the_images_the_build_needs():
    """Guards the parser: the three known references are found (names, not digests)."""
    names = {image.split(":")[0] for image in _dockerfile_images()}

    assert names >= {"python", "ghcr.io/astral-sh/uv"}
    assert len(_dockerfile_images()) >= 3


@pytest.mark.parametrize("image", _dockerfile_images() or ["<none found>"])
def test_dockerfile_image_is_pinned_by_tag_and_index_digest(image):
    assert PINNED.match(image), f"{image!r} is not <name>:<tag>@sha256:<64 hex>"


def test_compose_has_the_database_and_proxy_images():
    names = {image.split(":")[0] for image in _compose_images()}

    assert names == {"postgres", "caddy"}


@pytest.mark.parametrize("image", _compose_images() or ["<none found>"])
def test_compose_image_is_pinned_by_tag_and_index_digest(image):
    assert PINNED.match(image), f"{image!r} is not <name>:<tag>@sha256:<64 hex>"


# --- request body limits of Caddy (P4) ----------------------------------------------------------


def _block_body(text: str, start: int) -> str:
    """Text between the `{` at/after `start` and its matching `}` (indentation-independent)."""
    begin = text.index("{", start)
    depth = 0
    for position in range(begin, len(text)):
        depth += {"{": 1, "}": -1}.get(text[position], 0)
        if depth == 0:
            return text[begin + 1 : position]
    raise AssertionError("unbalanced braces in the Caddyfile")


def _max_sizes(caddyfile: str) -> dict[str, int]:
    """`handle` matcher -> `request_body max_size` in bytes (MB = 10^6, as in Caddy)."""
    sizes: dict[str, int] = {}
    for match in re.finditer(r"^\s*handle\s*([^\s{]*)\s*\{", caddyfile, re.MULTILINE):
        body = _block_body(caddyfile, match.start())
        limit = re.search(r"request_body\s*\{\s*max_size\s+(\d+)\s*(MB|KB|GB)\s*\}", body)
        if limit:
            unit = {"KB": 10**3, "MB": 10**6, "GB": 10**9}[limit.group(2)]
            sizes[match.group(1) or "*"] = int(limit.group(1)) * unit
    return sizes


def test_caddyfile_admin_accepts_70mb_and_the_rest_of_the_site_1mb():
    sizes = _max_sizes(_read("infra/Caddyfile"))

    assert sizes == {"/admin/*": 70_000_000, "*": 1_000_000}


def test_caddyfile_both_limits_are_written_with_the_documented_values():
    text = _read("infra/Caddyfile")

    assert "max_size 70MB" in text
    assert "max_size 1MB" in text


def test_caddyfile_admin_limit_fits_a_post_with_the_cover_and_all_photos():
    """One save of a post sends the cover and up to 12 photos at once, each up to 5 MiB."""
    worst_case = (1 + OBSERVATION_PHOTOS_MAX) * PHOTO_MAX_BYTES

    assert OBSERVATION_PHOTOS_MAX == 12
    assert _max_sizes(_read("infra/Caddyfile"))["/admin/*"] >= worst_case


def test_caddyfile_admin_handle_comes_before_the_general_one():
    text = _read("infra/Caddyfile")

    admin = re.search(r"handle\s+" + re.escape("/admin/*"), text)
    general = re.search(r"handle\s*\{", text)
    assert admin and general
    assert admin.start() < general.start()
