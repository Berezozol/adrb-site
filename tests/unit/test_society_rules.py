"""Domain rules of the society app (spec stage-2, section 6.3). No database, no network."""

from datetime import date, time
from decimal import Decimal

import pytest
from django.utils import translation

from apps.society.models import Person, PriceItem, Telescope, society_photo_path
from apps.society.services import (
    format_rsd,
    format_time_range,
    format_weekdays,
    season_for,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        (date(2026, 1, 15), "winter"),
        (date(2026, 3, 28), "winter"),
        (date(2026, 3, 29), "summer"),
        (date(2026, 7, 15), "summer"),
        (date(2026, 10, 24), "summer"),
        (date(2026, 10, 25), "winter"),
    ],
    ids=["january", "day-before-dst", "dst-start", "july", "day-before-dst-end", "dst-end"],
)
def test_season_for_belgrade_dst_boundaries_returns_season(day, expected):
    assert season_for(day) == expected


@pytest.mark.parametrize(
    ("valid_from", "valid_until", "day", "expected"),
    [
        (None, None, date(2026, 7, 15), True),
        (date(2026, 1, 1), None, date(2025, 12, 31), False),
        (date(2026, 1, 1), None, date(2026, 1, 1), True),
        (None, date(2026, 12, 31), date(2026, 12, 31), True),
        (None, date(2026, 12, 31), date(2027, 1, 1), False),
        (date(2026, 6, 1), date(2026, 6, 1), date(2026, 6, 1), True),
    ],
    ids=[
        "unbounded",
        "day-before-start",
        "first-day",
        "last-day",
        "day-after-end",
        "single-day-range",
    ],
)
def test_price_is_active_on_validity_range_inclusive_bounds(valid_from, valid_until, day, expected):
    item = PriceItem(price_rsd=100, valid_from=valid_from, valid_until=valid_until)
    assert item.is_active_on(day) is expected


WEEKDAY_CASES = [
    ([6], "Субота", "Saturday"),
    ([5, 6], "Петак и субота", "Friday and Saturday"),
    ([6, 5], "Петак и субота", "Friday and Saturday"),
    ([1, 2, 3, 4, 5], "Понедељак–петак", "Monday–Friday"),
    ([5, 6, 7], "Петак–недеља", "Friday–Sunday"),
    ([1, 3, 5], "Понедељак, среда и петак", "Monday, Wednesday and Friday"),
    ([7, 1], "Понедељак и недеља", "Monday and Sunday"),
]
WEEKDAY_IDS = ["one", "two", "two-unsorted", "workweek", "weekend-run", "gaps", "no-wraparound"]


@pytest.mark.parametrize(("days", "sr", "en"), WEEKDAY_CASES, ids=WEEKDAY_IDS)
def test_format_weekdays_sr_returns_capitalised_cyrillic(days, sr, en):
    with translation.override("sr"):
        assert format_weekdays(days) == sr


@pytest.mark.parametrize(("days", "sr", "en"), WEEKDAY_CASES, ids=WEEKDAY_IDS)
def test_format_weekdays_en_returns_english(days, sr, en):
    with translation.override("en"):
        assert format_weekdays(days) == en


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_format_weekdays_does_not_mutate_input(lang):
    days = [6, 5]
    with translation.override(lang):
        format_weekdays(days)
    assert days == [6, 5]


@pytest.mark.parametrize(
    ("opens", "closes", "sr", "en"),
    [
        (time(20, 0), time(22, 0), "20:00–22:00", "20:00–22:00"),
        (time(19, 0), None, "од 19:00", "from 19:00"),
        (time(9, 5), time(10, 0), "09:05–10:00", "09:05–10:00"),
    ],
    ids=["range", "open-ended", "zero-padded"],
)
def test_format_time_range_returns_24h_label(opens, closes, sr, en):
    with translation.override("sr"):
        assert format_time_range(opens, closes) == sr
    with translation.override("en"):
        assert format_time_range(opens, closes) == en


@pytest.mark.parametrize(
    ("amount", "sr", "en"),
    [
        (100, "100 дин.", "100 RSD"),
        (1400, "1400 дин.", "1400 RSD"),
        (0, "бесплатно", "free"),
    ],
    ids=["hundred", "no-thousands-separator", "free"],
)
def test_format_rsd_returns_amount_with_currency(amount, sr, en):
    with translation.override("sr"):
        assert format_rsd(amount) == sr
    with translation.override("en"):
        assert format_rsd(amount) == en


@pytest.mark.parametrize(
    ("year_from", "year_to", "sr", "en"),
    [
        (1934, 1946, "1934–1946", "1934–1946"),
        (2020, None, "од 2020.", "since 2020"),
        (None, 1946, "до 1946.", "until 1946"),
        (None, None, "", ""),
    ],
    ids=["range", "since", "until", "empty"],
)
def test_person_years_label_returns_label_per_language(year_from, year_to, sr, en):
    person = Person(year_from=year_from, year_to=year_to)
    with translation.override("sr"):
        assert person.years_label == sr
    with translation.override("en"):
        assert person.years_label == en


@pytest.mark.parametrize(
    ("aperture", "focal", "expected"),
    [
        (100, 1000, "10.0"),
        (114, 900, "7.9"),
        (150, 1200, "8.0"),
        (None, 1000, None),
        (100, None, None),
    ],
    ids=["round", "rounds-down", "exact-eight", "no-aperture", "no-focal-length"],
)
def test_telescope_focal_ratio_rounds_to_one_decimal(aperture, focal, expected):
    ratio = Telescope(aperture_mm=aperture, focal_length_mm=focal).focal_ratio
    assert ratio == (None if expected is None else Decimal(expected))
    if expected is not None:
        assert str(ratio) == expected


def test_telescope_focal_ratio_half_rounds_up():
    # 1010 / 200 = 5.05 -> 5.1 and 1030 / 200 = 5.15 -> 5.2: ROUND_HALF_UP on exact decimals,
    # not banker's rounding and not binary-float rounding.
    assert Telescope(aperture_mm=200, focal_length_mm=1010).focal_ratio == Decimal("5.1")
    assert Telescope(aperture_mm=200, focal_length_mm=1030).focal_ratio == Decimal("5.2")


@pytest.mark.parametrize(
    ("model", "folder"),
    [(Person, "people"), (Telescope, "telescopes")],
    ids=["person", "telescope"],
)
def test_society_photo_path_uses_uuid_name_and_lowercase_extension(model, folder):
    import re

    path = society_photo_path(model(), "Moja Fotografija.PNG")
    assert re.fullmatch(rf"society/{folder}/[0-9a-f]{{32}}\.png", path)


def test_society_photo_path_two_calls_return_different_names():
    first = society_photo_path(Person(), "a.jpg")
    second = society_photo_path(Person(), "a.jpg")
    assert first != second
