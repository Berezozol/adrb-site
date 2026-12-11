"""SEO of all pages: head tags, JSON-LD, sitemap.xml, robots.txt, Latin script
(spec stage-3, 6.5; AC-28 .. AC-33). Time is frozen at NOW = 2026-11-20 12:00 Belgrade.
"""

import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import pytest

from apps.blog.models import Post
from apps.core.models import SiteSettings
from apps.events.models import Event
from tests.blog_factories import make_post, make_tag
from tests.events_factories import (
    NOW,
    REFERENCE_SLUG,
    attach_cover,
    bg,
    make_event,
    make_reference_event,
)
from tests.html_helpers import (
    CYRILLIC,
    Node,
    jsonld_blocks,
    jsonld_of_type,
    link_tags,
    meta_content,
    page_title,
    parse,
)

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "no_site_url"),
]

LANGS = ["sr", "sr-latn", "en"]
ORIGIN = "http://testserver"
SITEMAP_NS = {
    "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "x": "http://www.w3.org/1999/xhtml",
}
SOCIETY_SLUGS = ["raspored", "cene", "teleskopi", "o-drustvu", "kontakt"]


def fetch(client, path: str, status: int = 200):
    response = client.get(path)
    assert response.status_code == status, f"{path}: {response.status_code}"
    return response


def page(client, path: str) -> Node:
    return parse(fetch(client, path).content.decode())


# --- pages under test -------------------------------------------------------------------------
# (id, path template, expected English title start, og:type)

POST_SLUG = "clanak-o-marsu"
TAG_SLUG = "mars"
CANCELLED_SLUG = "otkazano-predavanje"

PAGES = [
    ("home", "/{lang}/", None, "website"),
    ("schedule", "/{lang}/raspored/", "Schedule", "website"),
    ("prices", "/{lang}/cene/", "Prices", "website"),
    ("telescopes", "/{lang}/teleskopi/", "Telescopes", "website"),
    ("about", "/{lang}/o-drustvu/", "About the society", "website"),
    ("contact", "/{lang}/kontakt/", "Contact", "website"),
    ("forecast", "/{lang}/prognoza/", "Observing forecast", "website"),
    ("sky", "/{lang}/nebo/", "Sky over Belgrade tonight", "website"),
    ("mars", "/{lang}/mars/", "Mars today", "website"),
    ("events", "/{lang}/dogadjaji/", "Events", "website"),
    ("archive", "/{lang}/dogadjaji/arhiva/", "Past events", "website"),
    ("event", "/{lang}/dogadjaji/" + REFERENCE_SLUG + "/", "Lecture: Mars", "website"),
    ("event-cancelled", "/{lang}/dogadjaji/" + CANCELLED_SLUG + "/", "Cancelled", "website"),
    ("blog", "/{lang}/blog/", "Blog", "website"),
    ("tag", "/{lang}/blog/tag/" + TAG_SLUG + "/", "Tag: Mars", "website"),
    ("post", "/{lang}/blog/" + POST_SLUG + "/", "Article about Mars", "article"),
]
PAGE_IDS = [p[0] for p in PAGES]


@pytest.fixture
def site_data():
    """One of everything: upcoming and cancelled and past events, visible post with a tag."""
    make_reference_event()
    make_event(
        slug=CANCELLED_SLUG,
        title_sr="Отказано предавање",
        title_en="Cancelled",
        summary_sr="Одложено због кише",
        summary_en="Postponed because of rain",
        status="cancelled",
        starts_at=bg(2026, 12, 2, 19),
        ends_at=bg(2026, 12, 2, 21),
    )
    make_event(
        title_sr="Прошло предавање", starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21)
    )
    tag = make_tag(name_sr="Марс", name_en="Mars", slug=TAG_SLUG)
    make_post(
        slug=POST_SLUG,
        title_sr="Чланак о Марсу",
        title_en="Article about Mars",
        excerpt_sr="Кратак опис",
        excerpt_en="Short anons",
        tags=[tag],
    )


