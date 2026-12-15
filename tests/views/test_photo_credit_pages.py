"""Authorship line under every photo (demo content spec 6.2; AC-4 .. AC-7).

Selectors are `data-testid` values of spec section 7. Time is frozen in summer (events and posts
use their own dates); the media storage is a fresh in-memory one.
"""

from __future__ import annotations

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from tests.blog_factories import make_post
from tests.html_helpers import Node, parse
from tests.observation_factories import make_observation, make_photo
from tests.society_factories import image_bytes, make_person, make_telescope

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now", "isolated_media"),
]

SOURCE = "https://commons.wikimedia.org/wiki/File:X.jpg"
CC_SA = "https://creativecommons.org/licenses/by-sa/4.0/"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
ADRB_PAGE = "https://adrb.org/teleskopi/zeiss/"


def photo(name: str = "pic.png", size: tuple[int, int] = (10, 8)) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, image_bytes("PNG", size), content_type="image/png")


def page(client, path: str) -> Node:
    response = client.get(path)
    assert response.status_code == 200, f"{path}: {response.status_code}"
    return parse(response.content.decode())


def links(node: Node) -> dict[str, Node]:
    """Links inside a node by their text."""
    return {a.text: a for a in node.find_all(tag="a")}


def commons_person(**kwargs):
    defaults = {
        "photo": photo(),
        "photo_credit": "Jane Doe",
        "photo_license": "cc-by-sa-4.0",
        "photo_source_url": SOURCE,
    }
    return make_person(**{**defaults, **kwargs})


# --- AC-4: a Commons photo of a founder ---------------------------------------------------------


def test_about_page_founder_photo_has_author_license_link_and_source_link(client):
    commons_person()
    card = page(client, "/sr/o-drustvu/").one("person-card")
    credit = card.one("photo-credit")
    assert credit.get("data-license") == "cc-by-sa-4.0"
    assert credit.text.startswith("Фото: Jane Doe")
    by_text = links(credit)
    assert by_text["CC BY-SA 4.0"].get("href") == CC_SA
    assert by_text["CC BY-SA 4.0"].get("rel") == "license"
    assert by_text["извор"].get("href") == SOURCE


def test_about_page_founder_photo_credit_in_english(client):
    commons_person()
    credit = page(client, "/en/o-drustvu/").one("person-card").one("photo-credit")
    assert credit.text.startswith("Photo: Jane Doe")
    assert links(credit)["CC BY-SA 4.0"].get("href") == CC_SA
    assert links(credit)["source"].get("href") == SOURCE


def test_about_page_founder_photo_credit_in_serbian_latin_has_no_cyrillic(client):
    commons_person()
    credit = page(client, "/sr-latn/o-drustvu/").one("person-card").one("photo-credit")
    assert credit.text.startswith("Foto: Jane Doe")
    assert "izvor" in links(credit)


def test_about_page_credit_follows_the_photo_inside_the_same_card(client):
    commons_person()
    card = page(client, "/sr/o-drustvu/").one("person-card")
    order = [
        "img" if n.tag == "img" else "credit"
        for n in card.descendants()
        if n.tag == "img" or n.get("data-testid") == "photo-credit"
    ]
    assert order == ["img", "credit"]


def test_about_page_own_photo_without_license_shows_only_the_author(client):
    make_person(photo=photo(), photo_credit="Marko Marković")
    credit = page(client, "/sr/o-drustvu/").one("person-card").one("photo-credit")
    assert credit.text == "Фото: Marko Marković"
    assert credit.find_all(tag="a") == []
    assert credit.get("data-license") in (None, "", "none")


def test_about_page_public_domain_shows_the_label_without_a_license_link(client):
    make_person(photo=photo(), photo_credit="Unknown", photo_license="pd", photo_source_url=SOURCE)
    credit = page(client, "/en/o-drustvu/").one("person-card").one("photo-credit")
    assert credit.get("data-license") == "pd"
    assert list(links(credit)) == ["source"]
    assert "Public domain" in credit.text


def test_about_page_person_without_photo_has_no_credit_line(client):
    make_person(photo_credit="Stale author left from an earlier photo")
    root = page(client, "/sr/o-drustvu/")
    assert root.find_all("photo-credit") == []


# --- AC-5: presidents (people-roll) -------------------------------------------------------------


def test_presidents_roll_shows_the_portrait_with_size_and_credit(client):
    president = commons_person(name_sr="Председник", name_en="President", role="president")
    roll = page(client, "/sr/o-drustvu/").one("people-roll")
    card = roll.find_all("person-card")[0]
    image = card.one("person-photo")
    assert image.tag == "img"
    assert (image.get("width"), image.get("height")) == ("64", "80")
    assert image.get("src") == president.photo.url
    assert card.one("photo-credit").text.startswith("Фото: Jane Doe")


def test_presidents_roll_without_photo_has_neither_portrait_nor_credit(client):
    make_person(name_sr="Председник", name_en="President", role="president")
    card = page(client, "/sr/o-drustvu/").one("people-roll").find_all("person-card")[0]
    assert card.find_all("person-photo") == []
    assert card.find_all("photo-credit") == []


def test_presidents_roll_mixes_cards_with_and_without_photos(client):
    commons_person(name_sr="Први", name_en="First", role="president", order=1)
    make_person(name_sr="Други", name_en="Second", role="president", order=2)
    cards = page(client, "/sr/o-drustvu/").one("people-roll").find_all("person-card")
    assert [len(c.find_all("person-photo")) for c in cards] == [1, 0]
    assert [len(c.find_all("photo-credit")) for c in cards] == [1, 0]


