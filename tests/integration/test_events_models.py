"""Event model and services on the test database (spec stage-3; AC-1, AC-2, AC-3, AC-10,
AC-13, AC-14).

NOW is 2026-11-20 12:00 Europe/Belgrade (fixture freeze_events_now).
"""

import re
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from icalendar import Calendar

from apps.core.models import SiteSettings
from apps.events.calendar import ics_calendar
from apps.events.models import Event
from apps.events.services import past_events, upcoming_events
from tests.events_factories import NOW, bg, make_event, make_reference_event

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now"),
]


# --- AC-1: migrations -------------------------------------------------------------------------


def _own_tables() -> set[str]:
    names = connection.introspection.table_names()
    return {n for n in names if n.startswith(("events_", "blog_"))}


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migrate_zero_drops_events_and_blog_tables_and_migrate_restores_them():
    expected = {"events_event", "blog_post", "blog_tag", "blog_post_tags"}
    assert expected <= _own_tables()
    try:
        call_command("migrate", "events", "zero", verbosity=0)
        call_command("migrate", "blog", "zero", verbosity=0)
        assert _own_tables() == set()
    finally:
        call_command("migrate", verbosity=0)
    assert expected <= _own_tables()


def test_makemigrations_check_finds_no_pending_model_changes():
    try:
        call_command("makemigrations", check_changes=True, dry_run=True, verbosity=0)
    except SystemExit as exc:  # --check exits with 1 when a migration is missing
        pytest.fail(f"models and migrations differ (exit code {exc.code})")


def test_event_declares_documented_constraint_and_index_names():
    assert [c.name for c in Event._meta.constraints] == ["events_event_ends_after_starts"]
    assert "events_event_status_start_idx" in [i.name for i in Event._meta.indexes]


# --- AC-2: constraints ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ends_at",
    [bg(2026, 12, 1, 19), bg(2026, 12, 1, 18, 59)],
    ids=["ends-equal-to-starts", "ends-before-starts"],
)
def test_event_ends_at_not_after_starts_at_violates_check_constraint(ends_at):
    with (
        pytest.raises(IntegrityError, match="events_event_ends_after_starts"),
        transaction.atomic(),
    ):
        make_event(starts_at=bg(2026, 12, 1, 19), ends_at=ends_at)
    assert Event.objects.count() == 0


def test_event_ends_one_minute_after_starts_is_saved():
    event = make_event(starts_at=bg(2026, 12, 1, 19), ends_at=bg(2026, 12, 1, 19, 1))
    event.refresh_from_db()
    assert event.ends_at - event.starts_at == timedelta(minutes=1)


def test_event_duplicate_slug_violates_unique_constraint():
    make_event(slug="isti-slug")
    with pytest.raises(IntegrityError), transaction.atomic():
        make_event(slug="isti-slug")
    assert Event.objects.count() == 1


def test_event_uid_is_generated_unique_uuid_and_not_editable():
    first, second = make_event(), make_event()
    assert first.uid != second.uid
    assert Event._meta.get_field("uid").editable is False
    assert Event._meta.get_field("sequence").editable is False


def test_event_defaults_are_draft_with_empty_optional_fields():
    event = Event.objects.create(
        title_sr="Нацрт", kind="other", starts_at=bg(2026, 12, 1, 19), ends_at=bg(2026, 12, 1, 20)
    )
    assert event.status == "draft"
    assert event.price_rsd is None
    assert event.sequence == 0
    assert not event.cover


def test_event_times_are_stored_in_utc_and_compared_correctly():
    event = make_event(starts_at=bg(2027, 3, 28, 19), ends_at=bg(2027, 3, 28, 21))
    event.refresh_from_db()
    assert event.starts_at.utcoffset() == timedelta(0)
    assert (event.starts_at.hour, event.ends_at.hour) == (17, 19)


# --- model API --------------------------------------------------------------------------------


def test_event_str_is_title_and_absolute_url_points_to_detail():
    event = make_event(title_sr="Предавање: Марс", slug="predavanje-mars-2027-03-28")
    assert str(event) == "Предавање: Марс"
    assert event.get_absolute_url() == "/sr/dogadjaji/predavanje-mars-2027-03-28/"


