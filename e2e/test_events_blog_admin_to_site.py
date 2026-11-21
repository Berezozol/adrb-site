"""Scenario 4: a volunteer creates an event and a news post in the admin; the site shows them."""

import re

import pytest
from playwright.sync_api import expect

from pages.admin_pages import AdminLoginPage, EventChangeForm, PostChangeForm
from pages.blog_pages import BlogListPage, BlogPostPage
from pages.events_pages import EventDetailPage, EventsListPage, HomeFeedsPage, belgrade_window

DESKTOP = {"width": 1280, "height": 800}
MOBILE = {"width": 360, "height": 740}

EVENT_TITLE_SR = "Астрономска вечер"
EVENT_TITLE_EN = "Astronomy evening"
EVENT_DESCRIPTION = "Долазите сви."
POST_TITLE_SR = "Одржана вечер посматрања"
POST_TITLE_EN = "Observing evening held"
POST_PLAIN = "Било је ведро. "
POST_BOLD = "Видели смо Сатурн"


def _create_event(page, volunteer) -> None:
    start, end = belgrade_window(7)
    AdminLoginPage(page).log_in(*volunteer)
    form = EventChangeForm(page).open_add()
    form.fill_event(
        title_sr=EVENT_TITLE_SR,
        title_en=EVENT_TITLE_EN,
        start=start,
        end=end,
        description_sr=EVENT_DESCRIPTION,
    )
    form.save()


@pytest.fixture
def observatory_tag(site_settings):
    from apps.blog.models import Tag

    return Tag.objects.create(name_sr="Опсерваторија", name_en="Observatory", slug="opservatorija")


def test_volunteer_creates_an_event_and_it_appears_on_the_site(page, volunteer):
    page.set_viewport_size(DESKTOP)
    _create_event(page, volunteer)

    expect(EventsListPage(page).open("sr").cards.filter(has_text=EVENT_TITLE_SR)).to_have_count(1)
    expect(HomeFeedsPage(page).open("sr").events).to_contain_text(EVENT_TITLE_SR)
    expect(EventsListPage(page).open("en").cards.filter(has_text=EVENT_TITLE_EN)).to_have_count(1)

    from apps.events.models import Event

    slug = Event.objects.get(title_sr=EVENT_TITLE_SR).slug
    detail = EventDetailPage(page, slug).open("sr")
    expect(detail.heading).to_have_text(EVENT_TITLE_SR)
    expect(detail.description).to_contain_text(EVENT_DESCRIPTION)
    expect(detail.when).to_contain_text("19:00–21:00")


def test_volunteer_creates_an_event_on_a_phone(page, volunteer):
    page.set_viewport_size(MOBILE)
    _create_event(page, volunteer)

    expect(EventsListPage(page).open("sr").cards.filter(has_text=EVENT_TITLE_SR)).to_have_count(1)


def test_volunteer_publishes_news_with_bold_text_and_a_tag(page, volunteer, observatory_tag):
    page.set_viewport_size(DESKTOP)
    AdminLoginPage(page).log_in(*volunteer)
    form = PostChangeForm(page).open_add()
    form.fill_post(
        title_sr=POST_TITLE_SR,
        title_en=POST_TITLE_EN,
        body_sr=POST_PLAIN,
        bold_sr=POST_BOLD,
        tag=("Опсер", "Опсерваторија"),
    )
    form.save()

    blog = BlogListPage(page).open("sr")
    card = blog.cards.filter(has_text=POST_TITLE_SR)
    expect(card).to_have_count(1)
    card.get_by_role("link", name=POST_TITLE_SR).first.click()

    from apps.blog.models import Post

    post_page = BlogPostPage(page, Post.objects.get(title_sr=POST_TITLE_SR).slug)
    expect(page).to_have_url(re.compile(rf"/sr/blog/{post_page.slug}/$"))
    expect(post_page.heading).to_have_text(POST_TITLE_SR)
    expect(post_page.body.locator("strong")).to_have_text(POST_BOLD)
    expect(post_page.tags).to_contain_text("Опсерваторија")

    feed = page.request.get("/sr/blog/rss.xml")
    assert feed.ok
    assert POST_TITLE_SR in feed.text()


def test_a_draft_post_stays_off_the_site(page, volunteer):
    page.set_viewport_size(DESKTOP)
    AdminLoginPage(page).log_in(*volunteer)
    form = PostChangeForm(page).open_add()
    form.fill_post(
        title_sr=POST_TITLE_SR,
        title_en=POST_TITLE_EN,
        body_sr="Радни текст.",
        status="draft",
    )
    form.save()

    from apps.blog.models import Post

    assert Post.objects.filter(title_sr=POST_TITLE_SR, status="draft").count() == 1
    expect(BlogListPage(page).open("sr").cards.filter(has_text=POST_TITLE_SR)).to_have_count(0)