# --- AC-6: telescopes, blog list, post ----------------------------------------------------------


def test_telescopes_page_shows_the_credit_under_the_photo(client):
    make_telescope(
        photo=photo(),
        photo_credit="Ana Anić",
        photo_license="cc-by-4.0",
        photo_source_url=SOURCE,
    )
    card = page(client, "/sr/teleskopi/").one("telescope-card")
    credit = card.one("photo-credit")
    assert credit.text.startswith("Фото: Ana Anić")
    assert links(credit)["CC BY 4.0"].get("href") == CC_BY
    assert links(credit)["извор"].get("href") == SOURCE


def test_telescope_without_photo_has_no_credit(client):
    make_telescope()
    assert page(client, "/sr/teleskopi/").find_all("photo-credit") == []


def cover_post(**kwargs):
    defaults = {
        "cover": photo("cover.png", (16, 9)),
        "cover_alt_sr": "Обележје",
        "cover_alt_en": "Cover",
        "cover_credit": "Jane Doe",
        "cover_license": "cc-by-sa-4.0",
        "cover_source_url": SOURCE,
    }
    return make_post(**{**defaults, **kwargs})


def test_blog_list_card_has_the_short_credit_without_the_source_link(client):
    cover_post()
    card = page(client, "/sr/blog/").one("post-card")
    credit = card.one("photo-credit")
    assert credit.text.startswith("Фото: Jane Doe")
    assert links(credit)["CC BY-SA 4.0"].get("href") == CC_SA
    assert "извор" not in links(credit)
    assert SOURCE not in [a.get("href") for a in credit.find_all(tag="a")]


def test_blog_list_card_without_cover_has_no_credit(client):
    make_post()
    assert page(client, "/sr/blog/").find_all("photo-credit") == []


def test_blog_post_page_has_the_full_credit_with_the_source_link(client):
    post = cover_post()
    figure = page(client, f"/sr/blog/{post.slug}/").one("post-cover")
    credit = figure.one("photo-credit")
    assert credit.text.startswith("Фото: Jane Doe")
    assert links(credit)["извор"].get("href") == SOURCE
    assert links(credit)["CC BY-SA 4.0"].get("href") == CC_SA


def test_blog_post_page_every_cover_credit_follows_its_own_post(client):
    first = cover_post(title_sr="Прва", title_en="First", cover_credit="First Author")
    second = cover_post(title_sr="Друга", title_en="Second", cover_credit="Second Author")
    assert (
        page(client, f"/sr/blog/{first.slug}/")
        .one("photo-credit")
        .text.startswith("Фото: First Author")
    )
    assert (
        page(client, f"/sr/blog/{second.slug}/")
        .one("photo-credit")
        .text.startswith("Фото: Second Author")
    )


def test_observation_photo_with_a_license_links_the_license_in_its_credit(client):
    post = make_observation(slug="zapis")
    make_photo(
        post,
        credit_sr="Ана Анић",
        license="cc-by-4.0",
        source_url=SOURCE,
    )
    credit = (
        page(client, "/sr/blog/zapis/").one("observation-photo").one("observation-photo-credit")
    )
    assert credit.text.startswith("Фото: Ана Анић")
    assert links(credit)["CC BY 4.0"].get("href") == CC_BY


def test_observation_photo_without_a_license_keeps_the_plain_credit(client):
    make_photo(make_observation(slug="zapis"), credit_sr="Бора")
    credit = page(client, "/sr/blog/zapis/").one("observation-photo-credit")
    assert credit.text == "Фото: Бора"
    assert credit.find_all(tag="a") == []


# --- AC-7: the society's own photos -------------------------------------------------------------


def test_adrb_license_shows_the_society_and_links_its_page_but_not_creative_commons(client):
    make_telescope(
        photo=photo(), photo_credit="АДРБ", photo_license="adrb", photo_source_url=ADRB_PAGE
    )
    credit = page(client, "/sr/teleskopi/").one("telescope-card").one("photo-credit")
    assert credit.get("data-license") == "adrb"
    assert credit.text.startswith("Фото: АДРБ")
    hrefs = [a.get("href") for a in credit.find_all(tag="a")]
    assert ADRB_PAGE in hrefs
    assert not any("creativecommons.org" in (h or "") for h in hrefs)


def test_adrb_license_on_an_observation_photo_keeps_the_photo_by_wording(client):
    post = make_observation(slug="zapis")
    make_photo(post, credit_sr="АДРБ", credit_en="ADRB", license="adrb", source_url=ADRB_PAGE)
    for lang, text, source in [
        ("en", "Photo by ADRB · source", "source"),
        ("sr", "Фото: АДРБ · извор", "извор"),
    ]:
        credit = page(client, f"/{lang}/blog/zapis/").one("observation-photo-credit")
        assert credit.text == text
        assert credit.get("data-license") in (None, "adrb")
        assert {a.text: a.get("href") for a in credit.find_all(tag="a")} == {source: ADRB_PAGE}


def test_http_source_is_never_rendered_as_a_link(client):
    """Defence in depth: a bad value that bypassed `clean()` (e.g. a bulk update) is not shown."""
    from apps.society.models import Telescope

    telescope = make_telescope(photo=photo(), photo_credit="Jane")
    Telescope.objects.filter(pk=telescope.pk).update(photo_source_url="http://evil.example/x")
    credit = page(client, "/sr/teleskopi/").one("telescope-card").one("photo-credit")
    assert "evil.example" not in str([a.get("href") for a in credit.find_all(tag="a")])
