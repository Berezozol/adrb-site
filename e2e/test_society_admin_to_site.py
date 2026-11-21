"""Scenario 5: a volunteer edits price and hours and adds a telescope; the public site shows it."""

from datetime import time

import pytest
from playwright.sync_api import expect

from pages.admin_pages import AdminChangeForm, AdminLoginPage
from pages.society_pages import (
    PAGE_SPECS,
    HomeVisitPage,
    PricesPage,
    SchedulePage,
    SitePage,
    TelescopesPage,
)

NEW_HOURS = "20:30–22:00"


@pytest.fixture
def scenario_data(site_settings):
    from apps.society.models import OpeningHours, PriceItem

    price = PriceItem.objects.create(
        category="observatory",
        name_sr="Одрасли",
        name_en="Adults",
        price_rsd=100,
        unit_sr="по особи",
        unit_en="per person",
    )
    hours = OpeningHours.objects.create(
        venue="observatory",
        weekdays=[5, 6],
        opens_at=time(20, 0),
        closes_at=time(22, 0),
        season="all",
    )
    return price, hours


def _volunteer_edits(page, volunteer, scenario_data, aperture: str | None) -> None:
    price, hours = scenario_data
    AdminLoginPage(page).log_in(*volunteer)

    price_form = AdminChangeForm(page, "society", "priceitem").open_change(price.pk)
    price_form.fill("price_rsd", "150")
    price_form.save()

    hours_form = AdminChangeForm(page, "society", "openinghours").open_change(hours.pk)
    hours_form.fill("opens_at", "20:30:00")
    hours_form.save()

    telescope_form = AdminChangeForm(page, "society", "telescope").open_add()
    telescope_form.fill_translated("name", "sr", "Добсон 300")
    telescope_form.fill_translated("name", "en", "Dobsonian 300")
    telescope_form.select("kind", "reflector")
    if aperture:
        telescope_form.fill("aperture_mm", aperture)
    telescope_form.save()


def test_volunteer_changes_reach_the_public_site(page, volunteer, scenario_data):
    prices = PricesPage(page).open("sr")
    expect(prices.table("observatory")).to_contain_text("100 дин.")

    _volunteer_edits(page, volunteer, scenario_data, aperture="300")

    prices.open("sr")
    expect(prices.table("observatory")).to_contain_text("150 дин.")
    expect(prices.table("observatory")).not_to_contain_text("100 дин.")

    home = HomeVisitPage(page).open("sr")
    expect(home.visit).to_contain_text("150 дин.")
    expect(home.visit).to_contain_text(NEW_HOURS)

    for key in PAGE_SPECS:
        expect(SitePage(page, key).open("sr").footer_hours).to_contain_text(NEW_HOURS)

    expect(SchedulePage(page).open("sr").hours).to_contain_text(NEW_HOURS)
    expect(TelescopesPage(page).open("sr").cards.filter(has_text="Добсон 300")).to_have_count(1)


def test_changes_are_visible_in_english_and_latin(page, volunteer, scenario_data):
    _volunteer_edits(page, volunteer, scenario_data, aperture=None)

    expect(PricesPage(page).open("en").table("observatory")).to_contain_text("150 RSD")
    en_home = HomeVisitPage(page).open("en")
    expect(en_home.visit).to_contain_text("150 RSD")
    expect(en_home.visit).to_contain_text(NEW_HOURS)
    expect(SitePage(page, "contact").open("en").footer_hours).to_contain_text(NEW_HOURS)
    expect(TelescopesPage(page).open("en").cards.filter(has_text="Dobsonian 300")).to_have_count(1)

    expect(PricesPage(page).open("sr-latn").table("observatory")).to_contain_text("150 din.")
    expect(SchedulePage(page).open("sr-latn").hours).to_contain_text(NEW_HOURS)
