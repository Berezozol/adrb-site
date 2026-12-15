"""Society models, constraints, migrations and service queries (AC-1, AC-2, AC-3, AC-7, AC-8)."""

from datetime import date, time

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.utils import translation

from apps.society.models import OpeningHours, Person, PriceItem, Telescope, Weekday
from apps.society.services import hours_by_venue, hours_for_day, price_groups
from tests.society_factories import (
    make_hours,
    make_meeting,
    make_person,
    make_price,
    make_section,
    make_telescope,
)

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

SOCIETY_TABLES = {
    "society_historysection",
    "society_person",
    "society_telescope",
    "society_priceitem",
    "society_openinghours",
    "society_meeting",
}


def _society_tables() -> set[str]:
    return {t for t in connection.introspection.table_names() if t.startswith("society_")}


# --- AC-1: migrations -------------------------------------------------------------------------


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_society_migrations_reversible_and_forward_recreates_tables():
    # Same pattern as the core migration test (F16): transactional, so it must not run
    # in parallel with other tests on one test database.
    assert _society_tables() >= SOCIETY_TABLES
    try:
        call_command("migrate", "society", "zero", verbosity=0)
        assert _society_tables() == set()
    finally:
        call_command("migrate", verbosity=0)
    assert _society_tables() >= SOCIETY_TABLES


def test_society_models_have_no_pending_migrations():
    # --check exits with status 1 (SystemExit) when a model change lacks a migration.
    call_command("makemigrations", "--check", "--dry-run", verbosity=0)


# --- AC-2: database constraints ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("build", "constraint"),
    [
        (
            lambda: PriceItem(
                category="observatory",
                name_sr="Цена",
                price_rsd=100,
                valid_from=date(2026, 6, 2),
                valid_until=date(2026, 6, 1),
            ),
            "society_priceitem_valid_range",
        ),
        (
            lambda: OpeningHours(
                venue="observatory", weekdays=[5], opens_at=time(22, 0), closes_at=time(22, 0)
            ),
            "society_openinghours_closes_after_opens",
        ),
        (
            lambda: Person(name_sr="Особа", role="founder", year_from=1946, year_to=1934),
            "society_person_years_order",
        ),
    ],
    ids=["price-range", "closing-time", "person-years"],
)
def test_constraint_violation_raises_integrity_error_naming_constraint(build, constraint):
    with pytest.raises(IntegrityError, match=constraint), transaction.atomic():
        build().save()


def test_equal_boundaries_are_allowed():
    PriceItem.objects.create(
        category="observatory",
        name_sr="Цена",
        price_rsd=100,
        valid_from=date(2026, 6, 1),
        valid_until=date(2026, 6, 1),
    )
    Person.objects.create(name_sr="Особа", role="founder", year_from=1934, year_to=1934)
    assert PriceItem.objects.count() == 1
    assert Person.objects.count() == 1


def test_open_ended_hours_and_partial_ranges_are_allowed():
    make_hours(closes_at=None)
    make_person(year_from=2020, year_to=None)
    make_person(year_from=None, year_to=1946)
    make_price(valid_from=None, valid_until=date(2026, 1, 1))
    assert OpeningHours.objects.get().closes_at is None


# --- AC-3: weekdays validation ----------------------------------------------------------------


@pytest.mark.parametrize(
    "weekdays", [[], [0], [8], [5, 5]], ids=["empty", "below-range", "above-range", "duplicate"]
)
def test_opening_hours_full_clean_invalid_weekdays_raises_on_weekdays_field(weekdays):
    hours = OpeningHours(
        venue="observatory", weekdays=weekdays, opens_at=time(20, 0), closes_at=time(22, 0)
    )
    with pytest.raises(ValidationError) as exc_info:
        hours.full_clean()
    assert "weekdays" in exc_info.value.error_dict


def test_opening_hours_unsorted_weekdays_are_saved_sorted():
    hours = make_hours(weekdays=[6, 5])
    hours.refresh_from_db()
    assert hours.weekdays == [5, 6]


def test_opening_hours_full_clean_valid_unsorted_weekdays_passes():
    OpeningHours(
        venue="observatory", weekdays=[6, 5], opens_at=time(20, 0), closes_at=time(22, 0)
    ).full_clean()


def test_opening_hours_defaults_season_to_all_year():
    assert make_hours().season == "all"


# --- Field validators and defaults ------------------------------------------------------------


@pytest.mark.parametrize(
    ("model_kwargs", "field"),
    [
        ({"year_from": 999}, "year_from"),
        ({"year_to": 2101}, "year_to"),
    ],
    ids=["year-from-too-small", "year-to-too-large"],
)
def test_person_year_validators_reject_out_of_range(model_kwargs, field):
    person = Person(name_sr="Особа", role="founder", **model_kwargs)
    with pytest.raises(ValidationError) as exc_info:
        person.full_clean()
    assert field in exc_info.value.error_dict


