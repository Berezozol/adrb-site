"""Text review R5: rendered public pages read cleanly on every language
(docs/proposals/2026-12-15-texts-fonts.md, AC-5 and AC-6).

AC-5: on `/sr-latn/` and `/en/` there is no Cyrillic in the visible text or in the
alt/title/aria-label/content/placeholder attributes (the language switcher links, marked with
`hreflang`, are the only allowed Cyrillic: "Ћир").
AC-6: on `/sr/` no long English source string that has a Serbian translation is left untranslated.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from io import StringIO
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.conf import settings
from django.core.management import call_command

from tests.html_helpers import Node, parse
from tests.unit.test_r5_texts import LOCALE, PLACEHOLDER_RE, _entries

pytestmark = [pytest.mark.views, pytest.mark.django_db, pytest.mark.usefixtures("no_site_url")]

NOW = datetime(2026, 12, 2, 12, 0, tzinfo=ZoneInfo("Europe/Belgrade"))
DEMO = settings.BASE_DIR / "content" / "demo"
CYRILLIC = re.compile(r"[Ѐ-ӿ]+")
TEXT_ATTRS = ("alt", "title", "aria-label", "content", "placeholder")
MIN_LEN = 12

STATIC_PATHS = [
    "",
    "blog/",
    "blog/posmatranja/",
    "cene/",
    "dogadjaji/",
    "dogadjaji/arhiva/",
    "kontakt/",
    "mars/",
    "nebo/",
    "o-drustvu/",
    "prognoza/",
    "raspored/",
    "teleskopi/",
]


def _first_slug(file: str, model: str) -> str:
    objects = json.loads((DEMO / file).read_text(encoding="utf-8"))
    return next(o["fields"]["slug"] for o in objects if o["model"] == model)


def _paths() -> list[str]:
    return [
        *STATIC_PATHS,
        f"blog/{_first_slug('blog.json', 'blog.post')}/",
        f"dogadjaji/{_first_slug('events.json', 'events.event')}/",
    ]


@pytest.fixture
def demo_site():
    with time_machine.travel(NOW, tick=False):
        call_command("load_content", stdout=StringIO())
        call_command("load_content", "--demo", stdout=StringIO())
        yield


def _render(client, lang: str, path: str) -> Node:
    response = client.get(f"/{lang}/{path}")
    assert response.status_code == 200, f"/{lang}/{path}: {response.status_code}"
    return parse(response.content.decode())


def _strip_language_switcher(root: Node) -> None:
    """Remove the links that point to another language version (they carry `hreflang`)."""
    for node in list(root.descendants()):
        if node.get("hreflang") is not None and node.tag == "a" and node.parent is not None:
            node.parent.children.remove(node)


def _cyrillic_in(root: Node) -> list[str]:
    _strip_language_switcher(root)
    found = [f"text: {m}" for m in CYRILLIC.findall(root.text)]
    for node in root.descendants():
        if node.tag in ("script", "style"):
            continue
        for attr in TEXT_ATTRS:
            value = node.get(attr) or ""
            found += [
                f"<{node.tag} {attr}>: {m} in {value[:60]!r}" for m in CYRILLIC.findall(value)
            ]
    return found


@pytest.mark.parametrize("lang", ["sr-latn", "en"])
@pytest.mark.usefixtures("demo_site")
@pytest.mark.parametrize("path", _paths(), ids=lambda p: p or "home")
def test_page_has_no_cyrillic_outside_the_language_switcher(client, lang, path):
    assert _cyrillic_in(_render(client, lang, path)) == []


# --- AC-6 ---------------------------------------------------------------------------------------


def _untranslated_candidates() -> list[tuple[str, str]]:
    """(msgid fragment, translation): English fragments >= 12 chars that sr translates."""
    result = []
    for entry in _entries("sr"):
        translation = entry.msgstr.get(0, "").strip()
        if not translation or translation == entry.msgid or "<" in entry.msgid:
            continue
        for fragment in PLACEHOLDER_RE.split(entry.msgid):
            fragment = re.sub(r"\s+", " ", fragment).strip()
            if len(fragment) >= MIN_LEN and not CYRILLIC.search(fragment):
                result.append((fragment, translation))
    return result


def test_untranslated_candidates_are_found():
    assert len(_untranslated_candidates()) > 100
    assert LOCALE.is_dir()


@pytest.mark.usefixtures("demo_site")
@pytest.mark.parametrize("path", _paths(), ids=lambda p: p or "home")
def test_sr_page_has_no_english_source_string_that_sr_translates(client, path):
    root = _render(client, "sr", path)
    text = root.text
    # English-only words inside Serbian text would show up as these exact source strings.
    leaked = sorted({frag for frag, _ in _untranslated_candidates() if frag in text})
    assert leaked == []


def test_cyrillic_detector_flags_text_and_attributes_but_not_the_language_switcher():
    root = parse(
        '<p title="Нешто">Hello Свет</p><img alt="ok"><a hreflang="sr" lang="sr">Ћир</a>'
        '<meta name="description" content="Опис">'
    )
    assert _cyrillic_in(root) == [
        "text: Свет",
        "<p title>: Нешто in 'Нешто'",
        "<meta content>: Опис in 'Опис'",
    ]
