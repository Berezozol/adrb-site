"""Demo events in `content/demo/events.json` (critique fixes, stage E3, AC-66).

The short description no longer repeats the word "example" (the title already says it); the long
`description_*` is not touched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

EVENTS_FILE = Path(__file__).resolve().parents[2] / "content" / "demo" / "events.json"
EVENTS = [
    pytest.param(obj["fields"], id=obj["fields"]["slug"])
    for obj in json.loads(EVENTS_FILE.read_text(encoding="utf-8"))
]


def test_demo_events_file_has_six_events():
    assert len(EVENTS) == 6


@pytest.mark.parametrize("fields", EVENTS)
def test_demo_event_title_keeps_the_example_mark(fields):
    assert "(пример)" in fields["title_sr"]


@pytest.mark.parametrize("fields", EVENTS)
def test_demo_event_summary_sr_starts_with_the_confirmation_note_and_drops_the_example_phrase(
    fields,
):
    assert fields["summary_sr"].startswith("Датум и програм нису потврђени.")
    assert "Пример за демонстрацију" not in fields["summary_sr"]


@pytest.mark.parametrize("fields", EVENTS)
def test_demo_event_summary_en_starts_with_the_confirmation_note_and_drops_the_demo_phrase(fields):
    assert fields["summary_en"].startswith("The date and programme are not confirmed.")
    assert "Demo example" not in fields["summary_en"]


@pytest.mark.parametrize("fields", EVENTS)
def test_demo_event_summary_default_field_matches_serbian(fields):
    assert fields["summary"] == fields["summary_sr"]


@pytest.mark.parametrize("fields", EVENTS)
def test_demo_event_description_is_not_changed(fields):
    assert fields["description_sr"].startswith(
        "<p><strong>Пример за демонстрацију сајта: датум и програм нису потврђени.</strong></p>"
    )
