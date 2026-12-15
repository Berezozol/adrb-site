"""F7 (AC-10) of docs/proposals/2026-12-15-home-critique-2.md: the note in schedule.json.

The note keeps the weather condition and "the time is not confirmed" as two sentences without a
dash; the request to phone lives in the answer card only (team lead decision 2026-12-15). The
rows are read straight from the seed file, no database.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SCHEDULE = Path(__file__).resolve().parents[2] / "content" / "schedule.json"


def observatory_rows() -> list[dict[str, str]]:
    rows = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    found = [
        r["fields"]
        for r in rows
        if r["model"] == "society.openinghours" and r["fields"]["venue"] == "observatory"
    ]
    assert found, "the seed has no observatory hours"
    return found


@pytest.mark.parametrize("field", ["note", "note_sr", "note_en"])
def test_schedule_note_has_no_dash_inside_the_phrase(field):
    for fields in observatory_rows():
        assert not re.search(r"[—–]|\s-\s", fields[field]), fields[field]


def test_schedule_note_is_the_weather_condition_and_the_unconfirmed_time():
    for fields in observatory_rows():
        assert fields["note_sr"] == "Само када је ведро и не дува ветар. Време није потврђено."
        assert fields["note"] == fields["note_sr"]
        assert fields["note_en"] == (
            "Only when the sky is clear and there is no wind. The time is not confirmed."
        )


def test_schedule_note_does_not_ask_to_phone():
    for fields in observatory_rows():
        assert not re.search(r"телефон|phone", fields["note_sr"] + fields["note_en"], re.I)
