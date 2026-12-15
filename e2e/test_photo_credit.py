"""Photo credit lines and portraits, and no foreign hosts (spec 2026-12-15, AC-4..AC-7, AC-27).

Rows are made by ORM with generated PNG files; ``live_server`` serves no media, so ``page.route``
answers ``/media/**``. The browser must contact only the host of the site itself.
"""

from urllib.parse import urlparse

import pytest
from conftest import _freeze_default_clock, png_bytes
from playwright.sync_api import expect

AUTHOR = "Jane Doe"
SOURCE = "https://commons.wikimedia.org/wiki/File:Jane_Doe_test.jpg"
CC_BY_SA_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/"
ABOUT = "/sr/o-drustvu/"
TELESCOPES = "/sr/teleskopi/"
BLOG = "/sr/blog/"
EVENTS = "/sr/dogadjaji/"


@pytest.fixture
def photo_world(request, site_settings, page):
    """Society content plus photos on the president, a telescope, a post and an event."""
    _freeze_default_clock(request)
    from django.core.files.base import ContentFile

    from apps.blog.models import Post
    from apps.events.models import Event
    from apps.society.models import Person, Telescope

    request.getfixturevalue("society_content")
    content = request.getfixturevalue("events_blog_content")
    body = png_bytes((320, 400))
    page.route(
        "**/media/**",
        lambda route: route.fulfill(status=200, content_type="image/png", body=body),
    )

    def credit(prefix: str, license_code: str) -> dict[str, str]:
        return {
            f"{prefix}_credit": AUTHOR,
            f"{prefix}_license": license_code,
            f"{prefix}_source_url": SOURCE,
        }

    president = Person.objects.get(role="president")
    president.photo.save("president.png", ContentFile(body), save=False)
    for field, value in credit("photo", "cc-by-sa-4.0").items():
        setattr(president, field, value)
    president.save()
    telescope = Telescope.objects.get(name_en="Refractor 102")
    telescope.photo.save("refractor.png", ContentFile(body), save=False)
    for field, value in credit("photo", "cc-by-sa-4.0").items():
        setattr(telescope, field, value)
    telescope.save()
    post = Post.objects.get(slug=content.post_slug)
    post.cover.save("cover.png", ContentFile(body), save=False)
    post.cover_alt_sr = post.cover_alt_en = "Cover"
    for field, value in credit("cover", "cc-by-4.0").items():
        setattr(post, field, value)
    post.save()
    event = Event.objects.get(slug=content.event_slug)
    event.cover.save("event.png", ContentFile(body), save=False)
    event.cover_alt_sr = event.cover_alt_en = "Cover"
    for field, value in credit("cover", "cc-by-4.0").items():
        setattr(event, field, value)
    event.save()
    return content


def test_president_portrait_has_a_size_and_a_credit(page, photo_world):
    page.goto(ABOUT)
    roll = page.get_by_test_id("people-roll")
    expect(roll).to_be_visible()
    card = roll.get_by_test_id("person-card").filter(has=page.get_by_test_id("person-photo"))
    expect(card).to_have_count(1)
    photo = card.get_by_test_id("person-photo")
    expect(photo).to_have_attribute("width", "64")
    expect(photo).to_have_attribute("height", "80")
    credit = card.get_by_test_id("photo-credit")
    expect(credit).to_contain_text(AUTHOR)
    expect(credit).to_have_attribute("data-license", "cc-by-sa-4.0")
    expect(credit.get_by_role("link", name="CC BY-SA 4.0")).to_have_attribute("href", CC_BY_SA_URL)
    # Another person of the roll has no photo, so no portrait and no credit.
    others = roll.get_by_test_id("person-card").filter(has_not=page.get_by_test_id("person-photo"))
    expect(others.get_by_test_id("photo-credit")).to_have_count(0)


def test_telescope_photo_has_the_full_credit_with_a_source_link(page, photo_world):
    page.goto(TELESCOPES)
    credit = page.get_by_test_id("photo-credit")
    expect(credit).to_have_count(1)
    expect(credit).to_contain_text(AUTHOR)
    expect(credit.get_by_role("link", name="CC BY-SA 4.0")).to_have_attribute("href", CC_BY_SA_URL)
    assert credit.locator(f"a[href='{SOURCE}']").count() == 1


