"""Texts and labels of the forecast (spec stage-4, 6.3.5, AC-14, AC-15).

Texts are checked under `translation.override("sr")` and `("en")`: the Serbian strings come from
the table of the specification, the English ones are the msgids. Names of sources are not
translated.
"""

import pytest
from django.utils import translation

from apps.sky.formatting import (
    cloud_level,
    precipitation_label,
    reason_text,
    seeing_label,
    transparency_label,
)
from apps.sky.verdict import Reason

pytestmark = pytest.mark.unit


def _reason(code, cloud=None, wind=None, source=None) -> Reason:
    return Reason(code=code, cloud=cloud, wind=wind, source=source)


REASONS = [
    (
        _reason("clear", cloud=15),
        "Ведро: облачност 15%, без падавина, слаб ветар.",
        "Clear sky: 15% cloud cover, no precipitation, little wind.",
    ),
    (
        _reason("precipitation"),
        "Очекују се падавине.",
        "Precipitation is expected.",
    ),
    (
        _reason("cloudy", cloud=85, source="Open-Meteo"),
        "Облачно: 85% неба (Open-Meteo).",
        "Overcast: 85% cloud cover (Open-Meteo).",
    ),
    (
        _reason("wind_strong", wind=11),
        "Јак ветар: око 11 m/s.",
        "Strong wind: about 11 m/s.",
    ),
    (
        _reason("partly_cloudy", cloud=40, source="7Timer"),
        "Делимично облачно: 40% неба (7Timer).",
        "Partly cloudy: 40% cloud cover (7Timer).",
    ),
    (
        _reason("wind", wind=9),
        "Ветровито: око 9 m/s.",
        "Windy: about 9 m/s.",
    ),
    (
        _reason("transparency_poor"),
        "Измаглица (слаба прозрачност неба).",
        "Hazy sky (poor transparency).",
    ),
    (
        _reason("single_source", source="Open-Meteo"),
        "Доступан је само један извор прогнозе (Open-Meteo).",
        "Only one forecast source is available (Open-Meteo).",
    ),
    (
        _reason("not_yet"),
        "Прогноза за ово вече још није доступна — појављује се око три дана унапред.",
        "The forecast for this evening is not available yet; it appears about three days ahead.",
    ),
    (
        _reason("no_session"),
        "Опсерваторија тог дана нема јавно посматрање.",
        "The observatory has no public observing on this day.",
    ),
]
REASON_IDS = [r[0].code for r in REASONS]


@pytest.mark.parametrize(("reason", "sr", "en"), REASONS, ids=REASON_IDS)
def test_reason_text_serbian_returns_table_string(reason, sr, en):
    with translation.override("sr"):
        assert str(reason_text(reason)) == sr


@pytest.mark.parametrize(("reason", "sr", "en"), REASONS, ids=REASON_IDS)
def test_reason_text_english_returns_msgid_string(reason, sr, en):
    with translation.override("en"):
        assert str(reason_text(reason)) == en


def test_reason_text_percent_sign_is_single_not_doubled():
    with translation.override("en"):
        assert "%%" not in str(reason_text(_reason("clear", cloud=15)))


# --- scale labels ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "sr", "en"),
    [
        (1, "одличан", "excellent"),
        (2, "одличан", "excellent"),
        (3, "добар", "good"),
        (4, "добар", "good"),
        (5, "просечан", "average"),
        (6, "лош", "poor"),
        (7, "лош", "poor"),
        (8, "лош", "poor"),
    ],
    ids=lambda v: str(v),
)
def test_seeing_label_code_returns_masculine_label(code, sr, en):
    with translation.override("sr"):
        assert str(seeing_label(code)) == sr
    with translation.override("en"):
        assert str(seeing_label(code)) == en


@pytest.mark.parametrize(
    ("code", "sr", "en"),
    [
        (1, "одлична", "excellent"),
        (2, "одлична", "excellent"),
        (3, "добра", "good"),
        (4, "добра", "good"),
        (5, "просечна", "average"),
        (6, "лоша", "poor"),
        (7, "лоша", "poor"),
        (8, "лоша", "poor"),
    ],
    ids=lambda v: str(v),
)
def test_transparency_label_code_returns_feminine_label(code, sr, en):
    with translation.override("sr"):
        assert str(transparency_label(code)) == sr
    with translation.override("en"):
        assert str(transparency_label(code)) == en


@pytest.mark.parametrize(
    ("kind", "sr", "en"),
    [
        ("none", "нема", "none"),
        ("rain", "киша", "rain"),
        ("snow", "снег", "snow"),
        ("frzr", "ледена киша", "freezing rain"),
        ("icep", "ледена зрна", "ice pellets"),
    ],
    ids=lambda v: str(v),
)
def test_precipitation_label_type_returns_translated_label(kind, sr, en):
    with translation.override("sr"):
        assert str(precipitation_label(kind)) == sr
    with translation.override("en"):
        assert str(precipitation_label(kind)) == en


@pytest.mark.parametrize("label", [seeing_label, transparency_label, precipitation_label])
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_scale_label_without_value_returns_dash(label, lang):
    with translation.override(lang):
        assert str(label(None)) == "—"


@pytest.mark.parametrize(
    ("percent", "level"),
    [(0, 0), (9, 0), (10, 1), (15, 1), (69, 6), (70, 7), (99, 9), (100, 10)],
)
def test_cloud_level_percent_returns_tens(percent, level):
    assert cloud_level(percent) == level


def test_cloud_level_without_value_returns_none():
    assert cloud_level(None) is None
