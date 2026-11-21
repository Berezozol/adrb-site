"""Unfold strings translated by the project catalog (spec unfold, AC-6, 6.5).

Every msgid of `apps.core.admin_strings.UNFOLD_STRINGS` must be translated on `sr`, keep its text on
`en`, and stay an active (not fuzzy, not obsolete) entry of `locale/sr/LC_MESSAGES/django.po`.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from django.utils.translation import gettext, override

from apps.core.admin_strings import UNFOLD_STRINGS

pytestmark = pytest.mark.unit

PO_PATH = Path(__file__).resolve().parents[2] / "locale" / "sr" / "LC_MESSAGES" / "django.po"

# Translations fixed by the spec (6.5); the rest is checked only for "translated at all".
FIXED_SR = {
    "Choose file to upload": "Изаберите датотеку за отпремање",
    "Date": "Датум",
    "Time": "Време",
    "ADRB administration": "Администрација АДРБ",
    "True": "Да",
    "False": "Не",
}

ALL_IDS = [m[:40] for m in UNFOLD_STRINGS]


def _entries(text: str) -> list[dict[str, object]]:
    """Minimal .po parser: msgid, msgstr, fuzzy flag and obsolete flag per entry."""
    entries: list[dict[str, object]] = []
    for block in text.split("\n\n"):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        obsolete = any(ln.startswith("#~") for ln in lines)
        fuzzy = any(ln.startswith("#,") and "fuzzy" in ln for ln in lines)
        current: str | None = None
        data: dict[str, list[str]] = {"msgid": [], "msgstr": []}
        for raw in lines:
            ln = raw[2:].strip() if raw.startswith("#~") else raw
            if ln.startswith("#"):
                continue
            if ln.startswith("msgid_plural"):
                current = None
            elif ln.startswith("msgid "):
                current = "msgid"
                ln = ln[len("msgid ") :]
            elif ln.startswith("msgstr"):
                current = "msgstr"
                ln = ln.split(" ", 1)[1] if " " in ln else ""
            if current and ln.startswith('"'):
                data[current].append(ast.literal_eval(ln))
        if data["msgid"]:
            entries.append(
                {
                    "msgid": "".join(data["msgid"]),
                    "msgstr": "".join(data["msgstr"]),
                    "obsolete": obsolete,
                    "fuzzy": fuzzy,
                }
            )
    return entries


@pytest.fixture(scope="module")
def sr_entries() -> list[dict[str, object]]:
    return _entries(PO_PATH.read_text(encoding="utf-8"))


def test_marker_module_has_unique_msgids_and_covers_the_strings_fixed_by_the_spec():
    assert len(set(UNFOLD_STRINGS)) == len(UNFOLD_STRINGS)
    assert set(FIXED_SR) <= set(UNFOLD_STRINGS) | {"ADRB administration"}
    assert {"Choose file to upload", "Date", "Time", "True", "False"} <= set(UNFOLD_STRINGS)


@pytest.mark.parametrize("msgid", UNFOLD_STRINGS, ids=ALL_IDS)
def test_unfold_msgid_is_translated_on_sr(msgid):
    with override("sr"):
        assert gettext(msgid) != msgid


@pytest.mark.parametrize("msgid", sorted(FIXED_SR), ids=sorted(FIXED_SR))
def test_fixed_msgid_has_the_translation_from_the_spec_on_sr(msgid):
    with override("sr"):
        assert gettext(msgid) == FIXED_SR[msgid]


@pytest.mark.parametrize("msgid", UNFOLD_STRINGS, ids=ALL_IDS)
def test_unfold_msgid_keeps_its_text_on_en(msgid):
    with override("en"):
        assert gettext(msgid) == msgid


@pytest.mark.parametrize("msgid", UNFOLD_STRINGS, ids=ALL_IDS)
def test_unfold_msgid_is_an_active_non_fuzzy_non_empty_entry_in_sr_catalog(msgid, sr_entries):
    matches = [e for e in sr_entries if e["msgid"] == msgid]
    assert matches, "msgid is missing from locale/sr/LC_MESSAGES/django.po"
    assert all(not e["obsolete"] for e in matches), "entry is obsolete (#~)"
    assert all(not e["fuzzy"] for e in matches), "entry is fuzzy"
    assert all(e["msgstr"] for e in matches), "empty msgstr"


def test_po_parser_reads_active_fuzzy_and_obsolete_entries():
    text = (
        'msgid ""\nmsgstr ""\n\n'
        '#, fuzzy\nmsgid "A"\nmsgstr "а"\n\n'
        'msgid "B"\nmsgstr "б"\n"в"\n\n'
        '#~ msgid "C"\n#~ msgstr "ц"\n'
    )
    by_id = {e["msgid"]: e for e in _entries(text)}
    assert by_id["A"]["fuzzy"] is True
    assert by_id["B"]["msgstr"] == "бв" and by_id["B"]["obsolete"] is False
    assert by_id["C"]["obsolete"] is True
