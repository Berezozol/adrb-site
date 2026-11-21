"""Domain rules of events and blog: plain text, anonce text, date formatting (spec stage-3,
6.3.2 and 6.3.7; AC-5, AC-6). No database, no network."""

from datetime import UTC, date, datetime

import pytest
from django.utils import translation

from apps.blog.models import Post
from apps.core.dates import format_long_date
from apps.core.html import plain_text
from apps.events.formatting import format_event_when
from apps.events.models import Event
from tests.events_factories import bg

pytestmark = pytest.mark.unit


# --- AC-5: text without markup ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("<p>Први</p><p>Други &amp; трећи</p>", "Први Други & трећи"),
        ("a\x0bb\x00c", "abc"),
        ("  a   b  ", "a b"),
        ("", ""),
        ("<p></p>", ""),
        ("<strong>јак</strong> <em>текст</em>", "јак текст"),
    ],
    ids=[
        "paragraphs-and-entity",
        "control-characters",
        "whitespace",
        "empty",
        "empty-tag",
        "inline",
    ],
)
def test_plain_text_table_input_returns_text_without_markup(raw, expected):
    assert plain_text(raw) == expected


def test_post_excerpt_text_filled_excerpt_is_returned():
    with translation.override("sr"):
        assert Post(excerpt_sr="Кратко", body_sr="<p>Тело</p>").excerpt_text == "Кратко"


def test_post_excerpt_text_empty_excerpt_truncates_body_to_200_chars_with_ellipsis():
    post = Post(excerpt_sr="", body_sr=f"<p>{'а' * 250}</p>")
    with translation.override("sr"):
        assert post.excerpt_text == "а" * 199 + "…"


def test_post_excerpt_text_short_body_is_not_truncated_and_has_no_markup():
    post = Post(excerpt_sr="", body_sr="<p>Први</p><p>Други</p>")
    with translation.override("sr"):
        assert post.excerpt_text == "Први Други"


def test_post_excerpt_text_body_of_exactly_200_chars_is_kept_whole():
    post = Post(excerpt_sr="", body_sr=f"<p>{'б' * 200}</p>")
    with translation.override("sr"):
        assert post.excerpt_text == "б" * 200


def test_event_summary_text_empty_summary_uses_description_text():
    event = Event(summary_sr="", description_sr="<p>Опис</p>")
    with translation.override("sr"):
        assert event.summary_text == "Опис"


def test_event_summary_text_empty_summary_truncates_description_to_200_chars():
    event = Event(summary_sr="", description_sr=f"<p>{'а' * 250}</p>")
    with translation.override("sr"):
        assert event.summary_text == "а" * 199 + "…"


def test_event_summary_text_filled_summary_wins_over_description():
    event = Event(summary_sr="Анонс", description_sr="<p>Опис</p>")
    with translation.override("sr"):
        assert event.summary_text == "Анонс"


def test_event_summary_text_english_summary_empty_falls_back_to_serbian():
    event = Event(summary_sr="Анонс", summary_en="")
    with translation.override("en"):
        assert event.summary_text == "Анонс"


# --- AC-6: date formatting (table 6.3.2) ------------------------------------------------------

WHEN_CASES = [
    (
        bg(2026, 11, 28, 19),
        bg(2026, 11, 28, 21),
        "Субота, 28. новембар 2026, 19:00–21:00",
        "Saturday, 28 November 2026, 19:00–21:00",
    ),
    (
        bg(2026, 11, 27, 18),
        bg(2026, 11, 29, 14),
        "27. новембар 2026, 18:00 – 29. новембар 2026, 14:00",
        "27 November 2026, 18:00 – 29 November 2026, 14:00",
    ),
    (
        bg(2026, 10, 24, 22),
        bg(2026, 10, 25, 4),
        "24. октобар 2026, 22:00 – 25. октобар 2026, 04:00",
        "24 October 2026, 22:00 – 25 October 2026, 04:00",
    ),
    (
        bg(2027, 3, 28, 19),
        bg(2027, 3, 28, 21),
        "Недеља, 28. март 2027, 19:00–21:00",
        "Sunday, 28 March 2027, 19:00–21:00",
    ),
]
WHEN_IDS = ["one-day", "multi-day", "across-dst-end", "dst-start-day"]


