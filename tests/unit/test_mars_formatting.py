"""Freshness text and state of a rover's photos (spec stage-5, 6.3.5; AC-8).

Texts are checked under `translation.override("sr")` and `("en")`; whitespace produced by
`timesince` is normalized.
"""

from __future__ import annotations

import re
from datetime import UTC, timedelta

import pytest
from django.utils import translation

from apps.mars.services import REFRESH_INTERVAL, rover_freshness
from tests.mars_factories import MARS_NOW

pytestmark = pytest.mark.unit

NOW = MARS_NOW.astimezone(UTC)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def _fresh(rover, age, lang):
    fetched = None if age is None else NOW - age
    with translation.override(lang):
        result = rover_freshness(rover, fetched, NOW)
    return result.state, _norm(result.text)


H = timedelta(hours=1)
CASES = [
    (None, "missing", "Персеверанс: још нема снимака", "Perseverance: no photos yet"),
    (2 * H, "fresh", "Персеверанс: ажурирано пре 2 сата", "Perseverance: updated 2 hours ago"),
    (9 * H, "fresh", "Персеверанс: ажурирано пре 9 сати", "Perseverance: updated 9 hours ago"),
    (
        9 * H + timedelta(minutes=1),
        "stale",
        "Персеверанс: ажурирано пре 9 сати",
        "Perseverance: updated 9 hours ago",
    ),
    (
        timedelta(days=3),
        "stale",
        "Персеверанс: ажурирано пре 3 дана",
        "Perseverance: updated 3 days ago",
    ),
]
IDS = ["missing", "2h", "9h-boundary", "9h1m", "3d"]


@pytest.mark.parametrize(("age", "state", "sr", "en"), CASES, ids=IDS)
def test_rover_freshness_perseverance_returns_state_and_text(age, state, sr, en):
    assert _fresh("perseverance", age, "sr") == (state, sr)
    assert _fresh("perseverance", age, "en") == (state, en)


def test_rover_freshness_curiosity_uses_its_own_name():
    assert _fresh("curiosity", 2 * H, "en") == ("fresh", "Curiosity: updated 2 hours ago")
    assert _fresh("curiosity", None, "sr") == ("missing", "Кјуриосити: још нема снимака")


def test_rover_freshness_result_carries_the_rover_and_the_time():
    with translation.override("en"):
        result = rover_freshness("curiosity", NOW - 2 * H, NOW)
    assert result.rover == "curiosity"
    assert result.fetched_at == NOW - 2 * H
    assert result.rover_label == "Curiosity"


def test_rover_freshness_missing_has_no_time():
    with translation.override("en"):
        assert rover_freshness("perseverance", None, NOW).fetched_at is None


def test_refresh_interval_is_three_hours():
    assert timedelta(hours=3) == REFRESH_INTERVAL
