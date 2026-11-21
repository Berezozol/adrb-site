"""Admin sign-in (AC-10) and user administration through the admin forms (AC-17)."""

import re

from playwright.sync_api import expect

from pages.admin_pages import (
    AdminLoginPage,
    UserAdminForm,
    set_admin_language,
)


def test_volunteer_signs_in_on_the_login_page_and_lands_on_the_admin_index(page, volunteer):
    AdminLoginPage(page).log_in(*volunteer)

    expect(page).to_have_url(re.compile(r"/admin/$"))


def test_a_wrong_password_keeps_the_volunteer_on_the_login_page(page, volunteer):
    username, _password = volunteer
    login = AdminLoginPage(page).open()
    login.submit(username, "not-the-password")

    expect(login.form).to_be_visible()
    expect(page).to_have_url(re.compile(r"/admin/login/"))


def test_a_protected_admin_page_leads_to_login_and_back_after_signing_in(page, volunteer):
    page.goto("/admin/events/event/")

    expect(page).to_have_url(re.compile(r"/admin/login/\?next=/admin/events/event/"))
    login = AdminLoginPage(page)
    expect(login.form).to_be_visible()
    login.submit(*volunteer)

    expect(page).to_have_url(re.compile(r"/admin/events/event/$"))


def test_login_with_next_on_the_login_page_returns_to_the_requested_page(page, volunteer):
    AdminLoginPage(page).open(next_path="/admin/blog/post/").submit(*volunteer)

    expect(page).to_have_url(re.compile(r"/admin/blog/post/$"))


def test_admin_creates_a_user_and_changes_the_password_through_the_forms(
    page, context, base_url, volunteer, new_user_password
):
    from django.contrib.auth import get_user_model

    users = UserAdminForm(page)
    AdminLoginPage(page).log_in(*volunteer)

    users.create("new.volunteer", new_user_password)
    created = get_user_model().objects.get(username="new.volunteer")
    assert created.check_password(new_user_password)
    users.allow_admin_login()

    replacement = new_user_password[::-1] + "x"
    users.change_password(created.pk, replacement)
    created.refresh_from_db()
    assert created.check_password(replacement)
    assert not created.check_password(new_user_password)

    # Sign out by dropping the session; the language cookie is pinned again like on a first visit.
    context.clear_cookies()
    set_admin_language(context, base_url, "sr")
    login = AdminLoginPage(page).open()
    login.submit("new.volunteer", new_user_password)
    expect(login.form).to_be_visible()
    expect(page).to_have_url(re.compile(r"/admin/login/"))

    login.submit("new.volunteer", replacement)
    expect(page).to_have_url(re.compile(r"/admin/$"))
