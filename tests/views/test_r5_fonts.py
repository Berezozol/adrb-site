"""R5 page weight: subset fonts, @font-face with unicode-range, preload in <head>
(docs/proposals/2026-12-11-r5-weight.md, AC-1, AC-2, AC-3, AC-7).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.staticfiles import finders

from tests.html_helpers import link_tags, parse

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

BASE = Path(settings.BASE_DIR)
FONTS = BASE / "static" / "fonts"
CSS = BASE / "static" / "css" / "main.css"

FONT_FILES = {
    "adrb-serif-roman.woff2",
    "adrb-serif-italic.woff2",
    "adrb-sans-upright.woff2",
    "adrb-sans-italic.woff2",
}
# (family, file, style, weight) — weights match the axes kept in each file (static/fonts/README.md).
FACES = [
    ("ADRB Serif", "adrb-serif-roman.woff2", "normal", "700"),
    ("ADRB Serif", "adrb-serif-italic.woff2", "italic", "400 700"),
    ("ADRB Sans", "adrb-sans-upright.woff2", "normal", "200 900"),
    ("ADRB Sans", "adrb-sans-italic.woff2", "italic", "200 900"),
]
# Not in Source Serif 4 / Source Sans 3 even before subsetting: drawn by the system font.
KNOWN_FALLBACK = {"✓", "✕"}


def font_faces() -> list[dict[str, str]]:
    faces = []
    for body in re.findall(r"@font-face\s*\{([^}]*)\}", CSS.read_text(encoding="utf-8")):
        props = dict(
            (key.strip(), value.strip())
            for key, _, value in (part.partition(":") for part in body.split(";"))
            if key.strip()
        )
        faces.append(props)
    return faces


def parse_unicode_range(value: str) -> list[tuple[int, int]]:
    ranges = []
    for item in value.split(","):
        item = item.strip().upper().removeprefix("U+")
        low, _, high = item.partition("-")
        ranges.append((int(low, 16), int(high or low, 16)))
    return ranges


def in_ranges(char: str, ranges: list[tuple[int, int]]) -> bool:
    return any(low <= ord(char) <= high for low, high in ranges)


# --- AC-1: files --------------------------------------------------------------------------------


def test_fonts_folder_holds_only_the_four_subsets_with_their_licenses():
    woff2 = {p.name for p in FONTS.glob("*.woff2")}
    assert woff2 == FONT_FILES
    assert {p.name for p in FONTS.glob("LICENSE-*.md")} == {
        "LICENSE-SourceSerif4.md",
        "LICENSE-SourceSans3.md",
    }
    for name in FONT_FILES:
        data = (FONTS / name).read_bytes()
        assert data[:4] == b"wOF2", name
        assert len(data) < 200_000, (name, len(data))
    assert sum((FONTS / n).stat().st_size for n in FONT_FILES) <= 500_000


def test_fonts_readme_documents_the_rename_and_every_file():
    readme = (FONTS / "README.md").read_text(encoding="utf-8")
    assert "Reserved Font Name" in readme
    assert "ADRB Serif" in readme and "ADRB Sans" in readme
    for name in FONT_FILES:
        assert f"`{name}`" in readme, name


# --- AC-2: @font-face ---------------------------------------------------------------------------


def test_font_faces_use_the_renamed_families_with_unicode_range():
    faces = font_faces()
    got = [
        (
            f["font-family"].strip('"'),
            re.search(r"fonts/([\w.-]+)", f["src"]).group(1),  # type: ignore[union-attr]
            f["font-style"],
            f["font-weight"],
        )
        for f in faces
    ]
    assert got == FACES
    ranges = {f["unicode-range"] for f in faces}
    assert len(ranges) == 1, "all four faces share one unicode-range"
    assert all(f["font-display"] == "swap" for f in faces)
    assert "Source" not in "".join(f["font-family"] for f in faces)


def test_font_stacks_start_with_the_renamed_families():
    css = CSS.read_text(encoding="utf-8")
    assert re.search(r'--font:"ADRB Sans",', css)
    assert re.search(r'--font-head:"ADRB Serif",', css)
    assert '"Source Serif 4"' not in css and '"Source Sans 3"' not in css


def test_unicode_range_covers_serbian_cyrillic_latin_and_punctuation():
    ranges = parse_unicode_range(font_faces()[0]["unicode-range"])
    for char in "АБВГДЂЕЖЗИЈКЛЉМНЊОПРСТЋУФХЦЧЏШабвгдђежзијклљмнњопрстћуфхцчџш":
        assert in_ranges(char, ranges), char
    for char in "ČĆĐŠŽčćđšžAZaz09":
        assert in_ranges(char, ranges), char
    for char in "–—„“”’…°·±−←→€№":
        assert in_ranges(char, ranges), char


# --- AC-3: preload ------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", ["sr", "sr-latn", "en"])
def test_head_preloads_the_two_upright_subsets_only(client, lang):
    response = client.get(f"/{lang}/")
    assert response.status_code == 200
    preloads = [
        n for n in link_tags(parse(response.content.decode()), "preload") if n.get("as") == "font"
    ]
    hrefs = [n.get("href") or "" for n in preloads]
    assert [h.rsplit("/", 1)[-1] for h in hrefs] == [
        "adrb-serif-roman.woff2",
        "adrb-sans-upright.woff2",
    ]
    for node in preloads:
        assert node.get("type") == "font/woff2"
        assert "crossorigin" in node.attrs
    for href in hrefs:
        found = finders.find(href.removeprefix(settings.STATIC_URL))
        assert found, href
        assert Path(str(found)).name in FONT_FILES


# --- AC-7: site texts stay inside the subset ----------------------------------------------------


def test_texts_in_content_locale_and_templates_stay_inside_unicode_range():
    """Checks the CSS unicode-range, not the cmap of the files: the subset build keeps every code
    of the range that the upstream fonts had (checked in the R5 review with fontTools)."""
    ranges = parse_unicode_range(font_faces()[0]["unicode-range"])
    files = [
        *(BASE / "content").rglob("*.json"),
        *(BASE / "locale").rglob("*.po"),
        *(BASE / "templates").rglob("*.html"),
    ]
    assert files
    outside: dict[str, set[str]] = {}
    for path in files:
        for char in set(path.read_text(encoding="utf-8")):
            if char in KNOWN_FALLBACK or char in "\n\r\t" or in_ranges(char, ranges):
                continue
            outside.setdefault(str(path.relative_to(BASE)), set()).add(f"U+{ord(char):04X}")
    assert outside == {}
