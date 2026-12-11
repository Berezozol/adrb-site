"""Texts and labels of the forecast (spec stage-4, 6.3.5, AC-14, AC-15).

Texts are checked under `translation.override("sr")` and `("en")`: the Serbian strings come from
the table of the specification, the English ones are the msgids. Names of sources are not
translated.
"""

from datetime import date

import pytest
from django.utils import translation

from apps.sky.formatting import (
    cloud_level,
    pending_for_text,
    pending_night_text,
    pending_tonight_text,
    precipitation_label,
    reason_text,
    seeing_label,
    transparency_label,
)
from apps.sky.verdict import Reason

pytestmark = pytest.mark.unit


def _reason(
    code, cloud=None, wind=None, source=None, other_cloud=None, other_source=None
) -> Reason:
    return Reason(
        code=code,
        cloud=cloud,
        wind=wind,
        source=source,
        other_cloud=other_cloud,
        other_source=other_source,
    )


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
        "За ово вече још нема прогнозе.",
        "There is no forecast for this evening yet.",
    ),
    (
        _reason("no_session"),
        "Опсерваторија тог дана нема јавно посматрање.",
        "The observatory has no public observing on this day.",
    ),
]
# Critique fix F3 (AC-12): the sources disagree, the other one is named.
DISAGREE = [
    (
        _reason("partly_cloudy", 51, source="7Timer", other_cloud=5, other_source="Open-Meteo"),
        "Делимично облачно: 51% неба (7Timer), 5% (Open-Meteo). "
        "Извори се не слажу; рачуна се већа вредност.",
        "Partly cloudy: 51% cloud cover (7Timer), 5% (Open-Meteo). "
        "The sources disagree; the higher value counts.",
    ),
    (
        _reason("cloudy", 88, source="Open-Meteo", other_cloud=0, other_source="7Timer"),
        "Облачно: 88% неба (Open-Meteo), 0% (7Timer). Извори се не слажу; рачуна се већа вредност.",
        "Overcast: 88% cloud cover (Open-Meteo), 0% (7Timer). "
        "The sources disagree; the higher value counts.",
    ),
]
DISAGREE_IDS = ["partly-cloudy", "overcast"]
REASON_IDS = [r[0].code for r in REASONS]


@pytest.mark.parametrize(("reason", "sr", "en"), REASONS, ids=REASON_IDS)
def test_reason_text_serbian_returns_table_string(reason, sr, en):
    with translation.override("sr"):
        assert str(reason_text(reason)) == sr


@pytest.mark.parametrize(("reason", "sr", "en"), REASONS, ids=REASON_IDS)
def test_reason_text_english_returns_msgid_string(reason, sr, en):
    with translation.override("en"):
        assert str(reason_text(reason)) == en


@pytest.mark.parametrize(("reason", "sr", "en"), DISAGREE, ids=DISAGREE_IDS)
def test_reason_text_with_another_source_names_both_values_in_serbian(reason, sr, en):
    with translation.override("sr"):
        assert str(reason_text(reason)) == sr


@pytest.mark.parametrize(("reason", "sr", "en"), DISAGREE, ids=DISAGREE_IDS)
def test_reason_text_with_another_source_names_both_values_in_english(reason, sr, en):
    with translation.override("en"):
        assert str(reason_text(reason)) == en


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_reason_text_with_another_source_has_single_percent_signs(lang):
    with translation.override(lang):
        text = str(reason_text(DISAGREE[0][0]))
    assert "%%" not in text
    assert text.count("%") == 2


def test_reason_text_without_another_source_keeps_the_previous_text():
    reason = _reason("partly_cloudy", 40, source="7Timer")
    with translation.override("en"):
        assert str(reason_text(reason)) == "Partly cloudy: 40% cloud cover (7Timer)."
        assert "disagree" not in str(reason_text(reason))


def test_reason_text_percent_sign_is_single_not_doubled():
    with translation.override("en"):
        assert "%%" not in str(reason_text(_reason("clear", cloud=15)))


# --- scale labels ------------------------------------------------------------------------------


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
def test_seeing_label_code_returns_feminine_label_to_agree_with_air_calmness(code, sr, en):
    """Critique fix F17: "Мирноћа ваздуха (seeing)" is feminine, so its labels are too."""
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


# --- critique fix F2 (AC-4, 6.2.1): lines about a night without a forecast ---------------------

SUNDAY = date(2026, 12, 13)


def _plain(text: str) -> str:
    """Dates carry no-break spaces (site convention); the specification shows plain ones."""
    return text.replace("\xa0", " ")


@pytest.mark.parametrize(
    ("pending", "sr", "en"),
    [
        (
            "not_yet",
            "Недеља, 13. децембар 2026: прогноза стиже два дана раније (петак, 11. децембар).",
            "Sunday, 13 December 2026: the forecast arrives two days earlier "
            "(Friday, 11 December).",
        ),
        (
            "unavailable",
            "Недеља, 13. децембар 2026: прогноза тренутно није доступна.",
            "Sunday, 13 December 2026: the forecast is not available right now.",
        ),
    ],
)
def test_pending_night_text_names_the_night_and_the_first_day_of_the_forecast(pending, sr, en):
    with translation.override("sr"):
        assert _plain(pending_night_text(SUNDAY, pending)) == sr
    with translation.override("en"):
        assert _plain(pending_night_text(SUNDAY, pending)) == en


@pytest.mark.parametrize(
    ("pending", "sr", "en"),
    [
        (
            "not_yet",
            "Прогноза за петак стиже два дана раније (среда, 9. децембар).",
            "The forecast for Friday arrives two days earlier (Wednesday, 9 December).",
        ),
        (
            "unavailable",
            "Прогноза за петак тренутно није доступна.",
            "The forecast for Friday is not available right now.",
        ),
    ],
)
def test_pending_for_text_puts_the_day_in_the_sentence_and_the_first_day_in_brackets(
    pending, sr, en
):
    with translation.override("sr"):
        assert _plain(pending_for_text("петак", pending, date(2026, 12, 9))) == sr
    with translation.override("en"):
        assert _plain(pending_for_text("Friday", pending, date(2026, 12, 9))) == en


def test_pending_tonight_text_is_translated():
    with translation.override("sr"):
        assert pending_tonight_text() == "Прогноза за вечерас тренутно није доступна."
    with translation.override("en"):
        assert pending_tonight_text() == "The forecast for tonight is not available right now."


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_pending_texts_have_no_em_dash_inside_the_phrase(lang):
    with translation.override(lang):
        texts = [
            pending_night_text(SUNDAY, "not_yet"),
            pending_night_text(SUNDAY, "unavailable"),
            pending_for_text("x", "not_yet", date(2026, 12, 9)),
            pending_for_text("x", "unavailable", date(2026, 12, 9)),
            pending_tonight_text(),
        ]
    assert [t for t in texts if " — " in t] == []
