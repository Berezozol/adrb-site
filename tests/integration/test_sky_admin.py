"""Read-only admin of `SkyTonight` (with its planets) and `ForecastRecord`
(spec stage-6, 6.2, 6.10.3; AC-25, AC-53)."""

from __future__ import annotations

import re
from datetime import date

import pytest
from django.contrib import admin

from apps.sky.models import ForecastRecord, SkyPlanet, SkyTonight
from tests.admin_helpers import has_class
from tests.html_helpers import parse
from tests.sky_factories import make_night, make_record

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

NIGHT_LIST = "/admin/sky/skytonight/"
RECORD_LIST = "/admin/sky/forecastrecord/"


def cells(response, column: str) -> list[str]:
    root = parse(response.content.decode())
    return [
        c.text
        for c in root.descendants()
        if c.tag in {"td", "th"} and has_class(c, f"field-{column}")
    ]


@pytest.fixture
def nights():
    return [
        make_night(date(2026, 12, 6), moon_phase="full_moon"),
        make_night(date(2026, 12, 4)),
        make_night(date(2026, 12, 5), planets={"venus": None, "saturn": None}),
    ]


@pytest.fixture
def records():
    return [
        make_record(date(2026, 11, 20), verdict="no_go", moon_note=""),
        make_record(date(2026, 11, 27), verdict="go", moon_note="moon_bright"),
        make_record(date(2026, 11, 21), verdict="maybe", moon_note="moon_up"),
    ]


# --- AC-25: SkyTonight ---------------------------------------------------------------------------


def test_skytonight_admin_list_has_the_columns_filter_and_hierarchy_of_the_spec(
    admin_client, nights
):
    response = admin_client.get(NIGHT_LIST)
    assert response.status_code == 200
    model_admin = admin.site._registry[SkyTonight]
    columns = list(model_admin.list_display)
    assert columns[:5] == ["date", "sunset", "astronomical_dusk", "moon_phase", "moon_illumination"]
    assert len(columns) == 7  # the sixth is the number of visible planets
    assert columns[6] == "computed_at"
    assert list(model_admin.list_filter) == ["moon_phase"]
    assert model_admin.date_hierarchy == "date"
    assert not model_admin.search_fields


def test_skytonight_admin_list_is_newest_night_first_and_shows_the_number_of_visible_planets(
    admin_client, nights
):
    response = admin_client.get(NIGHT_LIST)
    shown = [obj.date for obj in response.context["cl"].result_list]
    assert shown == [date(2026, 12, 6), date(2026, 12, 5), date(2026, 12, 4)]
    column = admin.site._registry[SkyTonight].list_display[5]
    assert cells(response, column) == ["3", "1", "3"]  # 6, 5, 4 December
    assert cells(response, "moon_illumination") == ["78", "78", "78"]


def test_skytonight_admin_filter_by_phase_keeps_only_that_phase(admin_client, nights):
    response = admin_client.get(NIGHT_LIST, {"moon_phase__exact": "full_moon"})
    assert [o.date for o in response.context["cl"].result_list] == [date(2026, 12, 6)]


def test_skytonight_admin_row_page_opens_and_shows_five_read_only_planets(admin_client, nights):
    night = nights[1]
    response = admin_client.get(f"{NIGHT_LIST}{night.pk}/change/")
    assert response.status_code == 200
    formsets = response.context["inline_admin_formsets"]
    assert len(formsets) == 1
    assert len(list(formsets[0])) == 5
    html = response.content.decode()
    editable = re.findall(r'<(input|select|textarea)([^>]+name="planets-\d+-[^>]*)>', html)
    assert [t for t, attrs in editable if 'type="hidden"' not in attrs] == []
    assert not set(re.findall(r'name="(_save|_addanother|_continue)"', html))


def test_skytonight_admin_permissions_are_view_only_also_for_the_inline(rf, admin_user):
    request = rf.get("/admin/")
    request.user = admin_user
    model_admin = admin.site._registry[SkyTonight]
    assert model_admin.has_add_permission(request) is False
    assert model_admin.has_change_permission(request) is False
    assert model_admin.has_delete_permission(request) is False
    assert model_admin.has_view_permission(request) is True
    assert model_admin.inlines
    for inline_class in model_admin.inlines:
        inline = inline_class(SkyTonight, admin.site)
        assert inline.model is SkyPlanet
        assert inline.has_add_permission(request, None) is False
        assert inline.has_change_permission(request, None) is False
        assert inline.has_delete_permission(request, None) is False


def test_skytonight_admin_add_page_is_forbidden_and_post_creates_nothing(admin_client):
    assert admin_client.get(f"{NIGHT_LIST}add/").status_code == 403
    response = admin_client.post(f"{NIGHT_LIST}add/", {"date": "2026-12-04"})
    assert response.status_code == 403
    assert SkyTonight.objects.count() == 0


def test_skytonight_admin_change_post_is_forbidden_and_keeps_the_row(admin_client, nights):
    night = nights[1]
    response = admin_client.post(f"{NIGHT_LIST}{night.pk}/change/", {"moon_illumination": "5"})
    assert response.status_code == 403
    night.refresh_from_db()
    assert night.moon_illumination == 78


