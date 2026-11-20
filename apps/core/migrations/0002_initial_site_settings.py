"""Seed the SiteSettings singleton with the society's public details."""

from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.migrations.state import StateApps

INITIAL = {
    "society_name": "Астрономско друштво „Руђер Бошковић“",
    "address": "Горњи град 16, Калемегдан, Београд",
    "society_name_sr": "Астрономско друштво „Руђер Бошковић“",
    "society_name_en": "Astronomical Society “Ruđer Bošković”",
    "address_sr": "Горњи град 16, Калемегдан, Београд",
    "address_en": "Gornji Grad 16, Kalemegdan, Belgrade",
    "phone": "011 303-2133",
    "email": "adrb@adrb.org",
}


def seed(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    model = apps.get_model("core", "SiteSettings")
    model.objects.update_or_create(pk=1, defaults=INITIAL)


def unseed(apps: StateApps, schema_editor: BaseDatabaseSchemaEditor) -> None:
    apps.get_model("core", "SiteSettings").objects.filter(pk=1).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
