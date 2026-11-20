import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.core.models import SiteSettings

pytestmark = [pytest.mark.integration, pytest.mark.django_db]


def test_admin_index_superuser_returns_200(admin_client):
    assert admin_client.get("/admin/").status_code == 200


def test_site_settings_changelist_redirects_to_change_form_of_pk_1(admin_client):
    r = admin_client.get(reverse("admin:core_sitesettings_changelist"))
    assert r.status_code == 302
    assert r["Location"] == reverse("admin:core_sitesettings_change", args=[1])


def test_site_settings_change_page_has_sr_and_en_tabs_and_fieldsets(admin_client):
    r = admin_client.get(reverse("admin:core_sitesettings_change", args=[1]))
    assert r.status_code == 200
    html = r.content.decode()
    assert 'name="society_name_sr"' in html
    assert 'name="society_name_en"' in html
    assert 'name="address_sr"' in html
    assert 'name="address_en"' in html
    assert "mt-tabs" in html or "modeltranslation" in html
    assert len(r.context["adminform"].fieldsets) >= 2


def test_site_settings_change_page_has_no_add_or_delete_buttons(admin_client):
    html = admin_client.get(reverse("admin:core_sitesettings_change", args=[1])).content.decode()
    assert "deletelink" not in html
    assert "_addanother" not in html
    assert 'href="/admin/core/sitesettings/1/delete/"' not in html


def test_site_settings_add_url_with_existing_record_forbidden(admin_client):
    assert admin_client.get(reverse("admin:core_sitesettings_add")).status_code == 403


def test_site_settings_delete_url_forbidden(admin_client):
    r = admin_client.get(reverse("admin:core_sitesettings_delete", args=[1]))
    assert r.status_code == 403


@pytest.mark.django_db(transaction=True, serialized_rollback=True)
def test_core_migrations_reversible_and_forward_recreates_record():
    call_command("migrate", "core", "zero", verbosity=0)
    call_command("migrate", "core", verbosity=0)
    s = SiteSettings.objects.get()
    assert s.society_name_sr == "Астрономско друштво „Руђер Бошковић“"
    assert s.phone == "011 303-2133"
