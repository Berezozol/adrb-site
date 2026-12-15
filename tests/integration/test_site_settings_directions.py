"""`SiteSettings.directions` ("How to get there"): migration 0006 and the admin form
(critique fixes, stage E2, AC-35).
"""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection
from django.urls import reverse

from apps.core.models import SiteSettings

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

DIRECTIONS_COLUMNS = {"directions", "directions_sr", "directions_en"}


def sitesettings_columns() -> set[str]:
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(
            cursor, SiteSettings._meta.db_table
        )
    return {column.name for column in description}


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migration_0006_adds_the_three_columns_and_is_reversible():
    assert sitesettings_columns() >= DIRECTIONS_COLUMNS
    try:
        call_command("migrate", "core", "0005", verbosity=0)
        assert DIRECTIONS_COLUMNS.isdisjoint(sitesettings_columns())
        call_command("migrate", "core", "0006", verbosity=0)
        assert sitesettings_columns() >= DIRECTIONS_COLUMNS
    finally:
        call_command("migrate", verbosity=0)  # back to the latest state for the next test


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_migration_0006_keeps_the_settings_record_and_makes_the_new_field_empty():
    try:
        call_command("migrate", "core", "0005", verbosity=0)
        call_command("migrate", "core", "0006", verbosity=0)
        with connection.cursor() as cursor:
            cursor.execute("SELECT phone, directions_sr, directions_en FROM core_sitesettings")
            ((phone, directions_sr, directions_en),) = cursor.fetchall()
        assert phone == "011 303-2133"
        assert not directions_sr
        assert not directions_en
    finally:
        call_command("migrate", verbosity=0)


def test_directions_is_optional_and_translatable():
    field = SiteSettings._meta.get_field("directions")
    assert field.blank is True
    assert {f.name for f in SiteSettings._meta.get_fields()} >= DIRECTIONS_COLUMNS


def test_admin_form_has_a_field_per_language(admin_client):
    html = admin_client.get(reverse("admin:core_sitesettings_change", args=[1])).content.decode()
    assert 'name="directions_sr"' in html
    assert 'name="directions_en"' in html


def test_admin_directions_sit_in_the_contacts_group_right_after_the_address(admin_client):
    response = admin_client.get(reverse("admin:core_sitesettings_change", args=[1]))
    groups = [options["fields"] for _title, options in response.context["adminform"].fieldsets]
    (contacts,) = [fields for fields in groups if "address_sr" in fields]
    assert contacts.index("directions_sr") == contacts.index("address_en") + 1
    assert contacts.index("directions_en") == contacts.index("directions_sr") + 1


def test_admin_saves_directions_in_both_languages(admin_client):
    url = reverse("admin:core_sitesettings_change", args=[1])
    before = SiteSettings.load()
    form = admin_client.get(url).context["adminform"].form
    data = {
        name: ("" if form.initial.get(name) is None else form.initial[name]) for name in form.fields
    }
    data.update(
        {
            "society_name_sr": "Друштво",
            "directions_sr": "Аутобус 31.",
            "directions_en": "Take bus 31.",
        }
    )
    response = admin_client.post(url, data)
    assert response.status_code == 302, getattr(response, "context", None)
    settings = SiteSettings.load()
    assert (settings.directions_sr, settings.directions_en) == ("Аутобус 31.", "Take bus 31.")
    assert (settings.phone, settings.email) == (before.phone, before.email)
    assert settings.address_sr == before.address_sr
    assert settings.phone and settings.email and settings.address_sr


@pytest.mark.parametrize(
    ("text", "expected"), [("", False), ("   \n ", False), (" Аутобус 31 ", True)]
)
def test_has_directions_ignores_blank_text(text, expected):
    settings = SiteSettings.load()
    settings.directions_sr = text
    settings.save()
    from django.utils import translation

    with translation.override("sr"):
        assert SiteSettings.load().has_directions is expected