@pytest.mark.parametrize(("starts", "ends", "sr", "en"), WHEN_CASES, ids=WHEN_IDS)
def test_format_event_when_table_input_in_english_returns_expected_string(starts, ends, sr, en):
    with translation.override("en"):
        assert format_event_when(starts, ends) == en


@pytest.mark.parametrize(("starts", "ends", "sr", "en"), WHEN_CASES, ids=WHEN_IDS)
def test_format_event_when_table_input_in_serbian_returns_expected_string(starts, ends, sr, en):
    with translation.override("sr"):
        assert format_event_when(starts, ends) == sr


@pytest.mark.parametrize(("starts", "ends", "sr", "en"), WHEN_CASES, ids=WHEN_IDS)
def test_format_event_when_utc_input_is_shown_in_belgrade_time(starts, ends, sr, en):
    with translation.override("en"):
        assert format_event_when(starts.astimezone(UTC), ends.astimezone(UTC)) == en


def test_format_event_when_after_local_midnight_counts_as_the_next_day():
    # 23:30 and 00:30 Belgrade fall on different local days although 1 hour apart.
    with translation.override("en"):
        text = format_event_when(bg(2026, 11, 28, 23, 30), bg(2026, 11, 29, 0, 30))
    assert text == "28 November 2026, 23:30 – 29 November 2026, 00:30"


def test_format_event_when_utc_day_differs_from_local_day_uses_local_day():
    # 2026-11-28 23:30Z is already 00:30 on the 29th in Belgrade; both ends are on the 29th.
    starts = datetime(2026, 11, 28, 23, 30, tzinfo=UTC)
    ends = datetime(2026, 11, 29, 0, 30, tzinfo=UTC)
    with translation.override("en"):
        assert format_event_when(starts, ends) == "Sunday, 29 November 2026, 00:30–01:30"


@pytest.mark.parametrize(
    ("lang", "expected"),
    [("sr", "20. новембар 2026"), ("en", "20 November 2026")],
)
def test_format_long_date_table_input_returns_expected_string(lang, expected):
    with translation.override(lang):
        assert format_long_date(date(2026, 11, 20)) == expected


@pytest.mark.parametrize(
    ("month", "sr", "en"),
    [
        (1, "јануар", "January"),
        (2, "фебруар", "February"),
        (3, "март", "March"),
        (4, "април", "April"),
        (5, "мај", "May"),
        (6, "јун", "June"),
        (7, "јул", "July"),
        (8, "август", "August"),
        (9, "септембар", "September"),
        (10, "октобар", "October"),
        (11, "новембар", "November"),
        (12, "децембар", "December"),
    ],
)
def test_format_long_date_every_month_has_nominative_lowercase_name_in_serbian(month, sr, en):
    with translation.override("sr"):
        assert format_long_date(date(2026, month, 5)) == f"5. {sr} 2026"


@pytest.mark.parametrize("month", range(1, 13))
def test_format_long_date_every_month_in_english(month):
    names = [
        "January", "February", "March", "April", "May", "June", "July", "August",
        "September", "October", "November", "December",
    ]  # fmt: skip
    with translation.override("en"):
        assert format_long_date(date(2026, month, 5)) == f"5 {names[month - 1]} 2026"


@pytest.mark.parametrize(("starts", "ends", "sr", "en"), WHEN_CASES, ids=WHEN_IDS)
def test_format_event_when_utc_input_in_serbian_is_shown_in_belgrade_time(starts, ends, sr, en):
    with translation.override("sr"):
        assert format_event_when(starts.astimezone(UTC), ends.astimezone(UTC)) == sr


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.org/p?x=1", "https://example.org/p?x=1"),
        ("http://example.org/p", "http://example.org/p"),
        ("HTTPS://example.org/p", "HTTPS://example.org/p"),
        ("javascript:alert(1)", ""),
        ("data:text/html,x", ""),
        ("ftp://example.org/f", ""),
        ("//example.org/p", ""),
        ("", ""),
    ],
    ids=["https", "http", "upper-https", "javascript", "data", "ftp", "scheme-less", "empty"],
)
def test_event_safe_registration_url_passes_only_http_and_https(url, expected):
    assert Event(registration_url=url).safe_registration_url == expected
