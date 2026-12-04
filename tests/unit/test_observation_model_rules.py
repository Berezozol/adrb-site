"""Validation rules of observation posts without a database (stage R4: AC-2, AC-3, AC-6, AC-12,
AC-17). `full_clean(validate_unique=False)` with the foreign keys excluded never queries the DB.
"""

from datetime import UTC, date, datetime

import pytest
import time_machine
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from apps.blog.models import ObservationPhoto, Post

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)  # 22:00 in Belgrade, Saturday


def errors_of(obj, exclude=("author", "post", "image")) -> dict[str, list[str]]:
    """Error codes by field of `full_clean` (the key `__all__` holds model-level errors)."""
    try:
        obj.full_clean(exclude=list(exclude), validate_unique=False)
    except ValidationError as exc:
        return {f: [e.code for e in errs] for f, errs in exc.error_dict.items()}
    return {}


def post(**kwargs) -> Post:
    return Post(title_sr="Посматрање", body_sr="<p>Текст</p>", **kwargs)


# --- AC-2: the observing night is a date between 1900-01-01 and today ----------------------------


@pytest.mark.parametrize(
    ("night", "codes"),
    [
        (date(2026, 12, 5), []),  # today in Belgrade
        (date(2026, 11, 28), []),
        (date(1900, 1, 1), []),
        (date(2026, 12, 6), ["observed_night_future"]),  # tomorrow
        (date(2030, 1, 1), ["observed_night_future"]),
        (date(1899, 12, 31), ["observed_night_too_early"]),
        (None, []),  # an ordinary post
    ],
    ids=["today", "past", "lower-bound", "tomorrow", "far-future", "before-1900", "none"],
)
def test_post_observed_night_is_validated_against_today_and_the_lower_bound(night, codes):
    with time_machine.travel(NOW, tick=False):
        assert errors_of(post(observed_night=night)).get("observed_night", []) == codes


# --- AC-3: "today" is the Belgrade day ----------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "night", "codes"),
    [
        (datetime(2026, 12, 5, 22, 59, 59, tzinfo=UTC), date(2026, 12, 5), []),
        (
            datetime(2026, 12, 5, 22, 59, 59, tzinfo=UTC),
            date(2026, 12, 6),
            ["observed_night_future"],
        ),
        (datetime(2026, 12, 5, 23, 0, 0, tzinfo=UTC), date(2026, 12, 6), []),
        (datetime(2026, 12, 5, 23, 0, 0, tzinfo=UTC), date(2026, 12, 7), ["observed_night_future"]),
        # Summer time (UTC+2): 21:59:59Z is still 23:59:59 in Belgrade, 22:00Z is already tomorrow.
        (
            datetime(2026, 7, 15, 21, 59, 59, tzinfo=UTC),
            date(2026, 7, 16),
            ["observed_night_future"],
        ),
        (datetime(2026, 7, 15, 22, 0, 0, tzinfo=UTC), date(2026, 7, 16), []),
    ],
    ids=[
        "23:59:59-today-ok",
        "23:59:59-tomorrow-error",
        "00:00:00-new-day-ok",
        "00:00:00-day-after-error",
        "summer-23:59:59-tomorrow-error",
        "summer-00:00:00-new-day-ok",
    ],
)
def test_post_observed_night_uses_the_belgrade_day_at_the_midnight_boundary(now, night, codes):
    with time_machine.travel(now, tick=False):
        assert errors_of(post(observed_night=night)).get("observed_night", []) == codes


# --- AC-6: photo texts --------------------------------------------------------------------------


def photo(**kwargs) -> ObservationPhoto:
    fields = {"alt_sr": "Месец", "credit_sr": "Марко Марковић", "caption_sr": "Подпис"}
    fields.update(kwargs)
    return ObservationPhoto(**fields)


def test_photo_with_alt_and_credit_is_valid():
    assert errors_of(photo()) == {}


@pytest.mark.parametrize("field", ["alt_sr", "credit_sr"])
def test_photo_without_alt_or_credit_in_serbian_is_an_error_on_that_field(field):
    errors = errors_of(photo(**{field: ""}))
    base = field.removesuffix("_sr")  # modeltranslation reports the error on either name
    assert "blank" in errors.get(field, []) + errors.get(base, [])


def test_photo_without_caption_is_valid():
    assert errors_of(photo(caption_sr="")) == {}


@pytest.mark.parametrize("field", ["alt_en", "credit_en"])
def test_photo_english_texts_are_optional(field):
    assert errors_of(photo(**{field: ""})) == {}


# --- AC-12: reserved slug -------------------------------------------------------------------------


def test_post_manual_reserved_slug_is_an_error_with_code_slug_reserved():
    assert errors_of(post(slug="posmatranja")).get("slug") == ["slug_reserved"]


def test_post_reserved_slugs_constant_holds_posmatranja():
    from apps.blog.models import RESERVED_POST_SLUGS

    assert "posmatranja" in RESERVED_POST_SLUGS


@pytest.mark.parametrize("slug", ["posmatranja-2", "posmatranja-meseca", "moje-posmatranja"])
def test_post_slug_that_only_contains_the_reserved_word_is_allowed(slug):
    assert "slug" not in errors_of(post(slug=slug))


# --- AC-17: a registered author and a guest author exclude each other ----------------------------


def with_author(**kwargs) -> Post:
    return post(author=get_user_model()(pk=1, username="petar"), **kwargs)


@pytest.mark.parametrize(
    "guest", [{"author_name_sr": "Бранко Миловановић"}, {"author_name_en": "Branko Milovanovic"}]
)
def test_post_with_author_and_guest_author_name_is_an_error_with_code_author_conflict(guest):
    codes = [code for found in errors_of(with_author(**guest)).values() for code in found]
    assert "author_conflict" in codes


@pytest.mark.parametrize(
    "kwargs",
    [{"author_name_sr": "Бранко Миловановић"}, {}],
    ids=["guest-only", "no-author-at-all"],
)
def test_post_without_registered_author_may_have_a_guest_name_or_none(kwargs):
    assert errors_of(post(**kwargs)) == {}


def test_post_with_author_and_no_guest_name_is_valid():
    assert errors_of(with_author()) == {}
