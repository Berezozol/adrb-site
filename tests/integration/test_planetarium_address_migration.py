"""F3 (AC-11): the migrations of `SiteSettings.planetarium_address` (schema + data), both ways.

Spec 2026-12-14, 6.1: forward, an empty address (sr and en) gets the value of the old site, a
filled one is never overwritten; backward, only those values are erased and the others stay;
the schema migration is reversible too. The rows are read and written with SQL, so the tests do
not depend on the historical models of the migrations.
"""

from __future__ import annotations

import pytest
from django.core.management import call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from apps.core.models import SiteSettings

pytestmark = [pytest.mark.integration]

SR = "Булевар војводе Бојовића 5, Доњи град Београдске тврђаве"
EN = "Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress"
BEFORE = "0006_sitesettings_directions"
SCHEMA = "0007_sitesettings_planetarium_address"
DATA = "0008_planetarium_address_data"
COLUMNS = ("planetarium_address_sr", "planetarium_address_en")


def columns() -> set[str]:
    with connection.cursor() as cursor:
        description = connection.introspection.get_table_description(cursor, "core_sitesettings")
    return {column.name for column in description}


def read() -> tuple[str, str]:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT planetarium_address_sr, planetarium_address_en FROM core_sitesettings"
        )
        rows = cursor.fetchall()
    assert len(rows) == 1
    # a column added by the schema migration may be NULL (a translation column): same as empty
    return (rows[0][0] or "", rows[0][1] or "")


def write(sr: str, en: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute(
            "UPDATE core_sitesettings SET planetarium_address_sr = %s, planetarium_address_en = %s",
            [sr, en],
        )


def rows() -> int:
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM core_sitesettings")
        return cursor.fetchone()[0]


def chain() -> tuple[str, str, str]:
    """(data migration, schema migration, the one before), pinned by name."""
    names = (DATA, SCHEMA, BEFORE)
    graph = MigrationExecutor(connection).loader.graph
    assert all(("core", name) in graph.nodes for name in names)
    assert graph.node_map[("core", DATA)].parents == {("core", SCHEMA)}
    assert graph.node_map[("core", SCHEMA)].parents == {("core", BEFORE)}
    return names


@pytest.mark.django_db
def test_migrated_database_has_the_address_of_the_planetarium_in_both_languages():
    settings = SiteSettings.load()
    assert settings.planetarium_address_sr == SR
    assert settings.planetarium_address_en == EN


@pytest.mark.django_db
def test_site_settings_planetarium_address_is_a_translated_blank_field():
    field = SiteSettings._meta.get_field("planetarium_address")
    assert field.max_length == 300
    assert field.blank is True
    assert {f.name for f in SiteSettings._meta.get_fields()} >= set(COLUMNS)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_data_migration_backward_erases_only_the_values_it_wrote():
    leaf, schema, _ = chain()
    try:
        call_command("migrate", "core", schema, verbosity=0)
        assert read() == ("", "")  # both were the values of the migration: erased
        write("Моја адреса", EN)
        call_command("migrate", "core", leaf, verbosity=0)
        assert read() == ("Моја адреса", EN)  # forward: a filled address stays
        call_command("migrate", "core", schema, verbosity=0)
        assert read() == ("Моја адреса", "")  # backward: the foreign one stays
    finally:
        call_command("migrate", verbosity=0)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_data_migration_forward_fills_each_empty_language_separately():
    leaf, schema, _ = chain()
    try:
        call_command("migrate", "core", schema, verbosity=0)
        write("", "Own english address")
        call_command("migrate", "core", leaf, verbosity=0)
        assert read() == (SR, "Own english address")
    finally:
        call_command("migrate", verbosity=0)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_data_migration_forward_does_not_overwrite_filled_addresses():
    leaf, schema, _ = chain()
    try:
        call_command("migrate", "core", schema, verbosity=0)
        write("Друга адреса", "Another address")
        call_command("migrate", "core", leaf, verbosity=0)
        assert read() == ("Друга адреса", "Another address")
    finally:
        call_command("migrate", verbosity=0)


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_schema_migration_rolls_back_and_forward_and_the_row_survives():
    leaf, schema, before = chain()
    try:
        call_command("migrate", "core", before, verbosity=0)
        assert not set(COLUMNS) & columns()
        assert rows() == 1
        call_command("migrate", "core", schema, verbosity=0)
        assert set(COLUMNS) <= columns()
        assert read() == ("", "")
        call_command("migrate", "core", leaf, verbosity=0)
        assert read() == (SR, EN)
    finally:
        call_command("migrate", verbosity=0)
    assert set(COLUMNS) <= columns()
    assert read() == (SR, EN)


@pytest.mark.django_db
def test_makemigrations_check_reports_nothing_missing_for_core():
    call_command("makemigrations", "core", check=True, dry_run=True, verbosity=0)
