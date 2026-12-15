"""Seed the planetarium address (from the 2025 course text of the old site); reversible."""

from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

ADDRESS_SR = "Булевар војводе Бојовића 5, Доњи град Београдске тврђаве"
ADDRESS_EN = "Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress"
FIELDS = {
    "planetarium_address": ADDRESS_SR,
    "planetarium_address_sr": ADDRESS_SR,
    "planetarium_address_en": ADDRESS_EN,
}


def seed(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Fill only empty fields; a value a volunteer has already typed stays."""
    model = apps.get_model("core", "SiteSettings")
    for row in model.objects.all():
        for name, value in FIELDS.items():
            if not getattr(row, name):
                setattr(row, name, value)
        row.save()


def unseed(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    """Clear only the values this migration writes; other values stay."""
    model = apps.get_model("core", "SiteSettings")
    for row in model.objects.all():
        for name, value in FIELDS.items():
            if getattr(row, name) == value:
                setattr(row, name, "")
        row.save()


class Migration(migrations.Migration):
    dependencies = [("core", "0007_sitesettings_planetarium_address")]
    operations = [migrations.RunPython(seed, unseed)]