def test_post_card_has_the_short_credit_and_the_post_the_full_one(page, photo_world):
    page.goto(BLOG)
    card_credit = page.get_by_test_id("photo-credit")
    expect(card_credit).to_have_count(1)
    expect(card_credit).to_contain_text(AUTHOR)
    expect(card_credit.locator("a[href^='https://commons']")).to_have_count(0)

    page.goto(f"{BLOG}{photo_world.post_slug}/")
    credit = page.get_by_test_id("photo-credit")
    expect(credit).to_have_count(1)
    expect(credit).to_have_attribute("data-license", "cc-by-4.0")
    expect(credit.get_by_role("link", name="CC BY 4.0")).to_have_attribute("href", CC_BY_URL)
    expect(credit.locator(f"a[href='{SOURCE}']")).to_have_count(1)


def test_event_card_has_the_short_credit_and_the_event_the_full_one(page, photo_world):
    page.goto(EVENTS)
    card_credit = page.get_by_test_id("photo-credit")
    expect(card_credit).to_have_count(1)
    expect(card_credit).to_contain_text(AUTHOR)
    expect(card_credit.locator("a[href^='https://commons']")).to_have_count(0)

    page.goto(f"{EVENTS}{photo_world.event_slug}/")
    expect(page.get_by_test_id("event-cover")).to_be_visible()
    credit = page.get_by_test_id("photo-credit")
    expect(credit).to_have_count(1)
    expect(credit).to_have_attribute("data-license", "cc-by-4.0")
    expect(credit.get_by_role("link", name="CC BY 4.0")).to_have_attribute("href", CC_BY_URL)
    expect(credit.locator(f"a[href='{SOURCE}']")).to_have_count(1)


def test_the_adrb_licence_credits_the_society_without_a_creative_commons_link(page, photo_world):
    from apps.society.models import Person, Telescope

    own = {
        "photo_credit": "ADRB",
        "photo_license": "adrb",
        "photo_source_url": "https://adrb.org/o-nama/",
    }
    Person.objects.filter(role="president").update(**own)
    Telescope.objects.filter(name_en="Refractor 102").update(**own)

    page.goto("/en/o-drustvu/")
    short = page.get_by_test_id("people-roll").get_by_test_id("photo-credit")
    expect(short).to_have_attribute("data-license", "adrb")
    expect(short).to_contain_text("Photo: ADRB")
    expect(short.locator("a[href*='creativecommons']")).to_have_count(0)

    page.goto("/en/teleskopi/")
    full = page.get_by_test_id("photo-credit")
    expect(full).to_have_count(1)
    expect(full).to_contain_text("Photo: ADRB")
    expect(full.locator("a[href='https://adrb.org/o-nama/']")).to_have_count(1)
    expect(full.locator("a[href*='creativecommons']")).to_have_count(0)


@pytest.mark.parametrize(
    "path",
    [ABOUT, TELESCOPES, BLOG, EVENTS, "/sr/", "/sr/nebo/"],
    ids=["about", "telescopes", "blog", "events", "home", "sky"],
)
def test_pages_with_photos_contact_only_their_own_host(page, photo_world, base_url, path):
    own = urlparse(base_url).netloc
    foreign: list[str] = []

    def record(request) -> None:
        parts = urlparse(request.url)
        if parts.scheme in ("http", "https") and parts.netloc != own:
            foreign.append(request.url)

    page.on("request", record)
    page.goto(path)
    page.wait_for_load_state("networkidle")

    assert foreign == []


@pytest.mark.parametrize("slug_kind", ["post", "event"])
def test_detail_pages_contact_only_their_own_host(page, photo_world, base_url, slug_kind):
    own = urlparse(base_url).netloc
    foreign: list[str] = []
    page.on(
        "request",
        lambda r: (
            foreign.append(r.url)
            if urlparse(r.url).scheme in ("http", "https") and urlparse(r.url).netloc != own
            else None
        ),
    )
    if slug_kind == "post":
        page.goto(f"{BLOG}{photo_world.post_slug}/")
    else:
        page.goto(f"{EVENTS}{photo_world.event_slug}/")
    page.wait_for_load_state("networkidle")

    assert foreign == []