@pytest.mark.parametrize(
    ("model_kwargs", "field"),
    [
        ({"aperture_mm": 0}, "aperture_mm"),
        ({"focal_length_mm": 0}, "focal_length_mm"),
        ({"year": 1599}, "year"),
        ({"year": 2101}, "year"),
    ],
    ids=["aperture-zero", "focal-zero", "year-too-early", "year-too-late"],
)
def test_telescope_validators_reject_out_of_range(model_kwargs, field):
    telescope = Telescope(name_sr="Телескоп", **model_kwargs)
    with pytest.raises(ValidationError) as exc_info:
        telescope.full_clean()
    assert field in exc_info.value.error_dict


def test_telescope_defaults_kind_other_observatory_public():
    telescope = make_telescope()
    assert (telescope.kind, telescope.location, telescope.is_public) == (
        "other",
        "observatory",
        True,
    )


def test_weekday_choices_are_iso_numbers():
    assert Weekday.MONDAY == 1
    assert Weekday.SUNDAY == 7
    assert [value for value, _label in Weekday.choices] == [1, 2, 3, 4, 5, 6, 7]


def test_str_of_models_returns_translated_name():
    assert str(make_person(name_sr="Руђер")) == "Руђер"
    assert str(make_telescope(name_sr="Рефрактор")) == "Рефрактор"
    assert str(make_section(title_sr="Почеци")) == "Почеци"
    assert str(make_meeting(name_sr="Састанак")) == "Састанак"


def test_en_value_falls_back_to_sr_when_en_empty():
    telescope = make_telescope(name_sr="Рефрактор", name_en="")
    with translation.override("en"):
        assert telescope.name == "Рефрактор"


def test_en_value_used_when_filled():
    telescope = make_telescope(name_sr="Рефрактор", name_en="Refractor")
    with translation.override("en"):
        assert telescope.name == "Refractor"
    with translation.override("sr"):
        assert telescope.name == "Рефрактор"


# --- Ordering ---------------------------------------------------------------------------------


def test_person_default_ordering_is_order_then_year_from_then_pk():
    late = make_person(name_sr="Касни", order=1, year_from=1950)
    early = make_person(name_sr="Рани", order=1, year_from=1934)
    first = make_person(name_sr="Први", order=0, year_from=2000)
    assert list(Person.objects.all()) == [first, early, late]


def test_default_ordering_order_then_pk_for_simple_models():
    b = make_telescope(name_sr="Б", order=2)
    a = make_telescope(name_sr="А", order=1)
    c = make_telescope(name_sr="Ц", order=1)
    assert list(Telescope.objects.all()) == [a, c, b]


# --- AC-7: opening hours queries --------------------------------------------------------------


def _seed_seasonal_hours():
    obs_all = make_hours(season="all", weekdays=[5, 6], opens_at=time(20, 0))
    obs_winter = make_hours(season="winter", weekdays=[2], opens_at=time(18, 0))
    obs_summer = make_hours(season="summer", weekdays=[3], opens_at=time(21, 0))
    planetarium = make_hours(
        venue="planetarium", season="all", weekdays=[6], opens_at=time(19, 0), closes_at=None
    )
    return obs_all, obs_winter, obs_summer, planetarium


def test_hours_for_day_summer_returns_all_and_summer_then_planetarium(summer_day):
    obs_all, _winter, obs_summer, planetarium = _seed_seasonal_hours()
    rows = hours_for_day(summer_day)
    assert [(r.venue, r.season) for r in rows] == [
        ("observatory", "all"),
        ("observatory", "summer"),
        ("planetarium", "all"),
    ]
    assert obs_all and obs_summer and planetarium
    assert all(r.is_current for r in rows)


def test_hours_for_day_winter_returns_all_and_winter(winter_day):
    _seed_seasonal_hours()
    rows = hours_for_day(winter_day)
    assert [(r.venue, r.season) for r in rows] == [
        ("observatory", "all"),
        ("observatory", "winter"),
        ("planetarium", "all"),
    ]


def test_hours_for_day_orders_by_venue_then_order_ignoring_season(summer_day):
    make_hours(venue="planetarium", season="all", order=0)
    make_hours(season="all", order=5)
    make_hours(season="summer", order=0)
    rows = hours_for_day(summer_day)
    assert [(r.venue, r.season) for r in rows] == [
        ("observatory", "summer"),
        ("observatory", "all"),
        ("planetarium", "all"),
    ]


