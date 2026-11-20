import re

import pytest
from django.urls import reverse
from django.utils import translation

pytestmark = [pytest.mark.views, pytest.mark.django_db]

LANGS = ["sr", "sr-latn", "en"]
TESTIDS = [
    "site-header",
    "site-footer",
    "language-switcher",
    "lang-sr",
    "lang-sr-latn",
    "lang-en",
    "theme-toggle",
    "home-hero",
]


def _visible_text(html: str) -> str:
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", html)
    return re.sub(r"(?s)<[^>]+>", " ", html)


@pytest.mark.parametrize(
    ("lang", "expected"),
    [("sr", "/sr/"), ("sr-latn", "/sr-latn/"), ("en", "/en/")],
)
def test_home_reverse_per_language_returns_prefixed_path(lang, expected):
    with translation.override(lang):
        assert reverse("home") == expected


@pytest.mark.parametrize("lang", LANGS)
def test_home_language_page_returns_200(client, lang):
    assert client.get(f"/{lang}/").status_code == 200


def test_home_sr_shows_society_name_in_cyrillic(client):
    assert "Руђер Бошковић" in client.get("/sr/").content.decode()


def test_home_sr_latn_shows_society_name_in_latin(client):
    html = client.get("/sr-latn/").content.decode()
    assert "Ruđer Bošković" in html
    assert "Руђер" not in html


def test_home_en_shows_english_society_name(client):
    html = client.get("/en/").content.decode()
    assert "Ruđer Bošković" in html
    assert "Astronomical Society" in html


def test_home_sr_latn_visible_text_has_no_cyrillic(client):
    text = _visible_text(client.get("/sr-latn/").content.decode())
    assert re.findall(r"[Ѐ-ӿ]+", text) == []


@pytest.mark.parametrize("testid", TESTIDS)
def test_home_sr_testid_present(client, testid):
    assert f'data-testid="{testid}"' in client.get("/sr/").content.decode()


@pytest.mark.parametrize("lang", LANGS)
def test_home_html_lang_attribute_matches_language(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    assert re.search(rf'<html[^>]*\blang="{lang}"', html)


@pytest.mark.parametrize("lang", LANGS)
def test_home_hreflang_alternates_for_all_languages(client, lang):
    html = client.get(f"/{lang}/").content.decode()
    for code in LANGS:
        match = re.search(rf'<link[^>]*rel="alternate"[^>]*hreflang="{code}"[^>]*>', html)
        assert match, f"missing hreflang={code} on /{lang}/"
        assert f"/{code}/" in match.group(0)


def test_context_processor_language_urls_map_same_path(rf):
    from apps.core.context_processors import site

    with translation.override("sr"):
        ctx = site(rf.get("/sr/"))
    urls = {item["code"]: item for item in ctx["language_urls"]}
    assert list(urls) == ["sr", "sr-latn", "en"]
    assert urls["sr"]["url"] == "/sr/"
    assert urls["sr-latn"]["url"] == "/sr-latn/"
    assert urls["en"]["url"] == "/en/"
    assert [c for c, i in urls.items() if i["is_current"]] == ["sr"]
    assert ctx["site_settings"].phone == "011 303-2133"


def test_root_without_accept_language_redirects_to_sr(client):
    r = client.get("/")
    assert r.status_code == 302
    assert r["Location"] == "/sr/"


def test_root_with_english_accept_language_redirects_to_en(client):
    r = client.get("/", headers={"accept-language": "en"})
    assert r.status_code == 302
    assert r["Location"] == "/en/"


def test_health_database_up_returns_ok(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": True}


def test_admin_anonymous_redirects_to_login(client):
    r = client.get("/admin/")
    assert r.status_code == 302
    assert "login" in r["Location"]


def test_root_with_sr_latn_accept_language_redirects_to_sr_latn(client):
    r = client.get("/", headers={"accept-language": "sr-Latn"})
    assert r.status_code == 302
    assert r["Location"] == "/sr-latn/"


def test_health_degraded_when_database_check_fails(client, monkeypatch):
    monkeypatch.setattr("apps.core.views.database_is_available", lambda: False)
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "database": False}


def test_health_with_sr_latn_accept_language_untouched(client):
    r = client.get("/health", headers={"accept-language": "sr-Latn"})
    assert r.json() == {"status": "ok", "database": True}


CHANGE_URL = "/admin/core/sitesettings/1/change/"


def test_admin_cyrillic_language_shows_project_cyrillic_label(admin_client):
    admin_client.cookies["django_language"] = "sr"
    html = admin_client.get(CHANGE_URL).content.decode()
    assert "Подешавања сајта" in html


def test_admin_sr_cookie_with_sr_latn_accept_language_stays_cyrillic(admin_client):
    # Admin has no /sr-latn/ prefix, so the middleware must not transliterate it:
    # this would fail if the project label were turned into "Podešavanja sajta".
    admin_client.cookies["django_language"] = "sr"
    html = admin_client.get(CHANGE_URL, headers={"accept-language": "sr-Latn"}).content.decode()
    assert "Подешавања сајта" in html
    assert "Podešavanja sajta" not in html


@pytest.mark.parametrize("lang", LANGS)
def test_home_site_jsonld_is_valid_organization_json(client, lang):
    import json

    html = client.get(f"/{lang}/").content.decode()
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m, "no JSON-LD on home page"
    data = json.loads(m.group(1))
    assert data["@type"] == "Organization"
    if lang == "sr-latn":
        assert "Ruđer Bošković" in data["name"]
        assert not re.search(r"[\u0400-\u04FF]", m.group(1))


def test_home_footer_shows_address_phone_email_from_site_settings(client):
    html = client.get("/sr/").content.decode()
    footer = html[html.index('data-testid="site-footer"') :]
    assert "Горњи град 16, Калемегдан, Београд" in footer
    assert "011 303-2133" in footer
    assert "adrb@adrb.org" in footer
    assert 'href="tel:+381113032133"' in footer


def test_home_footer_changed_site_settings_updates_footer(client):
    from apps.core.models import SiteSettings

    s = SiteSettings.load()
    s.phone = "011 111-2222"
    s.email = "new@adrb.org"
    s.address_sr = "Нова адреса 1"
    s.save()
    footer = client.get("/sr/").content.decode()
    assert "011 111-2222" in footer
    assert "new@adrb.org" in footer
    assert "Нова адреса 1" in footer
    assert "011 303-2133" not in footer


def test_site_settings_phone_href_strips_formatting_and_adds_country_code():
    from apps.core.models import SiteSettings

    assert SiteSettings.load().phone_href == "tel:+381113032133"