# --- AC-28: <head> ----------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize(("name", "template", "title", "og_type"), PAGES, ids=PAGE_IDS)
def test_head_has_title_description_canonical_og_hreflang_and_rss(
    client, site_data, lang, name, template, title, og_type
):
    path = template.format(lang=lang)
    html = fetch(client, path).content.decode()
    root = parse(html)

    full_title = page_title(html)
    if name != "home":
        assert " — " in full_title
    if title and lang == "en":
        assert full_title.startswith(f"{title} — ")
    if name == "event":
        assert full_title.startswith(
            {"sr": "Предавање: Марс", "sr-latn": "Predavanje: Mars", "en": "Lecture: Mars"}[lang]
        )
    if name in {"events", "blog"} and lang == "sr":
        assert full_title.startswith({"events": "Догађаји", "blog": "Блог"}[name] + " — ")

    descriptions = meta_content(root, "description")
    assert len(descriptions) == 1
    assert descriptions[0].strip()

    canonical = [n.get("href") for n in link_tags(root, "canonical")]
    assert canonical == [ORIGIN + path]
    assert meta_content(root, "og:url") == [ORIGIN + path]
    assert meta_content(root, "og:type") == [og_type]
    assert meta_content(root, "og:image") == []

    alternates = {
        n.get("hreflang"): n.get("href") for n in link_tags(root, "alternate") if n.get("hreflang")
    }
    assert alternates == {
        "sr": ORIGIN + template.format(lang="sr"),
        "sr-latn": ORIGIN + template.format(lang="sr-latn"),
        "en": ORIGIN + template.format(lang="en"),
        "x-default": ORIGIN + template.format(lang="sr"),
    }

    feeds = [n for n in link_tags(root, "alternate") if n.get("type") == "application/rss+xml"]
    assert len(feeds) == 1
    assert urlsplit(feeds[0].get("href") or "").path == f"/{lang}/blog/rss.xml"


@pytest.mark.parametrize("lang", LANGS)
def test_tag_page_title_follows_the_tag_name_in_the_language(client, site_data, lang):
    path = f"/{lang}/blog/tag/{TAG_SLUG}/"
    title = page_title(fetch(client, path).content.decode())
    expected = {"sr": "Марс", "sr-latn": "Mars", "en": "Mars"}[lang]
    assert expected in title.split(" — ")[0]


def test_head_pages_have_distinct_descriptions_for_event_and_post(client, site_data):
    event = meta_content(page(client, f"/en/dogadjaji/{REFERENCE_SLUG}/"), "description")
    post = meta_content(page(client, f"/en/blog/{POST_SLUG}/"), "description")
    assert event == ["Public lecture"]
    assert post == ["Short anons"]