@pytest.mark.parametrize(
    ("status", "ends_at", "upcoming", "calendar_links"),
    [
        ("published", bg(2026, 11, 20, 12, 1), True, True),
        ("published", bg(2026, 11, 20, 12, 0), False, False),
        ("cancelled", bg(2026, 11, 27, 21), True, False),
        ("published", bg(2026, 11, 19, 21), False, False),
    ],
    ids=["running", "ended-exactly-now", "cancelled-future", "past"],
)
def test_event_is_upcoming_and_shows_calendar_links_depend_on_end_and_status(
    status, ends_at, upcoming, calendar_links
):
    event = make_event(status=status, starts_at=ends_at - timedelta(hours=2), ends_at=ends_at)
    assert event.is_upcoming is upcoming
    assert event.shows_calendar_links is calendar_links


def test_event_description_is_sanitized_on_save():
    event = make_event(
        description_sr='<p>a</p><script>x</script><a href="javascript:alert(1)">y</a>',
        description_en='<p onclick="x()">b</p>',
    )
    event.refresh_from_db()
    assert "<script" not in event.description_sr
    assert "javascript:" not in event.description_sr
    assert event.description_sr.startswith("<p>a</p>")
    assert event.description_en == "<p>b</p>"


@pytest.mark.parametrize(
    "url",
    ["javascript:alert(1)", "ftp://example.org/x", "data:text/html,x"],
    ids=["javascript", "ftp", "data"],
)
def test_event_registration_url_with_unsafe_scheme_fails_validation(url):
    event = Event(
        title_sr="Т",
        kind="other",
        starts_at=bg(2026, 12, 1, 19),
        ends_at=bg(2026, 12, 1, 20),
        registration_url=url,
    )
    with pytest.raises(ValidationError) as exc_info:
        event.full_clean()
    assert "registration_url" in exc_info.value.error_dict


def test_event_registration_url_https_passes_validation():
    event = Event(
        title_sr="Т",
        kind="other",
        starts_at=bg(2026, 12, 1, 19),
        ends_at=bg(2026, 12, 1, 20),
        registration_url="https://example.org/prijava",
    )
    event.full_clean()


# --- AC-3: slugs (table 6.3.5) ----------------------------------------------------------------


def _unsaved(title_sr: str, starts_at, **kwargs) -> Event:
    return Event(
        title_sr=title_sr,
        kind="lecture",
        status="published",
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=2),
        **kwargs,
    )


def _clean_and_save(event: Event) -> Event:
    event.full_clean()
    event.save()
    return event


@pytest.mark.parametrize(
    ("title", "starts_at", "expected"),
    [
        ("Предавање: Марс", bg(2027, 3, 28, 19), "predavanje-mars-2027-03-28"),
        (
            "43. Београдски астрономски викенд",
            bg(2026, 10, 23, 18),
            "43-beogradski-astronomski-vikend-2026-10-23",
        ),
        ("!!!", bg(2026, 12, 1, 19), "event-2026-12-01"),
        ("Ђачка школа", bg(2026, 12, 1, 19), "djacka-skola-2026-12-01"),
    ],
    ids=["reference", "numbered-title", "empty-base", "digraph-letters"],
)
def test_event_empty_slug_is_filled_from_title_and_local_start_date(title, starts_at, expected):
    assert _clean_and_save(_unsaved(title, starts_at)).slug == expected


def test_event_slug_date_is_the_local_belgrade_date():
    # 00:30 on 29 March in Belgrade is 23:30Z on 28 March.
    event = _clean_and_save(_unsaved("Ноћно посматрање", bg(2026, 3, 29, 0, 30)))
    assert event.starts_at.astimezone(NOW.tzinfo).date().isoformat() == "2026-03-29"
    assert event.slug == "nocno-posmatranje-2026-03-29"


def test_event_taken_slug_gets_numeric_suffix():
    first = _clean_and_save(_unsaved("Предавање: Марс", bg(2027, 3, 28, 19)))
    second = _clean_and_save(_unsaved("Предавање: Марс", bg(2027, 3, 28, 19)))
    third = _clean_and_save(_unsaved("Предавање: Марс", bg(2027, 3, 28, 19)))
    assert first.slug == "predavanje-mars-2027-03-28"
    assert second.slug == "predavanje-mars-2027-03-28-2"
    assert third.slug == "predavanje-mars-2027-03-28-3"


