"""Stage R2: volunteers of the permission groups (staff, not superusers) follow the guide.

AC-11: the editor group runs events and the blog (and sees nothing else in the menu).
AC-12: the board group changes a price and opening hours; the public site shows both.
The groups come from ``apps.core.groups`` (``post_migrate``); the fixtures never create them.
"""

import pytest
from playwright.sync_api import expect

from pages.admin_pages import (
    ADMIN_SIDEBAR_MIN_WIDTH,
    AdminChangeForm,
    AdminLoginPage,
    AdminShell,
    EventChangeForm,
    PostChangeForm,
)
from pages.blog_pages import BlogListPage, BlogTagPage
from pages.events_pages import EventDetailPage, EventsListPage, HomeFeedsPage, belgrade_window
from pages.society_pages import PAGE_SPECS, HomeVisitPage, PricesPage, SchedulePage, SitePage

# The viewport shows the sidebar menu of the admin (the guide speaks about "the menu").
WIDE = {"width": ADMIN_SIDEBAR_MIN_WIDTH + 64, "height": 900}

# Sidebar links as the Serbian admin renders them (sections are headings, not links).
EVENTS_LINK = "Догађаји"
POSTS_LINK = "Записи"
TAGS_LINK = "Ознаке"
PRICES_LINK = "Цене"
HOURS_LINK = "Радно време"
USERS_LINK = "Корисници"
GROUPS_LINK = "Групе"

EVENT_TITLE_SR = "Посматрање Месеца уживо"
EVENT_TITLE_EN = "Moon observing live"
POST_TITLE_SR = "Извештај са посматрања"
POST_TITLE_EN = "Observing report"
TAG_SR = "Зимско небо"
TAG_EN = "Winter sky"
NEW_PRICE = "150"
NEW_HOURS = "20:30–22:00"


def _next_saturday_offset() -> int:
    """Days from today to the nearest Saturday after today (Belgrade date)."""
    from datetime import datetime

    from pages.events_pages import BELGRADE

    weekday = datetime.now(BELGRADE).date().weekday()
    return (5 - weekday) % 7 or 7


def test_group_fixture_fails_clearly_without_the_group(site_settings, admin_language):
    """Guard: a missing group is a clear failure of the fixture, never a silently created one."""
    from conftest import _group_staff_user
    from django.contrib.auth.models import Group

    Group.objects.filter(name="Уредник садржаја").delete()
    with pytest.raises(pytest.fail.Exception, match="does not exist"):
        _group_staff_user("Уредник садржаја", "nobody")


def test_editor_sees_only_events_and_blog_in_the_menu(page, editor_volunteer):
    page.set_viewport_size(WIDE)
    AdminLoginPage(page).log_in(*editor_volunteer)
    shell = AdminShell(page)

    for name in (EVENTS_LINK, POSTS_LINK, TAGS_LINK):
        expect(shell.menu_link(name)).to_be_visible()
    for name in (PRICES_LINK, HOURS_LINK, USERS_LINK, GROUPS_LINK):
        expect(shell.menu_link(name)).to_have_count(0)