def test_head_description_of_event_without_summary_is_description_text_cut_to_160(client):
    make_reference_event(summary_sr="", summary_en="", description_sr=f"<p>{'а' * 300}</p>")
    (description,) = meta_content(page(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/"), "description")
    assert description == "а" * 159 + "…"


def test_head_description_of_post_without_excerpt_is_body_text_cut_to_160(client):
    make_post(slug="clanak", excerpt_sr="", body_sr=f"<p>{'б' * 300}</p>")
    (description,) = meta_content(page(client, "/sr/blog/clanak/"), "description")
    assert description == "б" * 159 + "…"


@pytest.mark.parametrize(
    ("path", "canonical"),
    [
        ("/sr/dogadjaji/?type=lecture", "/sr/dogadjaji/"),
        ("/sr/dogadjaji/?page=1", "/sr/dogadjaji/"),
        ("/sr/dogadjaji/arhiva/?type=lecture&page=2", "/sr/dogadjaji/arhiva/?page=2"),
        ("/sr/blog/?page=2", "/sr/blog/?page=2"),
        ("/sr/blog/?utm_source=x", "/sr/blog/"),
    ],
    ids=[
        "type-dropped",
        "page-one-dropped",
        "type-dropped-page-kept",
        "page-two",
        "tracking-dropped",
    ],
)
def test_canonical_and_hreflang_keep_only_page_two_and_above_from_the_query(
    client, path, canonical
):
    for n in range(1, 22):
        make_event(starts_at=NOW - timedelta(days=n, hours=3), ends_at=NOW - timedelta(days=n))
    for n in range(1, 12):
        make_post(published_at=NOW - timedelta(days=n))
    root = page(client, path)
    assert [n.get("href") for n in link_tags(root, "canonical")] == [ORIGIN + canonical]
    assert meta_content(root, "og:url") == [ORIGIN + canonical]
    alternates = {
        n.get("hreflang"): n.get("href") for n in link_tags(root, "alternate") if n.get("hreflang")
    }
    assert alternates["en"] == ORIGIN + canonical.replace("/sr/", "/en/")
    assert alternates["sr-latn"] == ORIGIN + canonical.replace("/sr/", "/sr-latn/")
    assert alternates["x-default"] == ORIGIN + canonical


def test_og_image_of_event_and_post_with_cover_is_an_absolute_media_address(client):
    event = make_reference_event()
    name = attach_cover(event, (10, 8))
    root = page(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/")
    assert meta_content(root, "og:image") == [f"{ORIGIN}/media/{name}"]
    assert meta_content(root, "og:image:width") == ["10"]
    assert meta_content(root, "og:image:height") == ["8"]
    post = make_post(slug="clanak")
    post_name = attach_cover(post, (12, 9))
    root = page(client, "/sr/blog/clanak/")
    assert meta_content(root, "og:image") == [f"{ORIGIN}/media/{post_name}"]
    assert meta_content(root, "og:type") == ["article"]


def test_og_image_alt_and_article_tag_are_not_output(client, site_data):
    root = page(client, f"/sr/blog/{POST_SLUG}/")
    assert meta_content(root, "og:image:alt") == []
    assert meta_content(root, "article:tag") == []


def test_site_url_setting_replaces_the_request_origin_in_all_absolute_addresses(
    client, site_data, settings
):
    settings.SITE_URL = "https://adrb.example"
    html = fetch(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/").content.decode()
    root = parse(html)
    path = f"/sr/dogadjaji/{REFERENCE_SLUG}/"
    assert [n.get("href") for n in link_tags(root, "canonical")] == ["https://adrb.example" + path]
    assert meta_content(root, "og:url") == ["https://adrb.example" + path]
    hrefs = [
        n.get("href")
        for n in link_tags(root, "alternate")
        if n.get("type") != "application/rss+xml"
    ]
    assert hrefs
    assert all((h or "").startswith("https://adrb.example/") for h in hrefs)
    (event,) = jsonld_of_type(root, "Event")
    assert event["url"] == "https://adrb.example" + path


# --- AC-29: JSON-LD of an event ---------------------------------------------------------------


def event_ld(client, lang="sr", slug=REFERENCE_SLUG) -> dict:
    root = page(client, f"/{lang}/dogadjaji/{slug}/")
    (data,) = jsonld_of_type(root, "Event")
    return data


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_event_jsonld_has_all_required_fields(client, lang):
    make_reference_event()
    data = event_ld(client, lang)
    site = SiteSettings.load()
    assert data["@context"] == "https://schema.org"
    assert data["name"] == {"sr": "Предавање: Марс", "en": "Lecture: Mars"}[lang]
    assert data["startDate"] == "2027-03-28T19:00:00+02:00"
    assert data["endDate"] == "2027-03-28T21:00:00+02:00"
    assert data["eventStatus"] == "https://schema.org/EventScheduled"
    assert data["eventAttendanceMode"] == "https://schema.org/OfflineEventAttendanceMode"
    assert data["description"] == {"sr": "Јавно предавање", "en": "Public lecture"}[lang]
    place = {"sr": "Опсерваторија, Калемегдан", "en": "Observatory, Kalemegdan"}[lang]
    assert data["location"] == {"@type": "Place", "name": place, "address": place}
    assert data["organizer"]["@type"] == "Organization"
    assert data["organizer"]["name"] == (
        site.society_name_sr if lang == "sr" else site.society_name_en
    )
    assert data["organizer"]["url"] in {ORIGIN + "/", f"{ORIGIN}/{lang}/"}
    assert data["url"] == f"{ORIGIN}/{lang}/dogadjaji/{REFERENCE_SLUG}/"
    assert "image" not in data


def test_event_jsonld_offers_of_a_paid_event(client):
    make_reference_event()
    offers = event_ld(client)["offers"]
    offers = offers[0] if isinstance(offers, list) else offers
    assert offers["price"] == "200"
    assert offers["priceCurrency"] == "RSD"
    assert not event_ld(client).get("isAccessibleForFree")


def test_event_jsonld_without_price_has_no_offers(client):
    make_reference_event(price_rsd=None)
    data = event_ld(client)
    assert "offers" not in data
    assert "isAccessibleForFree" not in data


def test_event_jsonld_of_an_observation_does_not_take_the_price_from_the_price_list(client):
    from tests.society_factories import make_price

    make_price(category="observatory", price_rsd=400)
    make_event(slug="posmatranje", kind="observation", price_rsd=None)
    data = event_ld(client, slug="posmatranje")
    assert "offers" not in data
    assert "isAccessibleForFree" not in data


def test_event_jsonld_free_event_is_marked_accessible_for_free(client):
    make_reference_event(price_rsd=0)
    assert event_ld(client)["isAccessibleForFree"] is True


def test_event_jsonld_cancelled_event_has_cancelled_status(client):
    make_reference_event(status="cancelled")
    assert event_ld(client)["eventStatus"] == "https://schema.org/EventCancelled"


def test_event_jsonld_image_is_the_absolute_cover_address(client):
    event = make_reference_event()
    name = attach_cover(event)
    image = event_ld(client)["image"]
    image = image[0] if isinstance(image, list) else image
    assert image == f"{ORIGIN}/media/{name}"


def test_event_jsonld_is_the_only_event_block_next_to_the_organization_block(client):
    make_reference_event()
    root = page(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/")
    kinds = sorted(json.loads(raw)["@type"] for raw in jsonld_blocks(root))
    assert kinds == ["Event", "Organization"]


def test_event_jsonld_title_with_closing_script_tag_cannot_break_out_of_the_block(client):
    title = "Предавање</script><script>alert(1)</script>"
    make_reference_event(title_sr=title)
    html = fetch(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/").content.decode()
    assert "</script><script>alert(1)" not in html
    (data,) = jsonld_of_type(parse(html), "Event")
    assert data["name"] == title


def test_event_jsonld_serbian_latin_is_valid_json_without_cyrillic(client):
    make_reference_event()
    root = page(client, f"/sr-latn/dogadjaji/{REFERENCE_SLUG}/")
    raws = jsonld_blocks(root)
    assert raws
    for raw in raws:
        json.loads(raw)
        assert CYRILLIC.findall(raw) == []
    (data,) = jsonld_of_type(root, "Event")
    assert data["name"] == "Predavanje: Mars"
    assert data["location"]["name"] == "Opservatorija, Kalemegdan"


# --- AC-30: JSON-LD of a post -----------------------------------------------------------------


def post_ld(client, lang="sr", slug="clanak") -> dict:
    root = page(client, f"/{lang}/blog/{slug}/")
    (data,) = jsonld_of_type(root, ["NewsArticle", "BlogPosting"])
    return data


@pytest.mark.parametrize(
    ("kind", "ld_type"), [("news", "NewsArticle"), ("blog", "BlogPosting")], ids=["news", "blog"]
)
def test_post_jsonld_type_follows_the_kind(client, kind, ld_type):
    make_post(slug="clanak", kind=kind)
    assert post_ld(client)["@type"] == ld_type


def test_post_jsonld_has_all_required_fields(client):
    post = make_post(
        slug="clanak",
        title_sr="Чланак о Марсу",
        excerpt_sr="Кратак опис",
        author_name_sr="Марко Марковић",
        published_at=NOW,
    )
    data = post_ld(client)
    assert data["@context"] == "https://schema.org"
    assert data["headline"] == "Чланак о Марсу"
    assert data["description"] == "Кратак опис"
    assert data["datePublished"] == "2026-11-20T12:00:00+01:00"
    assert datetime.fromisoformat(data["dateModified"]) == post.updated_at
    assert data["author"] == {"@type": "Person", "name": "Марко Марковић"}
    assert data["publisher"]["@type"] == "Organization"
    assert data["publisher"]["name"]
    assert data["inLanguage"] == "sr-Cyrl"
    assert data["url"] == f"{ORIGIN}/sr/blog/clanak/"
    assert data["mainEntityOfPage"] == data["url"]
    assert "image" not in data


def test_post_jsonld_published_in_summer_has_summer_offset(client):
    make_post(slug="clanak", published_at=datetime(2026, 7, 1, 10, 0, tzinfo=UTC))
    assert post_ld(client)["datePublished"] == "2026-07-01T12:00:00+02:00"


def test_post_jsonld_without_author_name_uses_the_organization(client):
    make_post(slug="clanak", author_name_sr="", author_name_en="")
    author = post_ld(client)["author"]
    assert author["@type"] == "Organization"
    assert author["name"]


@pytest.mark.parametrize(
    ("lang", "in_language"), [("sr", "sr-Cyrl"), ("sr-latn", "sr-Latn"), ("en", "en")]
)
def test_post_jsonld_in_language_follows_the_url(client, lang, in_language):
    make_post(slug="clanak")
    assert post_ld(client, lang)["inLanguage"] == in_language


def test_post_jsonld_image_is_the_absolute_cover_address(client):
    post = make_post(slug="clanak")
    name = attach_cover(post)
    image = post_ld(client)["image"]
    image = image[0] if isinstance(image, list) else image
    assert image == f"{ORIGIN}/media/{name}"


def test_post_jsonld_serbian_latin_is_valid_json_without_cyrillic(client):
    make_post(slug="clanak", title_sr="Чланак о Марсу", author_name_sr="Марко Марковић")
    root = page(client, "/sr-latn/blog/clanak/")
    for raw in jsonld_blocks(root):
        json.loads(raw)
        assert CYRILLIC.findall(raw) == []
    (data,) = jsonld_of_type(root, ["NewsArticle", "BlogPosting"])
    assert data["headline"] == "Članak o Marsu"
    assert data["author"]["name"] == "Marko Marković"


def test_post_jsonld_title_with_closing_script_tag_cannot_break_out_of_the_block(client):
    title = "Наслов</script><script>alert(1)</script>"
    make_post(slug="clanak", title_sr=title)
    html = fetch(client, "/sr/blog/clanak/").content.decode()
    assert "</script><script>alert(1)" not in html
    (data,) = jsonld_of_type(parse(html), ["NewsArticle", "BlogPosting"])
    assert data["headline"] == title


# --- AC-31: sitemap.xml -----------------------------------------------------------------------


@pytest.fixture
def sitemap_data():
    visible_event = make_reference_event()
    cancelled = make_event(
        slug=CANCELLED_SLUG,
        status="cancelled",
        starts_at=bg(2026, 12, 2, 19),
        ends_at=bg(2026, 12, 2, 21),
    )
    make_event(slug="nacrt-dogadjaja", status="draft")
    visible_post = make_post(slug="vidljiva-vest")
    make_post(slug="buduca-vest", published_at=NOW + timedelta(days=1))
    make_post(slug="nacrt-vesti", status="draft")
    make_post(slug="tagovana", tags=[make_tag(slug="mars")])
    stamp = datetime(2026, 5, 4, 12, 0, tzinfo=UTC)
    Event.objects.filter(pk__in=[visible_event.pk, cancelled.pk]).update(updated_at=stamp)
    Post.objects.filter(pk=visible_post.pk).update(updated_at=stamp)
    return {"stamp": "2026-05-04"}


def read_sitemap(client) -> dict[str, dict]:
    response = fetch(client, "/sitemap.xml")
    assert "xml" in response["Content-Type"]
    root = ET.fromstring(response.content)  # noqa: S314
    entries: dict[str, dict] = {}
    for url in root.findall("s:url", SITEMAP_NS):
        loc = (url.findtext("s:loc", namespaces=SITEMAP_NS) or "").strip()
        alternates = {
            link.get("hreflang"): link.get("href")
            for link in url.findall("x:link", SITEMAP_NS)
            if link.get("rel") == "alternate"
        }
        entries[loc] = {
            "lastmod": url.findtext("s:lastmod", namespaces=SITEMAP_NS),
            "alts": alternates,
        }
    return entries


def expected_paths() -> list[str]:
    static = [
        "",
        *[f"{s}/" for s in SOCIETY_SLUGS],
        "prognoza/",
        "nebo/",
        "mars/",
        "dogadjaji/",
        "dogadjaji/arhiva/",
        "blog/",
        "blog/posmatranja/",
    ]
    dynamic = [
        f"dogadjaji/{REFERENCE_SLUG}/",
        f"dogadjaji/{CANCELLED_SLUG}/",
        "blog/vidljiva-vest/",
        "blog/tagovana/",
    ]
    return static + dynamic


def test_sitemap_lists_every_public_page_in_every_language(client, sitemap_data):
    entries = read_sitemap(client)
    wanted = {f"{ORIGIN}/{lang}/{path}" for lang in LANGS for path in expected_paths()}
    assert wanted <= set(entries)


def test_sitemap_has_no_drafts_future_posts_tags_or_other_pages(client, sitemap_data):
    locs = set(read_sitemap(client))
    expected = {f"{ORIGIN}/{lang}/{path}" for lang in LANGS for path in expected_paths()}
    assert locs == expected
    assert not any("nacrt" in loc or "buduca" in loc for loc in locs)
    assert not any("/blog/tag/" in loc for loc in locs)
    assert not any("page=" in loc for loc in locs)


def test_sitemap_every_url_has_alternates_for_three_languages_and_x_default(client, sitemap_data):
    for loc, entry in read_sitemap(client).items():
        lang = urlsplit(loc).path.split("/")[1]
        rest = urlsplit(loc).path.removeprefix(f"/{lang}/")
        assert entry["alts"] == {
            "sr": f"{ORIGIN}/sr/{rest}",
            "sr-latn": f"{ORIGIN}/sr-latn/{rest}",
            "en": f"{ORIGIN}/en/{rest}",
            "x-default": f"{ORIGIN}/sr/{rest}",
        }, loc


def test_sitemap_lastmod_of_events_and_posts_is_the_date_of_updated_at(client, sitemap_data):
    entries = read_sitemap(client)
    for lang in LANGS:
        for path in (
            f"dogadjaji/{REFERENCE_SLUG}/",
            f"dogadjaji/{CANCELLED_SLUG}/",
            "blog/vidljiva-vest/",
        ):
            assert entries[f"{ORIGIN}/{lang}/{path}"]["lastmod"] == sitemap_data["stamp"], path


def test_sitemap_lists_the_mars_page_in_three_languages(client):
    locs = set(read_sitemap(client))
    assert {f"{ORIGIN}/{lang}/mars/" for lang in LANGS} <= locs


def test_sitemap_with_site_url_starts_every_address_with_that_origin(
    client, sitemap_data, settings
):
    settings.SITE_URL = "https://adrb.example"
    entries = read_sitemap(client)
    assert entries
    for loc, entry in entries.items():
        assert loc.startswith("https://adrb.example/"), loc
        assert all(h.startswith("https://adrb.example/") for h in entry["alts"].values()), loc


def test_sitemap_without_content_still_lists_static_pages(client):
    locs = set(read_sitemap(client))
    assert f"{ORIGIN}/sr/dogadjaji/" in locs
    assert f"{ORIGIN}/en/blog/" in locs
    assert not any(
        "/dogadjaji/" in loc and not loc.endswith(("/dogadjaji/", "/arhiva/")) for loc in locs
    )


# --- AC-32: robots.txt ------------------------------------------------------------------------


def test_robots_default_disallows_everything(client):
    response = fetch(client, "/robots.txt")
    assert response["Content-Type"].startswith("text/plain")
    assert response.content.decode() == "User-agent: *\nDisallow: /\n"


def test_robots_indexing_flag_is_off_by_default(settings):
    assert settings.SITE_ALLOW_INDEXING is False


def test_robots_explicitly_disabled_disallows_everything(client, settings):
    settings.SITE_ALLOW_INDEXING = False
    assert fetch(client, "/robots.txt").content.decode() == "User-agent: *\nDisallow: /\n"


def test_robots_indexing_allowed_hides_only_admin_and_points_to_sitemap(client, settings):
    settings.SITE_ALLOW_INDEXING = True
    response = fetch(client, "/robots.txt")
    assert response["Content-Type"].startswith("text/plain")
    assert response.content.decode() == (
        "User-agent: *\nDisallow: /admin/\nSitemap: http://testserver/sitemap.xml\n"
    )


def test_robots_sitemap_line_follows_site_url(client, settings):
    settings.SITE_ALLOW_INDEXING = True
    settings.SITE_URL = "https://adrb.example"
    assert (
        fetch(client, "/robots.txt")
        .content.decode()
        .endswith("Sitemap: https://adrb.example/sitemap.xml\n")
    )


# --- helpers of apps.core.seo -----------------------------------------------------------------


def test_absolute_url_without_site_url_uses_the_request_origin(rf):
    from apps.core.seo import absolute_url

    assert absolute_url(rf.get("/sr/"), "/sr/dogadjaji/") == "http://testserver/sr/dogadjaji/"


def test_absolute_url_with_site_url_uses_the_configured_origin(rf, settings):
    from apps.core.seo import absolute_url

    settings.SITE_URL = "https://adrb.example"
    assert absolute_url(rf.get("/sr/"), "/sr/dogadjaji/") == "https://adrb.example/sr/dogadjaji/"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/sr/dogadjaji/", "/sr/dogadjaji/"),
        ("/sr/dogadjaji/?type=lecture", "/sr/dogadjaji/"),
        ("/sr/dogadjaji/arhiva/?page=1", "/sr/dogadjaji/arhiva/"),
        ("/sr/dogadjaji/arhiva/?page=2", "/sr/dogadjaji/arhiva/?page=2"),
        ("/sr/dogadjaji/arhiva/?type=lecture&page=3", "/sr/dogadjaji/arhiva/?page=3"),
        ("/sr/blog/?page=abc", "/sr/blog/"),
        ("/sr/blog/?page=0", "/sr/blog/"),
    ],
    ids=["plain", "type", "page-one", "page-two", "type-and-page", "page-text", "page-zero"],
)
def test_canonical_path_keeps_only_page_two_and_above(rf, url, expected):
    from apps.core.seo import canonical_path

    assert canonical_path(rf.get(url)) == expected


# --- AC-33: Latin script on all new pages -----------------------------------------------------


@pytest.fixture
def cyrillic_data():
    event = make_reference_event(
        cover_alt_sr="Плакат предавања",
        price_note_sr="чланови бесплатно",
        description_sr="<p>Предавање о <strong>Марсу</strong> и његовим месецима</p>",
        registration_url="https://example.org/prijava",
    )
    attach_cover(event)
    make_event(
        slug=CANCELLED_SLUG,
        title_sr="Отказано посматрање",
        status="cancelled",
        location_sr="Планетаријум, Калемегдан",
        starts_at=bg(2026, 12, 2, 19),
        ends_at=bg(2026, 12, 2, 21),
    )
    make_event(
        title_sr="Прошло предавање", starts_at=bg(2026, 11, 1, 19), ends_at=bg(2026, 11, 1, 21)
    )
    tag = make_tag(name_sr="Црвена планета", slug=TAG_SLUG)
    post = make_post(
        slug=POST_SLUG,
        title_sr="Чланак о Марсу",
        excerpt_sr="Кратак опис ђачког огледа",
        body_sr="<h2>Наслов</h2><p>Текст о <em>Марсу</em></p>",
        author_name_sr="Марко Марковић",
        cover_alt_sr="Слика Марса",
        tags=[tag],
    )
    attach_cover(post)


LATIN_PAGES = [
    "/sr-latn/",
    "/sr-latn/mars/",
    "/sr-latn/dogadjaji/",
    "/sr-latn/dogadjaji/arhiva/",
    f"/sr-latn/dogadjaji/{REFERENCE_SLUG}/",
    f"/sr-latn/dogadjaji/{CANCELLED_SLUG}/",
    "/sr-latn/blog/",
    f"/sr-latn/blog/tag/{TAG_SLUG}/",
    f"/sr-latn/blog/{POST_SLUG}/",
]


def cyrillic_leaks(root: Node) -> list[str]:
    leaks = list(CYRILLIC.findall(root.text))
    for node in root.descendants():
        for attribute in ("title", "alt", "aria-label"):
            leaks += CYRILLIC.findall(node.get(attribute) or "")
    for raw in jsonld_blocks(root):
        leaks += CYRILLIC.findall(raw)
    for key in ("description", "og:title", "og:description", "og:site_name"):
        for content in meta_content(root, key):
            leaks += CYRILLIC.findall(content)
    return leaks


@pytest.mark.parametrize("path", LATIN_PAGES, ids=lambda p: p.removeprefix("/sr-latn") or "/")
def test_serbian_latin_page_has_no_cyrillic_in_text_attributes_meta_and_jsonld(
    client, cyrillic_data, path
):
    assert cyrillic_leaks(page(client, path)) == []


def test_serbian_latin_event_card_shows_the_transliterated_texts(client, cyrillic_data):
    root = page(client, f"/sr-latn/dogadjaji/{REFERENCE_SLUG}/")
    assert root.find_all(tag="h1")[0].text == "Predavanje: Mars"
    assert root.one("event-location").text == "Opservatorija, Kalemegdan"
    assert root.one("event-when").text == "Nedelja, 28. mart 2027, 19:00–21:00"
    assert "članovi besplatno" in root.one("event-price").text
    assert "Marsu" in root.one("event-description").text
    img = root.one("event-cover")
    img = img if img.tag == "img" else img.find_all(tag="img")[0]
    assert img.get("alt") == "Plakat predavanja"


def test_serbian_latin_post_page_shows_the_transliterated_texts(client, cyrillic_data):
    root = page(client, f"/sr-latn/blog/{POST_SLUG}/")
    assert root.find_all(tag="h1")[0].text == "Članak o Marsu"
    assert "Marko Marković" in root.one("post-meta").text
    assert [n.text for n in root.one("post-tags").find_all("tag-link")] == ["Crvena planeta"]
    assert "Tekst o" in root.one("post-body").text


# --- SITE_URL in the RSS link and an open question about empty descriptions -------------------


def test_head_rss_link_follows_site_url(client, settings):
    settings.SITE_URL = "https://adrb.example"
    root = page(client, "/sr/blog/")
    feeds = [n for n in link_tags(root, "alternate") if n.get("type") == "application/rss+xml"]
    assert [n.get("href") for n in feeds] == ["https://adrb.example/sr/blog/rss.xml"]


# --- Descriptions fall back to the list page ---------------------------------------------------


LIST_DESCRIPTION_EN = (
    "Lectures, courses, public observing and meetings of the Astronomical Society "
    "“Rudjer Bošković”."
)


def test_head_description_of_event_without_any_text_is_the_events_list_description(client):
    make_reference_event(summary_sr="", summary_en="", description_sr="", description_en="")
    (en,) = meta_content(page(client, f"/en/dogadjaji/{REFERENCE_SLUG}/"), "description")
    (list_en,) = meta_content(page(client, "/en/dogadjaji/"), "description")
    assert en == list_en == LIST_DESCRIPTION_EN
    (sr,) = meta_content(page(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/"), "description")
    assert sr.strip()
    assert sr != LIST_DESCRIPTION_EN
    assert CYRILLIC.search(sr)
    assert "Lectures" not in sr


def test_head_description_of_post_without_any_text_is_the_blog_description(client):
    make_post(slug="prazan", excerpt_sr="", excerpt_en="", body_sr="<p></p>", body_en="")
    (post,) = meta_content(page(client, "/en/blog/prazan/"), "description")
    (blog,) = meta_content(page(client, "/en/blog/"), "description")
    assert post == blog
    assert post.strip()


def test_event_jsonld_with_unsafe_registration_url_has_no_javascript_url(client):
    event = make_reference_event(registration_url="https://example.org/prijava")
    Event.objects.filter(pk=event.pk).update(registration_url="javascript:alert(document.domain)")
    html = fetch(client, f"/sr/dogadjaji/{REFERENCE_SLUG}/").content.decode()
    assert "javascript:" not in html
    (data,) = jsonld_of_type(parse(html), "Event")
    offers = data.get("offers") or {}
    offers = offers[0] if isinstance(offers, list) else offers
    assert offers.get("url", "").startswith("http")


# --- Stage 6: the sky page (AC-31) ------------------------------------------------------------

SKY_DESCRIPTION_EN = (
    "What can be seen tonight from the observatory in Belgrade: the Moon and its phase, the "
    "planets with their height and direction, and twilight times."
)


def test_sky_page_description_in_english_is_the_text_of_the_specification(client):
    descriptions = meta_content(page(client, "/en/nebo/"), "description")
    assert descriptions == [SKY_DESCRIPTION_EN]


@pytest.mark.parametrize("lang", ["sr", "sr-latn"])
def test_sky_page_description_in_serbian_is_translated_and_not_empty(client, lang):
    (text,) = meta_content(page(client, f"/{lang}/nebo/"), "description")
    assert text and text != SKY_DESCRIPTION_EN
    assert bool(CYRILLIC.search(text)) is (lang == "sr")


@pytest.mark.parametrize("lang", LANGS)
def test_sky_page_canonical_ignores_the_date_parameter(client, lang):
    root = page(client, f"/{lang}/nebo/?datum=2026-12-10")
    (canonical,) = [n.get("href") for n in link_tags(root, "canonical")]
    assert canonical == f"{ORIGIN}/{lang}/nebo/"


def test_sky_page_alternates_do_not_carry_the_date_parameter(client):
    root = page(client, "/sr/nebo/?datum=2026-12-10")
    hrefs = [n.get("href") for n in link_tags(root, "alternate") if n.get("hreflang")]
    assert hrefs
    assert not any("datum" in h for h in hrefs)


def test_sitemap_lists_the_sky_page_in_three_languages_with_alternates(client):
    entries = read_sitemap(client)
    for lang in LANGS:
        loc = f"{ORIGIN}/{lang}/nebo/"
        assert loc in entries
        assert entries[loc]["alts"] == {
            "sr": f"{ORIGIN}/sr/nebo/",
            "sr-latn": f"{ORIGIN}/sr-latn/nebo/",
            "en": f"{ORIGIN}/en/nebo/",
            "x-default": f"{ORIGIN}/sr/nebo/",
        }
    assert not any("datum" in loc for loc in entries)
