"""AC-25: the model texts of the "Klub uzivo" refinement are translated into sr, not fuzzy.

Checked by the sr text (the en msgid wording may be refined by the content editor).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.unit.test_admin_strings import _entries

pytestmark = pytest.mark.unit

PO_PATH = Path(__file__).resolve().parents[2] / "locale" / "sr" / "LC_MESSAGES" / "django.po"

# en msgid (spec proposal) -> sr msgstr.
STRINGS = {
    "Tap to watch a whole lunar month": "Додирните да видите читав лунарни месец",
    "One lunar month in a few seconds…": "Један лунарни месец за неколико секунди…",
    "Speed up time": "Убрзај време",
    "Normal speed": "Нормалан ход",
    "Diagram: Venus, Earth, Mars, Jupiter and Saturn orbit the Sun "
    "(an illustration, not the real positions)": "Шема: Венера, Земља, Марс, Јупитер и Сатурн "
    "круже око Сунца (илустрација, не прави положаји)",
    "The diagram is an illustration, not the real positions of the planets.": (
        "Шема је илустрација, не прави положаји планета."
    ),
    "Earth": "Земља",
    "Observatory dome and a telescope turning towards Saturn": (
        "Купола опсерваторије и телескоп који се окреће ка Сатурну"
    ),
    "Point the telescope at Saturn": "Усмери телескоп на Сатурн",
    "Turn the telescope back": "Врати телескоп",
    "The rover drives across the surface of Mars. Press to make it stop and take pictures.": (
        "Марсоход вози по површи Марса. Притисните да застане и сними."
    ),
    "The rover drives across the surface; hover or tap and it stops to take pictures.": (
        "Марсоход вози по површи; наведите или додирните и он стаје да снима."
    ),
    "It has stopped to take pictures. The pictures are below, with the name of their author.": (
        "Стао је да снима. Снимци су испод, са именом аутора."
    ),
    "Illustration, not to scale.": "Илустрација, није у размери.",
    "ISS": "МКС",
}


@pytest.fixture(scope="module")
def entries() -> list[dict[str, object]]:
    return _entries(PO_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize("msgid", list(STRINGS), ids=[m[:40] for m in STRINGS])
def test_model_string_is_an_active_translated_entry_in_the_sr_catalog(msgid, entries):
    matches = [e for e in entries if e["msgstr"] == STRINGS[msgid] and not e["obsolete"]]
    assert matches, f"no active entry with msgstr {STRINGS[msgid]!r}"
    assert all(not e["fuzzy"] for e in matches)
    exact = [e for e in matches if e["msgid"] == msgid]
    assert exact, f"msgid {msgid!r} is missing (en wording changed? ask the content editor)"


def test_no_active_entry_of_the_catalog_has_an_empty_translation_or_fuzzy_flag(entries):
    active = [e for e in entries if not e["obsolete"] and e["msgid"]]
    assert [e["msgid"] for e in active if not e["msgstr"]] == []
    assert [e["msgid"] for e in active if e["fuzzy"]] == []