def test_editor_publishes_an_event_and_a_post_with_a_new_tag(
    page, editor_volunteer, assert_no_serious_a11y_violations
):
    page.set_viewport_size(WIDE)
    username, _ = editor_volunteer
    AdminLoginPage(page).log_in(*editor_volunteer)
    shell = AdminShell(page)

    # Event: Догађаји -> Догађаји -> Додај, the nearest Saturday 19:00-21:00 (guide, section 4).
    start, end = belgrade_window(_next_saturday_offset())
    shell.open_menu_item(EVENTS_LINK)
    shell.click_add()
    event_form = EventChangeForm(page)
    event_form.fill_event(
        title_sr=EVENT_TITLE_SR,
        title_en=EVENT_TITLE_EN,
        start=start,
        end=end,
        kind="observation",
        status="published",
    )
    event_form.save()

    # New tag: Блог -> Ознаке -> Додај (guide, section 5).
    shell.open_menu_item(TAGS_LINK)
    shell.click_add()
    tag_form = AdminChangeForm(page, "blog", "tag")
    tag_form.fill_translated("name", "sr", TAG_SR)
    tag_form.fill_translated("name", "en", TAG_EN)
    tag_form.save()

    # Post with that tag: Блог -> Записи -> Додај.
    shell.open_menu_item(POSTS_LINK)
    shell.click_add()
    post_form = PostChangeForm(page)
    post_form.fill_post(
        title_sr=POST_TITLE_SR,
        title_en=POST_TITLE_EN,
        body_sr="Било је ведро.",
        kind="blog",
        tag=(TAG_SR[:4], TAG_SR),
    )
    post_form.save()
    shell.log_out(username)
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Успешно сте се одјавили из администрације"
    )

    from apps.blog.models import Post, Tag
    from apps.events.models import Event

    event = Event.objects.get(title_sr=EVENT_TITLE_SR)
    assert event.status == "published"
    tag = Tag.objects.get(name_sr=TAG_SR)
    assert list(Post.objects.get(title_sr=POST_TITLE_SR).tags.all()) == [tag]

    home = HomeFeedsPage(page).open("sr")
    expect(home.events).to_contain_text(EVENT_TITLE_SR)
    expect(home.posts).to_contain_text(POST_TITLE_SR)
    expect(EventsListPage(page).open("sr").cards.filter(has_text=EVENT_TITLE_SR)).to_have_count(1)
    detail = EventDetailPage(page, event.slug).open("sr")
    expect(detail.when).to_contain_text("19:00–21:00")
    assert_no_serious_a11y_violations()

    blog = BlogListPage(page).open("sr")
    expect(blog.cards.filter(has_text=POST_TITLE_SR)).to_have_count(1)
    expect(blog.tag_list).to_contain_text(TAG_SR)
    tag_page = BlogTagPage(page, tag.slug).open("sr")
    expect(tag_page.cards.filter(has_text=POST_TITLE_SR)).to_have_count(1)


def test_board_changes_a_price_and_opening_hours(page, board_volunteer, society_content):
    from apps.society.models import OpeningHours

    page.set_viewport_size(WIDE)
    AdminLoginPage(page).log_in(*board_volunteer)
    shell = AdminShell(page)
    for name in (PRICES_LINK, HOURS_LINK):
        expect(shell.menu_link(name)).to_be_visible()
    expect(shell.menu_link(USERS_LINK)).to_have_count(0)

    prices = PricesPage(page).open("sr")
    expect(prices.table("observatory")).to_contain_text("100 дин.")
    page.goto("/admin/")

    # Prices: quick edit of the amount in the list (guide, section 6).
    shell.open_menu_item(PRICES_LINK)
    row = page.locator("tr").filter(has_text="Одрасли").filter(has_text="Опсерваторија")
    row.locator("input[name$='price_rsd']").fill(NEW_PRICE)
    page.locator("[name='_save']").click()
    expect(row.locator("input[name$='price_rsd']")).to_have_value(NEW_PRICE)

    # Opening hours: the change form (guide, section 7).
    hours = OpeningHours.objects.get(venue="observatory")
    shell.open_menu_item(HOURS_LINK)
    hours_form = AdminChangeForm(page, "society", "openinghours").open_change(hours.pk)
    hours_form.fill("opens_at", "20:30:00")
    hours_form.save()

    expect(prices.open("sr").table("observatory")).to_contain_text("150 дин.")
    expect(prices.table("observatory")).not_to_contain_text("100 дин.")
    home = HomeVisitPage(page).open("sr")
    expect(home.visit).to_contain_text("150 дин.")
    expect(home.visit).to_contain_text(NEW_HOURS)
    for key in PAGE_SPECS:
        expect(SitePage(page, key).open("sr").footer_hours).to_contain_text(NEW_HOURS)
    expect(SchedulePage(page).open("sr").hours).to_contain_text(NEW_HOURS)
