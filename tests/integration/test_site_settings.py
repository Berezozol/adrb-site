import pytest
from django.contrib import admin
from django.utils import translation

from apps.core.models import SiteSettings

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_site_settings_migration_creates_seed_record():
    s = SiteSettings.objects.get()
    assert s.society_name_sr == "Астрономско друштво „Руђер Бошковић“"
    assert s.society_name_en == "Astronomical Society “Ruđer Bošković”"
    assert s.address_sr == "Горњи град 16, Калемегдан, Београд"
    assert s.address_en == "Gornji Grad 16, Kalemegdan, Belgrade"
    assert s.phone == "011 303-2133"
    assert s.email == "adrb@adrb.org"
    assert float(s.observatory_lat) == pytest.approx(44.8233)
    assert float(s.observatory_lon) == pytest.approx(20.4503)


def test_site_settings_load_repeated_returns_same_single_record():
    first = SiteSettings.load()
    second = SiteSettings.load()
    assert first.pk == second.pk
    assert SiteSettings.objects.count() == 1


def test_site_settings_load_after_delete_recreates_single_record():
    SiteSettings.objects.all().delete()
    SiteSettings.load()
    SiteSettings.load()
    assert SiteSettings.objects.count() == 1


def test_site_settings_sr_latn_returns_cyrillic_value():
    with translation.override("sr-latn"):
        assert SiteSettings.load().society_name == "Астрономско друштво „Руђер Бошковић“"


def test_site_settings_en_returns_english_value():
    with translation.override("en"):
        assert SiteSettings.load().society_name == "Astronomical Society “Ruđer Bošković”"


def test_site_settings_en_empty_falls_back_to_sr():
    s = SiteSettings.load()
    s.society_name_en = ""
    s.address_en = ""
    s.save()
    with translation.override("en"):
        fresh = SiteSettings.load()
        assert fresh.society_name == "Астрономско друштво „Руђер Бошковић“"
        assert fresh.address == "Горњи град 16, Калемегдан, Београд"


def test_site_settings_admin_add_permission_denied_when_record_exists(rf):
    model_admin = admin.site._registry[SiteSettings]
    assert model_admin.has_add_permission(rf.get("/admin/")) is False


def test_site_settings_admin_delete_permission_always_denied(rf):
    model_admin = admin.site._registry[SiteSettings]
    request = rf.get("/admin/")
    assert model_admin.has_delete_permission(request) is False
    assert model_admin.has_delete_permission(request, SiteSettings.load()) is False