def test_event_long_title_base_is_cut_to_100_chars_without_trailing_dash():
    # 99 letters, a space and one more letter: the 100th character of the base would be "-".
    event = _clean_and_save(_unsaved("а" * 99 + " б", bg(2026, 12, 1, 19)))
    assert event.slug == "a" * 99 + "-2026-12-01"
    assert len(event.slug) <= 120


def test_event_manual_slug_is_kept():
    event = _clean_and_save(_unsaved("Предавање", bg(2026, 12, 1, 19), slug="moj-slug"))
    assert event.slug == "moj-slug"


def test_event_slug_does_not_change_when_title_changes():
    event = _clean_and_save(_unsaved("Предавање: Марс", bg(2027, 3, 28, 19)))
    event.title_sr = "Потпуно друго име"
    event.save()
    event.refresh_from_db()
    assert event.slug == "predavanje-mars-2027-03-28"


def test_event_slug_does_not_change_when_start_date_changes():
    event = _clean_and_save(_unsaved("Предавање", bg(2026, 12, 1, 19)))
    event.starts_at, event.ends_at = bg(2026, 12, 9, 19), bg(2026, 12, 9, 21)
    event.save()
    event.refresh_from_db()
    assert event.slug == "predavanje-2026-12-01"


def test_event_reserved_slug_arhiva_fails_validation():
    event = _unsaved("Архива", bg(2026, 12, 1, 19), slug="arhiva")
    with pytest.raises(ValidationError) as exc_info:
        event.full_clean()
    assert "slug" in exc_info.value.error_dict


# --- AC-13: sequence --------------------------------------------------------------------------


def _shift_start(event):
    event.starts_at = event.starts_at - timedelta(hours=1)


def _shift_end(event):
    event.ends_at = event.ends_at + timedelta(hours=1)


def _cancel(event):
    event.status = "cancelled"


def _move_sr(event):
    event.location_sr = "Нова сала"


def _move_en(event):
    event.location_en = "New hall"


@pytest.mark.parametrize(
    "change",
    [_shift_start, _shift_end, _cancel, _move_sr, _move_en],
    ids=["starts_at", "ends_at", "status", "location_sr", "location_en"],
)
def test_event_sequence_grows_by_one_per_save_that_changes_time_place_or_status(change):
    event = make_event()
    assert event.sequence == 0
    change(event)
    event.save()
    event.refresh_from_db()
    assert event.sequence == 1
    event.starts_at = event.starts_at - timedelta(minutes=5)
    event.save()
    event.refresh_from_db()
    assert event.sequence == 2


def test_event_sequence_two_changed_fields_in_one_save_count_once():
    event = make_event()
    event.starts_at = event.starts_at + timedelta(days=1)
    event.ends_at = event.ends_at + timedelta(days=1)
    event.status = "cancelled"
    event.save()
    event.refresh_from_db()
    assert event.sequence == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("title_sr", "Измена"),
        ("title_en", "Changed"),
        ("description_sr", "<p>Измена</p>"),
        ("summary_sr", "Измена"),
        ("price_rsd", 500),
        ("registration_url", "https://example.org/p"),
    ],
)
def test_event_sequence_is_kept_when_only_other_fields_change(field, value):
    event = make_event()
    setattr(event, field, value)
    event.save()
    event.refresh_from_db()
    assert event.sequence == 0


def test_event_sequence_is_kept_on_save_without_changes():
    event = make_event()
    event.save()
    event.save()
    event.refresh_from_db()
    assert event.sequence == 0


# --- AC-14: visibility (table 6.3.1) ----------------------------------------------------------


@pytest.fixture
def table_events():
    return {
        "E1": make_event(
            title_sr="E1", starts_at=bg(2026, 11, 20, 19), ends_at=bg(2026, 11, 20, 21)
        ),
        "E2": make_event(
            title_sr="E2", starts_at=bg(2026, 11, 20, 10), ends_at=bg(2026, 11, 20, 12)
        ),
        "E3": make_event(
            title_sr="E3", starts_at=bg(2026, 11, 20, 10), ends_at=bg(2026, 11, 20, 12, 1)
        ),
        "E4": make_event(
            title_sr="E4", starts_at=bg(2026, 11, 19, 19), ends_at=bg(2026, 11, 19, 21)
        ),
        "E5": make_event(
            title_sr="E5",
            status="cancelled",
            starts_at=bg(2026, 11, 27, 19),
            ends_at=bg(2026, 11, 27, 21),
        ),
        "E6": make_event(
            title_sr="E6",
            status="draft",
            starts_at=bg(2026, 11, 27, 19),
            ends_at=bg(2026, 11, 27, 21),
        ),
    }