def test_hours_for_day_row_carries_translated_labels_and_note(summer_day):
    make_hours(
        weekdays=[6, 5],
        opens_at=time(20, 0),
        closes_at=time(22, 0),
        note_sr="Проверите телефоном",
        note_en="Check by phone",
    )
    with translation.override("en"):
        (row,) = hours_for_day(summer_day)
    assert row.days_label == "Friday and Saturday"
    assert row.time_label == "20:00–22:00"
    assert row.note == "Check by phone"
    with translation.override("sr"):
        (row,) = hours_for_day(summer_day)
    assert row.days_label == "Петак и субота"
    assert row.note == "Проверите телефоном"


def test_hours_for_day_without_records_returns_empty_list(summer_day):
    assert hours_for_day(summer_day) == []


def test_hours_by_venue_groups_by_venue_and_marks_current_season(summer_day):
    _seed_seasonal_hours()
    venues = hours_by_venue(summer_day)
    assert [v.venue for v in venues] == ["observatory", "planetarium"]
    observatory, planetarium = venues
    assert [(r.season, r.is_current) for r in observatory.rows] == [
        ("all", True),
        ("winter", False),
        ("summer", True),
    ]
    assert [(r.season, r.is_current) for r in planetarium.rows] == [("all", True)]


def test_hours_by_venue_winter_flips_current_flags(winter_day):
    _seed_seasonal_hours()
    observatory = hours_by_venue(winter_day)[0]
    assert [(r.season, r.is_current) for r in observatory.rows] == [
        ("all", True),
        ("winter", True),
        ("summer", False),
    ]


def test_hours_by_venue_orders_season_before_order_field(summer_day):
    make_hours(season="summer", order=0)
    make_hours(season="all", order=9)
    (observatory,) = hours_by_venue(summer_day)
    assert [r.season for r in observatory.rows] == ["all", "summer"]


def test_hours_by_venue_skips_venues_without_records(summer_day):
    make_hours(venue="planetarium")
    assert [v.venue for v in hours_by_venue(summer_day)] == ["planetarium"]
    assert hours_by_venue(summer_day)[0].rows[0].venue == "planetarium"


# --- AC-8: price groups -----------------------------------------------------------------------


def test_price_groups_follow_category_order_and_skip_empty(summer_day):
    make_price(category="membership", name_sr="Чланарина", price_rsd=1400)
    make_price(category="observatory", name_sr="Одрасли")
    make_price(category="groups", name_sr="Група", price_rsd=200)
    groups = price_groups(summer_day)
    assert [g.category for g in groups] == ["observatory", "groups", "membership"]
    assert [[r.name for r in g.rows] for g in groups] == [["Одрасли"], ["Група"], ["Чланарина"]]


def test_price_groups_excludes_items_not_active_on_day(summer_day):
    make_price(name_sr="Текућа", valid_from=date(2026, 7, 1), valid_until=date(2026, 7, 31))
    make_price(name_sr="Истекла", valid_until=date(2026, 7, 14))
    make_price(name_sr="Будућа", valid_from=date(2026, 7, 16))
    (group,) = price_groups(summer_day)
    assert [r.name for r in group.rows] == ["Текућа"]


def test_price_groups_orders_rows_by_order_then_pk(summer_day):
    make_price(name_sr="Б", order=2)
    make_price(name_sr="А", order=1)
    make_price(name_sr="В", order=1)
    (group,) = price_groups(summer_day)
    assert [r.name for r in group.rows] == ["А", "В", "Б"]


def test_price_groups_with_categories_returns_only_requested_group(summer_day):
    make_price(category="observatory")
    make_price(category="planetarium", name_sr="Планетаријум")
    make_price(category="membership", name_sr="Чланарина")
    groups = price_groups(summer_day, ["observatory"])
    assert [g.category for g in groups] == ["observatory"]


def test_price_groups_row_has_translated_amount_unit_and_note(summer_day):
    make_price(
        price_rsd=100,
        unit_sr="по особи",
        unit_en="per person",
        note_sr="до 7 година 50 дин.",
        note_en="under 7: 50 RSD",
    )
    make_price(name_sr="Деца", name_en="Children", price_rsd=0, order=1)
    with translation.override("en"):
        (group,) = price_groups(summer_day)
    adults, children = group.rows
    assert (adults.name, adults.unit, adults.amount_label) == ("Adults", "per person", "100 RSD")
    assert adults.note == "under 7: 50 RSD"
    assert (children.name, children.amount_label) == ("Children", "free")
    with translation.override("sr"):
        (group,) = price_groups(summer_day)
    assert group.rows[0].amount_label == "100 дин."


def test_price_groups_without_records_returns_empty_list(summer_day):
    assert price_groups(summer_day) == []
