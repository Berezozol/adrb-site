"""Unfold interface strings on the Serbian and English admin pages (spec unfold, AC-5, 6.5).

Expectations are only the strings the spec fixes explicitly; for the rest the test checks that no
English msgid of `UNFOLD_STRINGS` is left on a Serbian page.
"""

from __future__ import annotations

import re

import pytest
from django.urls import reverse

from apps.core.admin_strings import UNFOLD_STRINGS
from apps.society.models import Person
from tests.admin_helpers import visible_strings
from tests.events_factories import make_event
from tests.html_helpers import find_by_id, parse
from tests.society_factories import make_person

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("freeze_events_now"),
]

EN = {"HTTP_ACCEPT_LANGUAGE": "en"}
SR: dict[str, str] = {}

CHOOSE_FILE = {"sr": "Изаберите датотеку за отпремање", "en": "Choose file to upload"}
PLACEHOLDERS = {"sr": ("Датум", "Време"), "en": ("Date", "Time")}
LANGUAGES = [("sr", SR), ("en", EN)]


def _strings(response) -> list[str]:
    return list(visible_strings(parse(response.content.decode())))


# --- the file chooser and the date/time placeholders -------------------------------------------


@pytest.mark.parametrize(("lang", "headers"), LANGUAGES, ids=["sr", "en"])
def test_person_add_form_file_chooser_text_is_in_the_page_language(admin_client, lang, headers):
    strings = _strings(admin_client.get(reverse("admin:society_person_add"), **headers))
    assert CHOOSE_FILE[lang] in strings
    other = "en" if lang == "sr" else "sr"
    assert CHOOSE_FILE[other] not in strings


@pytest.mark.parametrize(("lang", "headers"), LANGUAGES, ids=["sr", "en"])
def test_event_add_form_date_and_time_placeholders_are_in_the_page_language(
    admin_client, lang, headers
):
    root = parse(admin_client.get(reverse("admin:events_event_add"), **headers).content.decode())
    date_ph, time_ph = PLACEHOLDERS[lang]
    assert find_by_id(root, "id_starts_at_0").get("placeholder") == date_ph
    assert find_by_id(root, "id_starts_at_1").get("placeholder") == time_ph
    assert find_by_id(root, "id_ends_at_0").get("placeholder") == date_ph
    assert find_by_id(root, "id_ends_at_1").get("placeholder") == time_ph


# --- no English msgid of the Unfold marker module is left on a Serbian page --------------------

PLACEHOLDER_FORMAT = re.compile(r"%\(\w+\)s")


def _msgid_matcher(msgid: str) -> re.Pattern[str]:
    parts = PLACEHOLDER_FORMAT.split(msgid)
    return re.compile(".+".join(re.escape(p) for p in parts))


def _english_leftovers(strings: list[str]) -> list[str]:
    """Msgids of UNFOLD_STRINGS that appear verbatim as a text or attribute on the page."""
    left = []
    for msgid in UNFOLD_STRINGS:
        matcher = _msgid_matcher(" ".join(msgid.split()))
        if any(matcher.fullmatch(s) for s in strings):
            left.append(msgid)
    return left


def _page(name: str, admin_client, client):
    person = Person.objects.first()
    match name:
        case "login":
            return client.get("/admin/login/")
        case "index":
            return admin_client.get("/admin/")
        case "person_changelist":
            return admin_client.get(reverse("admin:society_person_changelist"))
        case "person_add":
            return admin_client.get(reverse("admin:society_person_add"))
        case "person_change":
            return admin_client.get(reverse("admin:society_person_change", args=[person.pk]))
        case "event_add":
            return admin_client.get(reverse("admin:events_event_add"))
        case "user_add":
            return admin_client.get(reverse("admin:auth_user_add"))
        case "person_delete":
            return admin_client.get(reverse("admin:society_person_delete", args=[person.pk]))
        case "logout":
            return admin_client.post("/admin/logout/")
    raise AssertionError(name)


PAGES = [
    "login",
    "index",
    "person_changelist",
    "person_add",
    "person_change",
    "event_add",
    "user_add",
    "person_delete",
    "logout",
]


@pytest.fixture
def seeded():
    make_person(name_sr="Руђер")
    make_event()


@pytest.mark.parametrize("name", PAGES)
def test_serbian_admin_page_has_no_english_unfold_string_left(admin_client, client, seeded, name):
    response = _page(name, admin_client, client)
    assert response.status_code == 200
    assert _english_leftovers(_strings(response)) == []


def test_serbian_changelist_boolean_column_says_yes_and_no_in_serbian(admin_client, seeded):
    from django.core.files.base import ContentFile

    from tests.society_factories import image_bytes

    with_photo = make_person(name_sr="Са сликом")
    with_photo.photo.save("x.png", ContentFile(image_bytes("PNG")), save=True)
    strings = _strings(admin_client.get(reverse("admin:society_person_changelist")))
    assert "Да" in strings
    assert "Не" in strings
    assert "True" not in strings
    assert "False" not in strings


def test_admin_login_page_in_serbian_has_no_english_welcome_or_return_link(client):
    strings = _strings(client.get("/admin/login/"))
    assert not any(s.startswith("Welcome back to") for s in strings)
    assert "Return to site" not in strings


def test_admin_login_page_in_english_keeps_unfold_texts(client):
    strings = _strings(client.get("/admin/login/", **EN))
    assert any(s.startswith("Welcome back to") for s in strings)


# --- positive checks: the translated text (from the catalog) is really shown -------------------


def _sr(msgid: str) -> str:
    from django.utils.translation import gettext, override

    with override("sr"):
        text = gettext(msgid)
    assert text != msgid, f"{msgid!r} is not translated"
    return text


def _shown(strings: list[str], msgid: str) -> bool:
    matcher = _msgid_matcher(" ".join(_sr(msgid).split()))
    return any(matcher.fullmatch(s) for s in strings)


@pytest.mark.parametrize(
    ("page", "msgid"),
    [
        ("person_changelist", "Filters"),
        ("person_changelist", "Type to search"),
        ("login", "Return to site"),
        (
            "person_delete",
            'Are you sure you want to delete the %(object_name)s "%(escaped_object)s"? '
            "All of the following related items will be deleted:",
        ),
        ("logout", "You have been successfully logged out from the administration"),
        (
            "user_add",
            "After you've created a user, you’ll be able to edit more user options.",
        ),
    ],
    ids=[
        "filters",
        "type-to-search",
        "return-to-site",
        "delete-confirmation",
        "logged-out",
        "user",
    ],
)
def test_serbian_admin_page_shows_the_catalog_translation_of_unfold_string(
    admin_client, client, seeded, page, msgid
):
    response = _page(page, admin_client, client)
    assert response.status_code == 200
    assert _shown(_strings(response), msgid), f"{_sr(msgid)!r} is not on the page {page}"
