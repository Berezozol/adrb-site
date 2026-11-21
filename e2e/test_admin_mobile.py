"""The admin on a 360 px phone: no horizontal scroll in either theme (AC-15), events (AC-16)."""

import pytest
from playwright.sync_api import expect

from pages.admin_pages import AdminLoginPage, EventChangeForm, expect_admin_theme, use_admin_theme
from pages.events_pages import EventsListPage, belgrade_window

PHONE = {"width": 360, "height": 740}
THEMES = ["light", "dark"]

# name -> (url name, args resolved from the ``admin_content`` fixture or fixed, needs sign-in)
PAGES = {
    "login": ("admin:login", None, False),
    "index": ("admin:index", None, True),
    "historysection-add": ("admin:society_historysection_add", None, True),
    "person-add": ("admin:society_person_add", None, True),
    "telescope-add": ("admin:society_telescope_add", None, True),
    "priceitem-add": ("admin:society_priceitem_add", None, True),
    "openinghours-add": ("admin:society_openinghours_add", None, True),
    "meeting-add": ("admin:society_meeting_add", None, True),
    "event-add": ("admin:events_event_add", None, True),
    "post-add": ("admin:blog_post_add", None, True),
    "tag-add": ("admin:blog_tag_add", None, True),
    "user-add": ("admin:auth_user_add", None, True),
    "sitesettings-change": ("admin:core_sitesettings_change", (1,), True),
    "person-change-with-photo": ("admin:society_person_change", "photo", True),
    "person-list": ("admin:society_person_changelist", None, True),
    "priceitem-list": ("admin:society_priceitem_changelist", None, True),
    "event-list": ("admin:events_event_changelist", None, True),
}


def _scroll_width(page) -> int:
    """``documentElement.scrollWidth`` once fonts and styles are applied."""
    page.wait_for_load_state("load")
    return page.evaluate("document.fonts.ready.then(() => document.documentElement.scrollWidth)")


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("name", PAGES)
def test_admin_page_has_no_horizontal_scroll_on_a_phone(
    page, volunteer, admin_content, name, theme
):
    from django.urls import reverse

    url_name, args, signed_in = PAGES[name]
    if args == "photo":
        args = (admin_content.person_with_photo_pk,)
    page.set_viewport_size(PHONE)
    use_admin_theme(page, theme)
    if signed_in:
        AdminLoginPage(page).log_in(*volunteer)
    page.goto(reverse(url_name, args=args))
    expect_admin_theme(page, theme)

    assert _scroll_width(page) <= PHONE["width"], f"{name} ({theme}) overflows {PHONE['width']} px"


def test_volunteer_creates_an_event_on_a_phone_in_the_dark_theme(page, volunteer):
    page.set_viewport_size(PHONE)
    use_admin_theme(page, "dark")
    start, end = belgrade_window(7)
    AdminLoginPage(page).log_in(*volunteer)
    form = EventChangeForm(page).open_add()
    expect_admin_theme(page, "dark")
    form.fill_event(
        title_sr="Мобилно вече",
        title_en="Mobile evening",
        start=start,
        end=end,
        description_sr="Створено са телефона.",
    )
    form.save()

    from apps.events.models import Event

    assert Event.objects.filter(title_sr="Мобилно вече", status="published").count() == 1
    cards = EventsListPage(page).open("sr").cards
    expect(cards.filter(has_text="Мобилно вече")).to_have_count(1)
