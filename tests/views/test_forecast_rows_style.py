"""Per-night "no forecast" rows are plain grey lines, not dashed boxes (critique fixes, stage E3).

The dashed frame stays on the block `forecast-empty` (no snapshots, class `empty-state`) and on
the single "not available" line of the state `all_unavailable` (class `empty`, no `data-date`).
The lines of single nights (with `data-date`) are plain grey text and must not look like an error
state.
"""

from __future__ import annotations

from datetime import date

import pytest
import time_machine

from apps.society.models import OpeningHours
from tests.html_helpers import Node, classes, parse
from tests.sky_factories import (
    T1,
    T2,
    make_cover,
    make_observatory_hours,
    make_site_settings,
    utc,
)

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

FRI, SAT = date(2026, 12, 11), date(2026, 12, 12)


@pytest.fixture(autouse=True)
def conditions():
    make_observatory_hours()
    make_site_settings()


def fetch(client, path: str, at=T1) -> Node:
    with time_machine.travel(at, tick=False):
        response = client.get(path)
    assert response.status_code == 200
    return parse(response.content.decode())


@pytest.mark.parametrize("path", ["/sr/prognoza/", "/en/prognoza/", "/sr/"])
def test_not_available_night_rows_have_no_dashed_frame_class(client, path):
    # Mondays only: nights 11 and 12 are ordinary (an observatory evening without data is a
    # state card since N10, not a row)
    OpeningHours.objects.all().delete()
    make_observatory_hours(weekdays=(1,))
    make_cover([date(2026, 12, 10)], now=T1)  # nights 11 and 12 are "unavailable"
    rows = fetch(client, path).find_all("forecast-no-data")
    assert [r.get("data-date") for r in rows] == ["2026-12-11", "2026-12-12"]
    assert all("empty" not in classes(r) for r in rows)


def test_not_yet_night_row_has_no_dashed_frame_class(client):
    make_cover([FRI, SAT], now=T2)
    (row,) = fetch(client, "/sr/prognoza/", at=T2).find_all("forecast-no-data")
    assert row.get("data-reason") == "not_yet"
    assert "empty" not in classes(row)


@pytest.mark.parametrize("path", ["/sr/prognoza/", "/sr/"])
def test_block_without_any_snapshot_keeps_the_dashed_frame(client, path):
    block = fetch(client, path).one("forecast-empty")
    assert "empty-state" in classes(block)


@pytest.mark.parametrize("path", ["/sr/prognoza/", "/sr/"])
def test_line_for_no_night_available_keeps_the_dashed_frame(client, path):
    make_cover([date(2026, 12, d) for d in (6, 7, 8, 9)], now=utc(2026, 12, 6, 12))
    (line,) = fetch(client, path).find_all("forecast-no-data")
    assert line.get("data-reason") == "unavailable"
    assert line.get("data-date") is None
    assert "empty" in classes(line)
