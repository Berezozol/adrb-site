"""Stage E2, AC-43: the "Управа" writes "How to get there" in the site settings; the site shows it.

The volunteer is a staff member of the board group (not a superuser). Before the entry the
contact page has no directions section and the home button says "Address and contact"; after
it the section stands on ``/kontakt/#directions`` and the button is "How to get there".
"""

import re

from playwright.sync_api import expect

from pages.admin_pages import AdminChangeForm, AdminLoginPage
from pages.society_pages import ContactPage, HomeVisitPage

DIRECTIONS_SR = "Аутобус 31 до Калемегдана.\n\nУлаз <b>из</b> парка, лево од капије."
DIRECTIONS_EN = "Take bus 31 to Kalemegdan.\n\nThe entrance is in the park, left of the gate."


def test_board_writes_the_directions_and_the_site_shows_them(
    page, board_volunteer, frozen_forecast
):
    from scenario_data.forecast_moments import T1

    frozen_forecast(T1)  # the home answer card needs the hours of the observatory
    contact = ContactPage(page).open("sr")
    expect(contact.directions).to_have_count(0)
    home = HomeVisitPage(page).open("sr")
    expect(home.directions).to_have_text("Адреса и контакт")

    AdminLoginPage(page).log_in(*board_volunteer)
    form = AdminChangeForm(page, "core", "sitesettings").open_change(1)
    form.fill_translated("directions", "sr", DIRECTIONS_SR)
    form.fill_translated("directions", "en", DIRECTIONS_EN)
    form.save(lands_on="change")  # a singleton: the list redirects straight to the form

    contact = ContactPage(page).open("sr")
    expect(contact.directions).to_be_visible()
    section = page.locator("#directions")  # AC-72: an h3 inside the "Where we are" section
    expect(section.get_by_role("heading", level=3)).to_have_text("Како доћи")
    expect(contact.directions).to_contain_text("Аутобус 31 до Калемегдана.")
    expect(contact.directions).to_contain_text("<b>из</b>")  # text, not markup
    expect(contact.directions.locator("b")).to_have_count(0)
    expect(contact.directions.locator("p")).to_have_count(2)

    home = HomeVisitPage(page).open("sr")
    expect(home.directions).to_have_text("Како доћи")
    home.directions.click()
    page.wait_for_url(re.compile(r"/sr/kontakt/#directions$"))
    expect(ContactPage(page).directions).to_be_visible()

    english = ContactPage(page).open("en")
    expect(page.locator("#directions").get_by_role("heading", level=3)).to_have_text(
        "How to get there"
    )
    expect(english.directions).to_contain_text("The entrance is in the park")
    expect(HomeVisitPage(page).open("en").directions).to_have_text("How to get there")
