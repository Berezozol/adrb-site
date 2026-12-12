"""The head of public pages after the audit-P2 refinement: no htmx, an icon (AC-A10, AC-A11).

htmx is loaded only by a template that includes `components/_htmx.html` into `head_scripts`;
today none does. The site icon is `static/img/favicon.svg`, and the old `/favicon.ico` asks of
browsers and crawlers are answered with a permanent redirect to it, never with a 404.
"""

from __future__ import annotations

import json
import re

import pytest
from django.conf import settings
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string

from tests.html_helpers import link_tags, parse
from tests.mars_factories import make_m1

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("no_site_url", "isolated_media", "forecast_mock", "freeze_mars_now"),
]

PAGES = [
    "/sr/",
    "/sr-latn/",
    "/en/",
    "/sr/mars/",
    "/en/mars/",
    "/sr/o-drustvu/",
    "/sr/prognoza/",
    "/sr/dogadjaji/",
    "/sr/kontakt/",
]


def _static_file(href: str) -> str | None:
    """Resolve a `/static/...` address (also a hashed one) to a file the finders know."""
    relative = re.sub(r"^/static/", "", href)
    found = finders.find(relative)
    return found if isinstance(found, str) else None


# --- AC-A10: htmx is not loaded where it is not used -------------------------------------------


@pytest.mark.parametrize("path", PAGES)
def test_public_page_has_no_htmx_script_and_no_htmx_config_meta(client, path):
    make_m1()
    response = client.get(path)
    assert response.status_code == 200
    root = parse(response.content.decode())

    scripts = [n.get("src") or "" for n in root.find_all(tag="script")]
    assert not [src for src in scripts if "htmx" in src.lower()]
    assert [n for n in root.find_all(tag="meta") if n.get("name") == "htmx-config"] == []
    assert "htmx.min.js" not in response.content.decode()


def test_htmx_file_still_exists_in_the_static_files():
    found = finders.find("vendor/htmx.min.js")
    assert isinstance(found, str)
    with open(found, "rb") as handle:
        assert handle.read(2000)


def test_htmx_partial_keeps_the_hardening_of_the_old_head_and_loads_the_script_deferred():
    html = render_to_string("components/_htmx.html")
    root = parse(html)

    (meta,) = [n for n in root.find_all(tag="meta") if n.get("name") == "htmx-config"]
    config = json.loads(meta.get("content") or "")
    assert config["includeIndicatorStyles"] is False
    assert config["allowEval"] is False
    assert config["allowScriptTags"] is False
    (script,) = root.find_all(tag="script")
    assert (script.get("src") or "").endswith("vendor/htmx.min.js")
    assert re.search(r"<script\b[^>]*\sdefer\b", html)
    assert (script.get("src") or "").startswith("/static/")


# --- AC-A11: the icon --------------------------------------------------------------------------


@pytest.mark.parametrize("path", PAGES)
def test_public_page_links_an_svg_icon_that_exists(client, path):
    make_m1()
    root = parse(client.get(path).content.decode())

    icons = [n for n in link_tags(root, "icon") if n.get("type") == "image/svg+xml"]
    assert len(icons) == 1
    href = icons[0].get("href") or ""
    assert href.startswith("/static/")
    assert "img/favicon" in href
    assert href.endswith(".svg")
    assert _static_file(href), f"the icon {href} is not a file in static/"


def test_icon_file_is_a_dome_svg_with_the_light_and_the_dark_colours():
    path = finders.find("img/favicon.svg")
    assert isinstance(path, str)
    with open(path, encoding="utf-8") as handle:
        svg = handle.read()
    lowered = svg.lower()

    assert svg.lstrip().startswith("<svg")
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg
    assert "#1e4d3b" in lowered  # --pri: the dome stroke
    assert "#fbf4e6" in lowered  # --bg: the round background
    assert "prefers-color-scheme" in lowered
    assert "dark" in lowered
    assert "<script" not in lowered
    assert "http://" not in lowered.replace("http://www.w3.org/2000/svg", "")
    assert "https://" not in lowered
    assert "href=" not in lowered
    assert "xlink:href" not in lowered


@pytest.mark.parametrize("method", ["get", "head"])
def test_favicon_ico_redirects_permanently_to_the_unhashed_static_svg(client, method):
    response = getattr(client, method)("/favicon.ico")

    assert response.status_code == 301
    # not the (possibly manifest-hashed) href of the head: a 301 is cached for a long time
    assert response["Location"] == settings.STATIC_URL + "img/favicon.svg"


def test_favicon_ico_is_not_sent_to_a_language_prefix(client):
    response = client.get("/favicon.ico")

    assert response.status_code == 301
    assert not response["Location"].startswith(("/sr/", "/en/", "/sr-latn/"))
    assert response["Location"].endswith("img/favicon.svg")


def test_favicon_redirect_target_is_a_file_that_exists(client):
    target = client.get("/favicon.ico")["Location"]
    assert _static_file(target)
