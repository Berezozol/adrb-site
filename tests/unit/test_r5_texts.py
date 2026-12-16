"""Text review R5: the catalogs and content fixtures read cleanly on every language
(docs/proposals/2026-12-15-texts-fonts.md, AC-1 .. AC-4 and AC-7).

The .po files are parsed here by a small parser (polib is not in the image): msgctxt, msgid,
msgid_plural, msgstr[n], multi-line strings, flags; obsolete (`#~`) entries are skipped.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from django.conf import settings

pytestmark = pytest.mark.unit

BASE = Path(settings.BASE_DIR)
LOCALE = BASE / "locale"
CONTENT = BASE / "content"

CYRILLIC_RE = re.compile(r"[Ѐ-ӿ]")
LATIN_RE = re.compile(r"[A-Za-zÀ-ɏ]")
WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)
PLACEHOLDER_RE = re.compile(r"%\([A-Za-z_]\w*\)[sdif]|%[sdif]|\{[A-Za-z_]\w*\}")
TAG_RE = re.compile(r"</?\s*([A-Za-z][A-Za-z0-9]*)")


@dataclass
class Entry:
    msgctxt: str | None = None
    msgid: str = ""
    msgid_plural: str | None = None
    msgstr: dict[int, str] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    line: int = 0

    @property
    def label(self) -> str:
        return f"line {self.line}: {self.msgid[:60]!r}"


def _unquote(raw: str) -> str:
    return json.loads(raw)


def parse_po(text: str) -> list[Entry]:
    """Parse live entries (header included as the entry with an empty msgid)."""
    entries: list[Entry] = []
    current: Entry | None = None
    target: tuple[str, int] | None = None
    flags: set[str] = set()

    def store(value: str) -> None:
        assert current is not None and target is not None
        kind, index = target
        if kind == "msgctxt":
            current.msgctxt = (current.msgctxt or "") + value
        elif kind == "msgid":
            current.msgid += value
        elif kind == "msgid_plural":
            current.msgid_plural = (current.msgid_plural or "") + value
        else:
            current.msgstr[index] = current.msgstr.get(index, "") + value

    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("#~"):
            continue
        if line.startswith("#,"):
            flags = {f.strip() for f in line[2:].split(",")}
            continue
        if line.startswith("#"):
            continue
        match = re.match(r"(msgctxt|msgid_plural|msgid|msgstr(?:\[(\d+)\])?)\s+(\".*\")$", line)
        if match:
            keyword = match.group(1)
            value = _unquote(match.group(3))
            starts_entry = keyword == "msgctxt" or (
                keyword == "msgid" and (target is None or target[0] == "msgstr")
            )
            if starts_entry:
                current = Entry(flags=flags, line=number)
                entries.append(current)
                flags = set()
            if keyword.startswith("msgstr"):
                target = ("msgstr", int(match.group(2) or 0))
            else:
                target = (keyword, 0)
            store(value)
        elif line.startswith('"') and target is not None:
            store(_unquote(line))
    return entries


def _entries(lang: str) -> list[Entry]:
    path = LOCALE / lang / "LC_MESSAGES" / "django.po"
    assert path.is_file(), f"{path} is missing"
    return [e for e in parse_po(path.read_text(encoding="utf-8")) if e.msgid]


def _translations(lang: str) -> list[tuple[Entry, int, str]]:
    return [(e, i, s) for e in _entries(lang) for i, s in sorted(e.msgstr.items())]


def placeholders(text: str) -> Counter[str]:
    return Counter(PLACEHOLDER_RE.findall(text))


def html_tags(text: str) -> Counter[str]:
    return Counter(t.lower() for t in TAG_RE.findall(text))


def mixed_words(text: str) -> list[str]:
    """Words (runs of letters) that mix Cyrillic and Latin letters."""
    return [w for w in WORD_RE.findall(text) if CYRILLIC_RE.search(w) and LATIN_RE.search(w)]


def plain_text(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


# --- the parser itself --------------------------------------------------------------------------

SAMPLE_PO = """
msgid ""
msgstr ""
"Language: sr\\n"

#, fuzzy, python-format
msgid "Hello %(name)s"
msgstr ""
"Zdravo "
"%(name)s"

msgctxt "menu"
msgid "File"
msgstr "Fajl"

msgid "One"
msgid_plural "Many"
msgstr[0] "a"
msgstr[1] ""

