"""Stage D3.2 (AC-16..AC-18): the context of `first_visit_block`, `membership_block` and
`home_telescopes_block` in `apps/society/templatetags/society_tags.py`.

The tag functions are called directly, so the context is checked without the templates (the
frontend's part). Time is frozen where the tags read it (today decides the season and validity).
"""

from __future__ import annotations

import inspect
from datetime import date, time
from typing import Any

import pytest
from django.template import Context
from django.utils import translation

from apps.core.models import SiteSettings
from apps.society.templatetags import society_tags
from tests.society_factories import make_hours, make_price, make_telescope

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

NBSP = "\xa0"


def _call(name: str, lang: str = "sr") -> dict[str, Any]:
    function = getattr(society_tags, name)
    with translation.override(lang):
        if "context" in inspect.signature(function).parameters:
            return function(Context({}))
        return function()


# --- first_visit_block ------------------------------------------------------------------------


def test_first_visit_block_without_observatory_hours_has_no_observatory(freeze_winter):
    make_hours(venue="planetarium", weekdays=[1, 2], opens_at=time(11, 0))
    assert _call("first_visit_block").get("observatory") is None


def test_first_visit_block_without_any_hours_has_neither_row(freeze_winter):
    ctx = _call("first_visit_block")
    assert ctx.get("observatory") is None
    assert ctx.get("planetarium") is None


@pytest.mark.parametrize(
    ("fixture", "expected"),
    [("freeze_winter", "20:00–22:00"), ("freeze_summer", "21:00–23:00")],
    ids=["winter", "summer"],
)
def test_first_visit_block_observatory_row_is_the_one_of_the_current_season(
    request, fixture, expected
):
    request.getfixturevalue(fixture)
    make_hours(weekdays=[5], opens_at=time(20, 0), closes_at=time(22, 0), season="winter")
    make_hours(weekdays=[5], opens_at=time(21, 0), closes_at=time(23, 0), season="summer")
    row = _call("first_visit_block", "en")["observatory"]
    assert row.venue == "observatory"
    assert row.time_label == expected
    assert row.days_label == "Friday"


def test_first_visit_block_rows_carry_the_notes_of_the_hours(freeze_winter):
    make_hours(weekdays=[5], note_sr="Уз ведро време", note_en="Weather permitting")
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0), note_sr="Групе унапред")
    ctx = _call("first_visit_block")
    assert ctx["observatory"].note == "Уз ведро време"
    assert ctx["planetarium"].note == "Групе унапред"
    assert ctx["planetarium"].days_label == "Понедељак"


def test_first_visit_block_address_and_forecast_url_come_from_the_site(freeze_winter):
    make_hours()
    settings = SiteSettings.load()
    settings.address = "Старо здање 1, Београд"
    settings.save()
    ctx = _call("first_visit_block")
    assert ctx["address"] == "Старо здање 1, Београд"
    assert ctx["forecast_url"] == "/sr/prognoza/"


def test_first_visit_block_planetarium_price_note_is_of_the_first_valid_paid_price(freeze_winter):
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0))
    make_price(category="planetarium", price_rsd=0, order=0, note_sr="Бесплатно за чланове")
    make_price(
        category="planetarium",
        price_rsd=300,
        order=1,
        note_sr="Група до 20",
        valid_until=date(2026, 1, 1),
    )  # expired
    make_price(category="planetarium", price_rsd=250, order=2, note_sr="Деца до 7 година")
    make_price(category="planetarium", price_rsd=400, order=3, note_sr="Друга напомена")
    make_price(category="observatory", price_rsd=100, order=0, note_sr="Туђа напомена")
    assert _call("first_visit_block")["planetarium_price_note"] == "Деца до 7 година"


def test_first_visit_block_planetarium_price_note_without_prices_is_empty(freeze_winter):
    make_hours(venue="planetarium", weekdays=[1], opens_at=time(11, 0))
    assert _call("first_visit_block")["planetarium_price_note"] == ""


# --- membership_block -------------------------------------------------------------------------


def test_membership_block_without_a_membership_price_has_none(freeze_winter):
    make_price(category="observatory", price_rsd=100)
    assert _call("membership_block").get("membership") is None


def test_membership_block_membership_is_the_first_valid_price_of_the_category(freeze_winter):
    make_price(
        category="membership",
        name_sr="Стара",
        price_rsd=900,
        order=0,
        valid_until=date(2025, 12, 31),
    )
    make_price(
        category="membership",
        name_sr="Редовна",
        name_en="Regular",
        price_rsd=1400,
        order=1,
        unit_sr="годишње",
        note_sr="Укључује билтен",
    )
    make_price(category="membership", name_sr="Студентска", price_rsd=700, order=2)
    row = _call("membership_block")["membership"]
    assert row.name == "Редовна"
    assert row.amount_label == f"1400{NBSP}дин."
    assert row.unit == "годишње"
    assert row.note == "Укључује билтен"


def test_membership_block_only_expired_membership_prices_give_none(freeze_winter):
    make_price(category="membership", price_rsd=900, valid_until=date(2025, 12, 31))
    assert _call("membership_block").get("membership") is None


def test_membership_block_contacts_come_from_the_site_settings(freeze_winter):
    settings = SiteSettings.load()
    settings.phone = "011 303-2133"
    settings.email = "info@example.org"
    settings.save()
    ctx = _call("membership_block")
    assert ctx["phone"] == "011 303-2133"
    assert ctx["phone_href"] == "tel:+381113032133"
    assert ctx["email"] == "info@example.org"
    assert ctx["prices_url"] == "/sr/cene/"


# --- first_visit_block: telescopes and planetarium address (F3, F5; spec 6.2) -----------


def test_first_visit_block_public_telescopes_are_the_public_ones_in_the_model_order(freeze_winter):
    make_telescope(name_sr="Трећи", order=2, is_public=True)
    make_telescope(name_sr="Први", order=0, is_public=True)
    make_telescope(name_sr="Скривени", order=1, is_public=False)
    ctx = _call("first_visit_block")
    assert [t.name for t in ctx["public_telescopes"]] == ["Први", "Трећи"]
    assert ctx["telescopes_url"] == "/sr/teleskopi/"


def test_first_visit_block_without_public_telescopes_has_an_empty_list(freeze_winter):
    make_telescope(is_public=False)
    assert list(_call("first_visit_block")["public_telescopes"]) == []


def test_first_visit_block_planetarium_address_comes_from_the_site_settings(freeze_winter):
    settings = SiteSettings.load()
    settings.planetarium_address_sr = "Адреса планетаријума 1"
    settings.planetarium_address_en = "Planetarium street 1"
    settings.save()
    assert _call("first_visit_block")["planetarium_address"] == "Адреса планетаријума 1"
    assert _call("first_visit_block", "en")["planetarium_address"] == "Planetarium street 1"


def test_first_visit_block_planetarium_address_is_empty_when_not_set(freeze_winter):
    settings = SiteSettings.load()
    settings.planetarium_address_sr = ""
    settings.planetarium_address_en = ""
    settings.save()
    assert _call("first_visit_block")["planetarium_address"] == ""


def test_home_telescopes_block_is_gone():
    assert not hasattr(society_tags, "home_telescopes_block")
