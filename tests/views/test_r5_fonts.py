"""Fonts of the "Klub uživo" refinement: Unbounded (headings) and Alegreya Sans (text)
(docs/proposals/2026-12-13-klub-ziv.md, AC-1, AC-2, AC-3, AC-4; the unicode-range text check
comes from R5, docs/proposals/2026-12-11-r5-weight.md).
"""

from __future__ import annotations

import hashlib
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
    "unbounded.woff2",
    "alegreya-sans-regular.woff2",
    "alegreya-sans-medium.woff2",
    "alegreya-sans-bold.woff2",
    "alegreya-sans-italic.woff2",
}
LICENSES = {"OFL-Unbounded.txt", "OFL-AlegreyaSans.txt"}
# (family, file, style, weight): Unbounded is one variable file narrowed to 500-600.
FACES = [
    ("Alegreya Sans", "alegreya-sans-bold.woff2", "normal", "700"),
    ("Alegreya Sans", "alegreya-sans-italic.woff2", "italic", "400"),
    ("Alegreya Sans", "alegreya-sans-medium.woff2", "normal", "500"),
    ("Alegreya Sans", "alegreya-sans-regular.woff2", "normal", "400"),
    ("Unbounded", "unbounded.woff2", "normal", "500 600"),
]
# The unicode-range of the R5 subsets: the new faces must keep it as it was ("the same as now").
R5_UNICODE_RANGE = (
    "U+0000-017F,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0300-0301,"
    "U+0400-045F,U+0490-0491,U+2000-206F,U+20AC,U+2116,U+2122,U+2190-2193,U+2212,"
    "U+2215,U+2248,U+2260,U+2264-2265,U+FEFF,U+FFFD"
)
# Not in the fonts even before subsetting: drawn by the system font.
KNOWN_FALLBACK = {"✓", "✕"}
PRELOADED = {"unbounded.woff2", "alegreya-sans-regular.woff2"}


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


# --- AC-2: files --------------------------------------------------------------------------------


def test_fonts_folder_holds_exactly_the_new_files_and_no_adrb_or_rubik_leftovers():
    names = {p.name for p in FONTS.iterdir()}
    assert names == FONT_FILES | LICENSES | {"README.md"}


def test_font_files_are_woff2_and_unbounded_is_lighter_than_the_full_variable_file():
    for name in FONT_FILES:
        assert (FONTS / name).read_bytes()[:4] == b"wOF2", name
    assert (FONTS / "unbounded.woff2").stat().st_size < 117_132  # narrowed by wght
    assert sum((FONTS / n).stat().st_size for n in FONT_FILES) <= 250 * 1024


@pytest.mark.parametrize("license_name", sorted(LICENSES))
def test_license_files_hold_the_ofl_text(license_name):
    text = (FONTS / license_name).read_text(encoding="utf-8")
    assert "sil open font license" in text.lower()
    assert "version 1.1" in text.lower()


@pytest.mark.parametrize("name", sorted(FONT_FILES))
def test_fonts_readme_names_each_file_with_size_sha256_and_axis(name):
    readme = (FONTS / "README.md").read_text(encoding="utf-8")
    assert f"`{name}`" in readme
    data = (FONTS / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() in readme, f"sha256 of {name}"
    size = len(data)
    assert f"{size:,} B" in readme or f"{size} B" in readme, f"size of {name} in bytes"
    assert "wght" in readme


# --- AC-3: @font-face ---------------------------------------------------------------------------


def test_font_faces_declare_the_new_families_weights_and_files():
    faces = font_faces()
    got = sorted(
        (
            f["font-family"].strip('"'),
            re.search(r"fonts/([\w.-]+)", f["src"]).group(1),  # type: ignore[union-attr]
            f["font-style"],
            f["font-weight"],
        )
        for f in faces
    )
    assert got == FACES
    assert all(f["font-display"] == "swap" for f in faces)


def test_font_faces_share_the_unicode_range_of_the_r5_subsets():
    ranges = {f["unicode-range"].replace(" ", "") for f in font_faces()}
    assert ranges == {R5_UNICODE_RANGE}


def test_font_faces_do_not_mention_adrb_rubik_or_source():
    joined = " ".join(f"{f['font-family']} {f['src']}" for f in font_faces())
    for word in ("ADRB", "Rubik", "Source", "adrb-"):
        assert word.lower() not in joined.lower(), word


# --- AC-4: stacks -------------------------------------------------------------------------------


def test_font_stacks_start_with_the_new_families():
    css = CSS.read_text(encoding="utf-8")
    assert re.search(r'--font-display:\s*"Unbounded",', css)
    assert re.search(r'--font-body:\s*"Alegreya Sans",', css)
    assert re.search(r'--font-accent:\s*"Alegreya Sans",', css)  # Р2: no Rubik
    assert re.search(r"--font-head:\s*var\(--font-display\)", css)
    assert re.search(r"--font:\s*var\(--font-body\)", css)
    for gone in ("ADRB Serif", "ADRB Sans", "Rubik", "Source Serif 4", "Source Sans 3"):
        assert gone not in css, gone


def test_unicode_range_covers_serbian_cyrillic_latin_and_punctuation():
    ranges = parse_unicode_range(font_faces()[0]["unicode-range"])
    for char in "АБВГДЂЕЖЗИЈКЛЉМНЊОПРСТЋУФХЦЧЏШабвгдђежзијклљмнњопрстћуфхцчџш":
        assert in_ranges(char, ranges), char
    for char in "ČĆĐŠŽčćđšžAZaz09":
        assert in_ranges(char, ranges), char
    for char in "–—„“”’…°·±−←→€№":
        assert in_ranges(char, ranges), char


# --- AC-1: preload ------------------------------------------------------------------------------


@pytest.mark.usefixtures("forecast_mock")
@pytest.mark.parametrize("path", ["/sr/", "/en/", "/sr-latn/", "/sr/prognoza/"])
def test_head_preloads_unbounded_and_alegreya_regular_only(client, path):
    response = client.get(path)
    assert response.status_code == 200
    html = response.content.decode()
    preloads = [n for n in link_tags(parse(html), "preload") if n.get("as") == "font"]
    hrefs = [n.get("href") or "" for n in preloads]
    assert sorted(h.rsplit("/", 1)[-1] for h in hrefs) == sorted(PRELOADED)
    for node in preloads:
        assert node.get("type") == "font/woff2"
        assert "crossorigin" in node.attrs
    for href in hrefs:
        assert finders.find(href.removeprefix(settings.STATIC_URL)), href
    assert "adrb-" not in html
    assert "rubik" not in html.lower()


# --- site texts stay inside the subset ----------------------------------------------------------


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
