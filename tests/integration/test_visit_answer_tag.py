"""Stage D3: the context of the inclusion tag `{% visit_answer %}` (AC-7, AC-9).

The tag function is called directly, so the context is checked without the template
`components/visit_answer.html` (it is the frontend's part). Time is frozen where the tag reads it.
"""

from __future__ import annotations

import inspect
from datetime import date, time
from typing import Any

import pytest
import time_machine
from django.template import Context
from django.urls import reverse
from django.utils import translation

from apps.core.templatetags import core_tags
from tests.events_factories import bg, make_event
from tests.html_helpers import parse
from tests.sky_factories import make_s1
from tests.society_factories import make_hours, make_price

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def _context(rf, lang: str = "sr") -> dict[str, Any]:
    """Call the tag function the way the template engine does and return its context."""
    function = core_tags.visit_answer
    context = Context({"request": rf.get(f"/{lang}/")})
    if "context" in inspect.signature(function).parameters:
        return function(context)
    return function()


def _extra(ctx: dict[str, Any], name: str) -> Any:
    return ctx[name] if name in ctx else getattr(ctx["answer"], name)


def test_visit_answer_tag_is_registered_in_core_tags():
    from django.template import Template

    # An unknown tag raises TemplateSyntaxError at compile time.
    Template("{% load core_tags %}{% visit_answer %}")


# --- opening and facts ------------------------------------------------------------------------


def test_visit_answer_opening_and_facts_follow_the_hours_and_prices(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None, season="winter")
    make_price(category="observatory", price_rsd=200)
    answer = _context(rf)["answer"]
    assert answer.opening.is_today is True  # 2026-11-20 is a Friday
    assert answer.opening.date == date(2026, 11, 20)
    assert answer.opening.time_label == "20:00"
    assert [(f.venue, f.time_label, f.price_label) for f in answer.facts] == [
        ("observatory", "од 20:00", "200 дин.")
    ]


def test_visit_answer_without_any_hours_is_none_so_the_block_is_not_drawn(rf, freeze_events_now):
    # Spec 6: `answer is None` when there are no hours; AC-8: no rows, no block.
    make_event(starts_at=bg(2026, 11, 25, 19), ends_at=bg(2026, 11, 25, 21))
    assert _context(rf)["answer"] is None


def test_visit_answer_facts_are_in_the_active_language(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0))
    with translation.override("en"):
        answer = _context(rf, "en")["answer"]
    assert [f.venue_label for f in answer.facts] == ["Observatory"]
    assert answer.facts[0].time_label == "20:00–22:00"


# --- contacts ---------------------------------------------------------------------------------


def test_visit_answer_contact_fields_come_from_the_site_settings(rf, freeze_events_now):
    ctx = _context(rf)
    assert _extra(ctx, "phone") == "011 303-2133"
    assert _extra(ctx, "phone_href") == "tel:+381113032133"
    with translation.override("sr"):
        assert _extra(ctx, "contact_url") == reverse("society:contact")
    assert str(_extra(ctx, "contact_url")).endswith("/kontakt/")


# --- forecast of the opening day --------------------------------------------------------------


def test_visit_answer_forecast_is_the_day_of_the_opening(rf, freeze_forecast_now):
    make_s1()  # Friday 2026-11-27 -> "go", Saturday 2026-11-28 -> "no_go"
    answer = _context(rf)["answer"]
    assert answer.opening.date == date(2026, 11, 27)
    assert answer.forecast is not None
    assert answer.forecast.date == answer.opening.date
    assert answer.forecast.state == "go"
    assert answer.forecast.state_label == "Посматрамо"


def test_visit_answer_forecast_follows_the_opening_day_to_saturday(rf):
    make_s1()
    # Friday evening after the Friday session ends is not detectable without a closing time, so
    # the hours get one: Friday 23:30 -> the next opening is Saturday.
    from apps.society.models import OpeningHours

    OpeningHours.objects.update(closes_at=time(22, 0))
    with time_machine.travel(bg(2026, 11, 27, 23, 30), tick=False):
        answer = _context(rf)["answer"]
    assert answer.opening.date == date(2026, 11, 28)
    assert answer.forecast is not None
    assert answer.forecast.date == date(2026, 11, 28)
    assert answer.forecast.state == "no_go"