#~ msgid "Gone"
#~ msgstr ""
"""


def test_parse_po_sample_reads_context_plural_flags_and_skips_obsolete():
    entries = parse_po(SAMPLE_PO)
    assert [e.msgid for e in entries] == ["", "Hello %(name)s", "File", "One"]
    assert entries[1].flags == {"fuzzy", "python-format"}
    assert entries[1].msgstr == {0: "Zdravo %(name)s"}
    assert entries[2].msgctxt == "menu" and entries[2].msgstr == {0: "Fajl"}
    assert entries[3].msgid_plural == "Many" and entries[3].msgstr == {0: "a", 1: ""}


def test_helpers_find_placeholders_tags_and_mixed_words():
    assert placeholders("%(n)d of %s {x} %d") == Counter(["%(n)d", "%s", "{x}", "%d"])
    assert html_tags("<a href='x'>y</a><br/><B>") == Counter({"a": 2, "br": 1, "b": 1})
    assert mixed_words("Небо sky Mарс") == ["Mарс"]  # Latin M + Cyrillic
    assert mixed_words("Небо и Beograd") == []


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_catalog_is_parsed_in_full(lang):
    path = LOCALE / lang / "LC_MESSAGES" / "django.po"
    declared = len(re.findall(r"^msgid ", path.read_text(encoding="utf-8"), re.M))
    assert declared == len(_entries(lang)) + 1  # + the header
    assert len(_entries(lang)) > 300


# --- AC-1: no empty and no fuzzy entries --------------------------------------------------------


def test_sr_catalog_has_no_empty_translations():
    empty = [f"{e.label} [{i}]" for e, i, s in _translations("sr") if not s.strip()]
    assert empty == []


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_catalog_has_no_fuzzy_entries(lang):
    assert [e.label for e in _entries(lang) if "fuzzy" in e.flags] == []


# --- AC-2: placeholders and HTML tags survive translation ---------------------------------------


def _sources(entry: Entry, index: int) -> list[str]:
    sources = [entry.msgid]
    if entry.msgid_plural is not None and index > 0:
        sources.append(entry.msgid_plural)
    return sources


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_translations_keep_placeholders_of_the_source(lang):
    bad = []
    for entry, index, text in _translations(lang):
        if not text.strip():
            continue
        # A plural form may drop the number (e.g. "one post"), so it must match either source.
        if not any(placeholders(text) == placeholders(s) for s in _sources(entry, index)) and not (
            entry.msgid_plural is not None
            and set(placeholders(text)) <= set(placeholders(entry.msgid_plural))
            and not placeholders(text) - placeholders(entry.msgid_plural)
        ):
            bad.append(f"{entry.label} [{index}] -> {text[:60]!r}")
    assert bad == []


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_translations_keep_html_tags_of_the_source(lang):
    bad = []
    for entry, index, text in _translations(lang):
        if not text.strip():
            continue
        if not any(html_tags(text) == html_tags(s) for s in _sources(entry, index)):
            bad.append(f"{entry.label} [{index}] -> {text[:60]!r}")
    assert bad == []


# --- AC-3: one script per word ------------------------------------------------------------------


def test_en_translations_have_no_cyrillic():
    bad = [
        f"{e.label} [{i}] -> {s[:60]!r}"
        for e, i, s in _translations("en")
        if s.strip() and CYRILLIC_RE.search(s)
    ]
    assert bad == []


def test_sr_translations_have_no_words_mixing_cyrillic_and_latin():
    bad = [
        f"{e.label} [{i}] -> {mixed_words(s)}" for e, i, s in _translations("sr") if mixed_words(s)
    ]
    assert bad == []


# --- AC-4: content fixtures ---------------------------------------------------------------------


def _content_files() -> list[Path]:
    demo = CONTENT / "demo"
    return sorted(CONTENT.glob("*.json")) + [
        demo / f"{n}.json" for n in ("blog", "events", "observations")
    ]


def _string_fields() -> list[tuple[str, dict[str, object]]]:
    found = []
    for path in _content_files():
        assert path.is_file(), f"{path} is missing"
        for obj in json.loads(path.read_text(encoding="utf-8")):
            where = f"{path.relative_to(CONTENT)}:{obj.get('model')}:pk={obj.get('pk')}"
            found.append((where, obj.get("fields", {})))
    return found


def test_content_files_are_found():
    assert len(_content_files()) >= 9 and len(_string_fields()) > 20


def test_content_translatable_fields_are_filled_in_both_languages():
    bad = []
    for where, fields in _string_fields():
        for name, value in fields.items():
            if not name.endswith("_sr"):
                continue
            other = fields.get(name[:-3] + "_en")
            has_sr = isinstance(value, str) and bool(value.strip())
            has_en = isinstance(other, str) and bool(other.strip())
            if name[:-3] + "_en" in fields and has_sr != has_en:
                bad.append(f"{where}.{name[:-3]}: sr={has_sr} en={has_en}")
    assert bad == []


def test_content_en_fields_have_no_cyrillic():
    bad = [
        f"{where}.{name}: {CYRILLIC_RE.search(plain_text(v)).group(0)!r} in {v[:50]!r}"
        for where, fields in _string_fields()
        for name, v in fields.items()
        if name.endswith("_en") and isinstance(v, str) and CYRILLIC_RE.search(plain_text(v))
    ]
    assert bad == []


def test_content_sr_fields_have_no_words_mixing_cyrillic_and_latin():
    bad = [
        f"{where}.{name}: {mixed_words(plain_text(v))}"
        for where, fields in _string_fields()
        for name, v in fields.items()
        if name.endswith("_sr") and isinstance(v, str) and mixed_words(plain_text(v))
    ]
    assert bad == []


# --- AC-7: terminology dictionary ---------------------------------------------------------------

# TODO(team lead): fill from the terminology dictionary of
# docs/proposals/2026-12-15-texts-review.md as (forbidden variant, why / term to use instead).
# Matched case-insensitively as a substring.
FORBIDDEN_TERMS: list[tuple[str, str]] = [
    ("National Observatory", "en: People’s Observatory"),
    ("Night observation", "en: observing, not observation"),
    ("public observations", "en: public observing"),
    ("Projection:", "en: planetarium show"),
    ("projection lasts", "en: planetarium show"),
    ("the ADRB", "en: ADRB without the article"),
    ("most deserving", "en: calque of «најзаслужнији»"),
    ("Светлосна моћ", "sr: for f/… use «Жижни однос»"),
    ("Тип падавина", "sr: use «Врста»"),
    ("Тип догађаја", "sr: use «Врста»"),
    ("млад серп", "sr: use «срп»"),
    ("Ноћ између дана", "sr: use «Ноћ од датума»"),
    ("истог вечери", "sr: use «те исте вечери»"),
]


def find_forbidden(text: str, term: str) -> bool:
    return term.lower() in text.lower()


def _json_strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for v in value for s in _json_strings(v)]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _json_strings(v)]
    return []


def _all_texts() -> list[tuple[str, str]]:
    texts = []
    for lang_dir in sorted(LOCALE.iterdir()):
        po = lang_dir / "LC_MESSAGES" / "django.po"
        if po.is_file():
            for e, i, s in _translations(lang_dir.name):
                texts.append((f"{lang_dir.name}.po {e.label} [{i}]", s))
    for path in sorted(CONTENT.rglob("*.json")):
        if path.relative_to(CONTENT).parts[-1].startswith("media") or any(
            p.startswith("media") for p in path.relative_to(CONTENT).parts
        ):
            continue
        for s in _json_strings(json.loads(path.read_text(encoding="utf-8"))):
            texts.append((f"{path.relative_to(CONTENT)}: {s[:40]!r}", s))
    return texts


def test_forbidden_term_matching_is_case_insensitive_substring():
    assert find_forbidden("Наш Телескоп Рефрактор", "телескоп рефр")
    assert not find_forbidden("Наш телескоп", "рефрактор")


def test_text_sources_skip_media_fixtures_and_cover_po_and_content():
    where = [w for w, _ in _all_texts()]
    assert any(w.startswith("sr.po") for w in where)
    assert any(w.startswith("blog.json") for w in where)
    assert not any("media" in w.split(":")[0] for w in where)


@pytest.mark.parametrize(("term", "why"), FORBIDDEN_TERMS, ids=[t for t, _ in FORBIDDEN_TERMS])
def test_forbidden_term_is_absent_from_catalogs_and_content(term, why):
    hits = [w for w, s in _all_texts() if find_forbidden(s, term)]
    assert hits == [], f"{term!r} is forbidden ({why})"


# --- English typography: a curly apostrophe between letters --------------------------------------

STRAIGHT_APOSTROPHE = re.compile(r"[A-Za-z]'[A-Za-z]")


def test_en_catalog_uses_curly_apostrophes_between_letters():
    bad = [
        f"{e.label} [{i}] -> {s[:60]!r}"
        for e, i, s in _translations("en")
        if s.strip() and STRAIGHT_APOSTROPHE.search(s)
    ]
    assert bad == []


def test_content_en_fields_use_curly_apostrophes_between_letters():
    bad = [
        f"{where}.{name}: {v[:60]!r}"
        for where, fields in _string_fields()
        for name, v in fields.items()
        if name.endswith("_en") and isinstance(v, str) and STRAIGHT_APOSTROPHE.search(v)
    ]
    assert bad == []
