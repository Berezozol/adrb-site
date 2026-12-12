"""Short labels of the state card (N10, R-3): `day_label_short` and `pending_short_text`.

The card already names the date, so its line has no date in front; the short day label has no year.
"""

from datetime import date

import pytest
from django.utils import translation

from apps.sky.formatting import day_label_short, pending_short_text

pytestmark = pytest.mark.unit


def under(lang, func, *args):
    with translation.override(lang):
        return func(*args).replace("\xa0", " ")


@pytest.mark.parametrize(
    ("day", "lang", "expected"),
    [
        (date(2026, 12, 12), "en", "Saturday, 12 December"),
        (date(2026, 12, 12), "sr", "Субота, 12. децембар"),
        (date(2026, 12, 11), "en", "Friday, 11 December"),
        (date(2027, 1, 1), "en", "Friday, 1 January"),
        (date(2027, 1, 1), "sr", "Петак, 1. јануар"),
    ],
    ids=["sat-en", "sat-sr", "fri-en", "new-year-en", "new-year-sr"],
)
def test_day_label_short_has_the_weekday_and_the_date_without_a_year(day, lang, expected):
    assert under(lang, day_label_short, day) == expected


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("en", "The forecast arrives two days earlier (Friday, 11 December)."),
        ("sr", "Прогноза стиже два дана раније (петак, 11. децембар)."),
    ],
)
def test_pending_short_text_not_yet_names_when_the_forecast_arrives(lang, expected):
    assert under(lang, pending_short_text, date(2026, 12, 13), "not_yet") == expected


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("en", "The forecast is not available right now."),
        ("sr", "Прогноза тренутно није доступна."),
    ],
)
def test_pending_short_text_unavailable_is_the_bare_sentence(lang, expected):
    assert under(lang, pending_short_text, date(2026, 12, 12), "unavailable") == expected