def test_visit_answer_forecast_is_none_when_no_forecast_was_ever_received(rf, freeze_forecast_now):
    make_s1(empty=True)  # hours exist, no snapshots
    answer = _context(rf)["answer"]
    assert answer.opening.date == date(2026, 11, 27)
    assert answer.forecast is None


# --- the nearest event ------------------------------------------------------------------------


def test_visit_answer_without_events_has_no_nearest_and_not_ongoing(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    answer = _context(rf)["answer"]
    assert answer.nearest is None
    assert answer.nearest_ongoing is False


def test_visit_answer_future_event_is_nearest_and_not_ongoing(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    later = make_event(
        title_sr="Касније", starts_at=bg(2026, 11, 30, 19), ends_at=bg(2026, 11, 30, 21)
    )
    soon = make_event(
        title_sr="Раније", starts_at=bg(2026, 11, 25, 19), ends_at=bg(2026, 11, 25, 21)
    )
    answer = _context(rf)["answer"]
    assert answer.nearest == soon
    assert answer.nearest != later
    assert answer.nearest_ongoing is False


def test_visit_answer_running_event_is_nearest_and_ongoing(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    # NOW is 2026-11-20 12:00: the event started at 10:00 and ends in the evening.
    running = make_event(
        title_sr="У току", starts_at=bg(2026, 11, 20, 10), ends_at=bg(2026, 11, 20, 22)
    )
    make_event(title_sr="Следеће", starts_at=bg(2026, 11, 25, 19), ends_at=bg(2026, 11, 25, 21))
    answer = _context(rf)["answer"]
    assert answer.nearest == running
    assert answer.nearest_ongoing is True


def test_visit_answer_event_that_starts_exactly_now_counts_as_ongoing(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    event = make_event(starts_at=bg(2026, 11, 20, 12), ends_at=bg(2026, 11, 20, 14))
    answer = _context(rf)["answer"]
    assert answer.nearest == event
    assert answer.nearest_ongoing is True


def test_visit_answer_ignores_finished_and_draft_events(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    make_event(title_sr="Прошло", starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21))
    make_event(title_sr="Нацрт", status="draft", starts_at=bg(2026, 11, 21, 19))
    answer = _context(rf)["answer"]
    assert answer.nearest is None
    assert answer.nearest_ongoing is False


def test_visit_answer_nearest_skips_a_cancelled_event_before_a_published_one(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    make_event(title_sr="Отказано", status="cancelled", starts_at=bg(2026, 11, 22, 19))
    make_event(title_sr="Објављено", starts_at=bg(2026, 11, 24, 19), ends_at=bg(2026, 11, 24, 21))
    answer = _context(rf)["answer"]
    assert answer.nearest is not None
    assert answer.nearest.title_sr == "Објављено"


def test_visit_answer_nearest_skips_a_cancelled_event_that_is_running(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    make_event(
        title_sr="Отказана изложба",
        status="cancelled",
        starts_at=bg(2026, 11, 1, 10),
        ends_at=bg(2026, 12, 30, 18),
    )
    make_event(title_sr="Следеће", starts_at=bg(2026, 11, 24, 19), ends_at=bg(2026, 11, 24, 21))
    answer = _context(rf)["answer"]
    assert answer.nearest.title_sr == "Следеће"
    assert answer.nearest_ongoing is False


def test_visit_answer_only_cancelled_events_give_no_nearest(rf, freeze_events_now):
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=None)
    make_event(title_sr="Отказано", status="cancelled", starts_at=bg(2026, 11, 22, 19))
    make_event(title_sr="Отказано 2", status="cancelled", starts_at=bg(2026, 11, 25, 19))
    answer = _context(rf)["answer"]
    assert answer.nearest is None
    assert answer.nearest_ongoing is False


def test_visit_answer_renders_inside_a_template_with_opening_hours(rf, freeze_events_now):
    """Smoke check of the whole chain: the tag compiles and renders a context-less page."""
    from django.template import engines

    make_hours()
    html = (
        engines["django"]
        .from_string("{% load core_tags %}{% visit_answer %}")
        .render({"request": rf.get("/sr/")})
    )
    root = parse(html)
    assert root.find_all("visit-answer")
    assert "Петак и субота" in root.one("visit-facts").text
