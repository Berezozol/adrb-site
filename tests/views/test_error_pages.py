"""Branded error pages (critique fixes, stage E3: AC-55, AC-56).

`404.html` extends the site layout (header, footer, three ways out); `500.html` is standalone:
no header, footer, site settings, URL reversing or database access, because at a server error
the database may be down. DEBUG is off, as in production.
"""

from __future__ import annotations

import pytest
from django.test import RequestFactory
from django.utils import translation
from django.views.defaults import server_error

from tests.html_helpers import CYRILLIC, Node, classes, parse

pytestmark = [pytest.mark.views, pytest.mark.django_db]

MISSING = "/{lang}/nema-takve-stranice/"
LANGS = ["sr", "sr-latn", "en"]

H1_404 = {
    "sr": "Страница није пронађена",
    "sr-latn": "Stranica nije pronađena",
    "en": "Page not found",
}
TEXT_404 = {
    "sr": "Адреса је можда промењена или страница више не постоји.",
    "sr-latn": "Adresa je možda promenjena ili stranica više ne postoji.",
    "en": "The address may have changed or the page no longer exists.",
}
LINKS_404 = {
    "sr": ("Почетна", "Догађаји", "Прогноза за посматрање"),
    "sr-latn": ("Početna", "Događaji", "Prognoza za posmatranje"),
    "en": ("Home", "Events", "Observing forecast"),
}
H1_500 = {"sr": "Грешка на сајту", "en": "Something went wrong on the site"}
TEXT_500 = {
    "sr": "Покушајте поново за неколико минута.",
    "en": "Please try again in a few minutes.",
}
HOME_500 = {"sr": "Почетна", "en": "Home"}


@pytest.fixture(autouse=True)
def production_like(settings):
    settings.DEBUG = False


def not_found(client, lang: str) -> tuple[Node, str]:
    response = client.get(MISSING.format(lang=lang))
    assert response.status_code == 404
    html = response.content.decode()
    return parse(html), html


# --- AC-55: 404 -------------------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_not_found_page_has_the_title_text_and_three_ways_out(client, lang):
    root, _html = not_found(client, lang)
    page = root.one("page-404")
    assert page.tag == "div"
    assert [h.text for h in page.find_all(tag="h1")] == [H1_404[lang]]
    assert TEXT_404[lang] in [p.text for p in page.find_all(tag="p")]
    links = [page.one(t) for t in ("not-found-home", "not-found-events", "not-found-forecast")]
    assert [link.text for link in links] == list(LINKS_404[lang])
    assert [link.get("href") for link in links] == [
        f"/{lang}/",
        f"/{lang}/dogadjaji/",
        f"/{lang}/prognoza/",
    ]


@pytest.mark.parametrize("lang", LANGS)
def test_not_found_page_keeps_the_site_header_and_footer(client, lang):
    root, _html = not_found(client, lang)
    header = root.one("site-header")
    assert header.one("nav-forecast").get("href") == f"/{lang}/prognoza/"
    assert root.one("site-footer") is not None


def test_not_found_page_keeps_the_language_of_the_address(client):
    _root, html = not_found(client, "en")
    assert 'lang="en"' in html
    _root, html = not_found(client, "sr-latn")
    assert 'lang="sr-latn"' in html


def test_not_found_page_in_latin_has_no_cyrillic_text(client):
    root, _html = not_found(client, "sr-latn")
    assert CYRILLIC.findall(root.one("page-404").text) == []


def test_not_found_page_has_exactly_one_h1_and_its_title_names_the_error(client):
    root, html = not_found(client, "sr")
    assert len(root.find_all(tag="h1")) == 1
    assert "Страница није пронађена" in html.split("<title>")[1].split("</title>")[0]


def test_not_found_page_has_no_traceback_or_debug_details_and_escapes_a_hostile_path(client):
    response = client.get("/sr/<script>alert(1)</script>/")
    assert response.status_code == 404
    html = response.content.decode()
    assert "<script>alert(1)" not in html  # the path may appear in head links, but escaped
    assert "Traceback" not in html and "Request URL" not in html
    assert "Using the URLconf" not in html
    main = parse(html).find_all(tag="main")[0]
    assert "alert(1)" not in main.text
    assert "script" not in main.text.lower()


def test_not_found_lead_is_the_lead_paragraph_of_the_page_head(client):
    root, _html = not_found(client, "sr")
    page = root.one("page-404")
    (lead,) = [n for n in page.descendants() if "lead" in classes(n)]
    assert lead.text == TEXT_404["sr"]


# --- AC-56: 500 ------------------------------------------------------------------------------


def render_500(lang: str) -> tuple[int, Node, str]:
    request = RequestFactory().get("/anything/")
    with translation.override(lang):
        response = server_error(request)
    html = response.content.decode()
    return response.status_code, parse(html), html


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_server_error_page_has_the_title_text_and_a_link_home(lang):
    status, root, _html = render_500(lang)
    assert status == 500
    page = root.one("page-500")
    assert page.tag == "main"
    assert [h.text for h in page.find_all(tag="h1")] == [H1_500[lang]]
    assert TEXT_500[lang] in [p.text for p in page.find_all(tag="p")]
    home = [a for a in page.find_all(tag="a") if a.get("href") == "/"]
    assert [a.text for a in home] == [HOME_500[lang]]


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_server_error_page_language_attribute_follows_the_active_language(lang):
    _status, _root, html = render_500(lang)
    assert f'<html lang="{lang}"' in html


def test_server_error_page_makes_no_database_queries(django_assert_num_queries):
    with django_assert_num_queries(0):
        render_500("sr")
        render_500("en")


def test_server_error_page_is_standalone_without_header_footer_or_site_settings():
    _status, root, html = render_500("sr")
    assert root.find_all("site-header") == []
    assert root.find_all("site-footer") == []
    assert root.find_all("language-switcher") == []
    assert root.find_all(tag="header") == [] and root.find_all(tag="footer") == []
    assert "Traceback" not in html


def test_server_error_page_loads_the_stylesheet_and_no_external_resources():
    _status, root, html = render_500("en")
    sheets = [n for n in root.find_all(tag="link") if n.get("rel") == "stylesheet"]
    assert len(sheets) == 1
    assert (sheets[0].get("href") or "").endswith(".css")
    assert not (sheets[0].get("href") or "").startswith(("http:", "https:", "//"))
    assert "http://" not in html and "https://" not in html