def _titles(events) -> list[str]:
    return [e.title_sr for e in events]


def test_upcoming_events_table_returns_running_first_cancelled_included_drafts_excluded(
    table_events,
):
    assert _titles(upcoming_events(NOW)) == ["E3", "E1", "E5"]


def test_past_events_table_returns_newest_first_and_event_ending_exactly_now(table_events):
    assert _titles(past_events(NOW)) == ["E2", "E4"]


def test_upcoming_and_past_events_never_overlap_and_never_contain_drafts(table_events):
    upcoming = {e.pk for e in upcoming_events(NOW)}
    past = {e.pk for e in past_events(NOW)}
    assert upcoming.isdisjoint(past)
    assert table_events["E6"].pk not in upcoming | past


def test_upcoming_events_same_start_are_ordered_by_pk():
    first = make_event(title_sr="Први")
    second = make_event(title_sr="Други")
    assert [e.pk for e in upcoming_events(NOW)] == [first.pk, second.pk]


def test_past_events_same_start_are_ordered_by_pk_descending():
    kwargs = {"starts_at": bg(2026, 11, 1, 19), "ends_at": bg(2026, 11, 1, 21)}
    first = make_event(title_sr="Први", **kwargs)
    second = make_event(title_sr="Други", **kwargs)
    assert [e.pk for e in past_events(NOW)] == [second.pk, first.pk]


def test_events_services_follow_the_given_time_not_the_clock(table_events):
    later = bg(2026, 11, 28, 0, 0)
    assert _titles(upcoming_events(later)) == []
    assert _titles(past_events(later)) == ["E5", "E1", "E3", "E2", "E4"]


# --- AC-10: cancelled events and location fallback in .ics ------------------------------------


def _ics(event, language="en"):
    body = ics_calendar(
        [event], language=language, event_url=lambda e: f"http://testserver/{language}/x/"
    )
    (vevent,) = Calendar.from_ical(body).walk("VEVENT")
    return vevent


def test_ics_cancelled_event_has_status_cancelled_and_prefixed_summary():
    event = make_reference_event(status="cancelled")
    en = _ics(event, "en")
    assert str(en["STATUS"]) == "CANCELLED"
    assert str(en["SUMMARY"]) == "Cancelled: Lecture: Mars"


def test_ics_cancelled_event_summary_in_serbian():
    event = make_reference_event(status="cancelled")
    assert str(_ics(event, "sr")["SUMMARY"]) == "Отказано: Предавање: Марс"


def test_ics_published_event_has_status_confirmed_and_plain_summary():
    vevent = _ics(make_reference_event())
    assert str(vevent["STATUS"]) == "CONFIRMED"
    assert str(vevent["SUMMARY"]) == "Lecture: Mars"


def test_ics_event_without_location_uses_site_settings_address():
    site = SiteSettings.load()
    site.address_sr = "Горњи град 16, Калемегдан, Београд"
    site.address_en = "Gornji grad 16, Kalemegdan, Belgrade"
    site.save()
    event = make_reference_event(location_sr="", location_en="")
    assert str(_ics(event, "en")["LOCATION"]) == "Gornji grad 16, Kalemegdan, Belgrade"
    assert str(_ics(event, "sr")["LOCATION"]) == "Горњи град 16, Калемегдан, Београд"


def test_ics_event_with_only_english_location_empty_uses_serbian_location():
    event = make_reference_event(location_en="")
    assert str(_ics(event, "en")["LOCATION"]) == "Опсерваторија, Калемегдан"


def test_ics_event_with_location_ignores_site_settings_address():
    vevent = _ics(make_reference_event(), "en")
    assert str(vevent["LOCATION"]) == "Observatory, Kalemegdan"
    assert re.search(r"Gornji|Горњи", str(vevent["LOCATION"])) is None