@pytest.mark.parametrize("method", ["get", "post"])
def test_skytonight_admin_delete_is_forbidden_and_keeps_the_row_and_planets(
    admin_client, nights, method
):
    night = nights[1]
    response = getattr(admin_client, method)(f"{NIGHT_LIST}{night.pk}/delete/", {"post": "yes"})
    assert response.status_code == 403
    assert SkyTonight.objects.filter(pk=night.pk).exists()
    assert night.planets.count() == 5


def test_skytonight_admin_bulk_delete_action_removes_nothing(admin_client, nights):
    admin_client.post(
        NIGHT_LIST,
        {"action": "delete_selected", "_selected_action": [n.pk for n in nights], "post": "yes"},
    )
    assert SkyTonight.objects.count() == 3
    assert SkyPlanet.objects.count() == 15


def test_skytonight_admin_anonymous_user_is_redirected_to_login(client, nights):
    response = client.get(NIGHT_LIST)
    assert response.status_code == 302
    assert "login" in response["Location"]


def test_skytonight_admin_empty_table_returns_200(admin_client):
    assert admin_client.get(NIGHT_LIST).status_code == 200


# --- AC-53: ForecastRecord -----------------------------------------------------------------------


def test_forecast_record_admin_list_has_the_columns_filter_and_hierarchy_of_the_spec(
    admin_client, records
):
    response = admin_client.get(RECORD_LIST)
    assert response.status_code == 200
    model_admin = admin.site._registry[ForecastRecord]
    assert list(model_admin.list_display) == [
        "night",
        "verdict",
        "cloud_open_meteo",
        "cloud_seventimer",
        "transparency",
        "wind_max",
        "moon_note",
        "computed_at",
    ]
    assert list(model_admin.list_filter) == ["verdict"]
    assert model_admin.date_hierarchy == "night"


def test_forecast_record_admin_list_is_newest_night_first_with_values(admin_client, records):
    response = admin_client.get(RECORD_LIST)
    assert [o.night for o in response.context["cl"].result_list] == [
        date(2026, 11, 27),
        date(2026, 11, 21),
        date(2026, 11, 20),
    ]
    assert cells(response, "cloud_open_meteo") == ["15", "15", "15"]
    assert [c.replace(",", ".") for c in cells(response, "wind_max")] == ["3.5"] * 3


def test_forecast_record_admin_filter_by_verdict_keeps_only_that_verdict(admin_client, records):
    response = admin_client.get(RECORD_LIST, {"verdict__exact": "no_go"})
    assert [o.night for o in response.context["cl"].result_list] == [date(2026, 11, 20)]


def test_forecast_record_admin_permissions_are_view_only(rf, admin_user):
    request = rf.get("/admin/")
    request.user = admin_user
    model_admin = admin.site._registry[ForecastRecord]
    assert model_admin.has_add_permission(request) is False
    assert model_admin.has_change_permission(request) is False
    assert model_admin.has_delete_permission(request) is False
    assert model_admin.has_view_permission(request) is True


def test_forecast_record_admin_add_page_is_forbidden_and_creates_nothing(admin_client):
    assert admin_client.get(f"{RECORD_LIST}add/").status_code == 403
    assert admin_client.post(f"{RECORD_LIST}add/", {"night": "2026-11-27"}).status_code == 403
    assert ForecastRecord.objects.count() == 0


def test_forecast_record_admin_row_page_opens_for_viewing_without_save_buttons(
    admin_client, records
):
    row = records[1]
    response = admin_client.get(f"{RECORD_LIST}{row.pk}/change/")
    assert response.status_code == 200
    assert not set(re.findall(r'name="(_save|_addanother|_continue)"', response.content.decode()))


def test_forecast_record_admin_change_post_is_forbidden_and_keeps_the_row(admin_client, records):
    row = records[1]
    response = admin_client.post(f"{RECORD_LIST}{row.pk}/change/", {"verdict": "no_go"})
    assert response.status_code == 403
    row.refresh_from_db()
    assert row.verdict == "go"


@pytest.mark.parametrize("method", ["get", "post"])
def test_forecast_record_admin_delete_is_forbidden_and_keeps_the_row(admin_client, records, method):
    row = records[1]
    response = getattr(admin_client, method)(f"{RECORD_LIST}{row.pk}/delete/", {"post": "yes"})
    assert response.status_code == 403
    assert ForecastRecord.objects.filter(pk=row.pk).exists()


def test_forecast_record_admin_bulk_delete_action_removes_nothing(admin_client, records):
    admin_client.post(
        RECORD_LIST,
        {"action": "delete_selected", "_selected_action": [r.pk for r in records], "post": "yes"},
    )
    assert ForecastRecord.objects.count() == 3


def test_forecast_record_admin_anonymous_user_is_redirected_to_login(client, records):
    assert client.get(RECORD_LIST).status_code == 302
