"""Admin of SourceStatus and ForecastSnapshot: read-only (spec stage-4, 6.2; AC-21)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib import admin

from apps.core.models import SourceStatus
from apps.sky.models import ForecastSnapshot
from tests.admin_helpers import assert_yes_no_cells, has_class
from tests.html_helpers import parse
from tests.sky_factories import make_snapshot, om_point, st_point, utc

pytestmark = [pytest.mark.integration, pytest.mark.django_db]

NOW = utc(2026, 11, 26, 11)
STATUS_LIST = "/admin/core/sourcestatus/"
SNAPSHOT_LIST = "/admin/sky/forecastsnapshot/"


@pytest.fixture
def statuses():
    SourceStatus.record_success("7timer", timedelta(hours=3), NOW - timedelta(hours=1))
    SourceStatus.record_failure("open-meteo", timedelta(hours=1), NOW, "SourceUnavailable: 503")
    # a source that has been silent for more than three intervals
    SourceStatus.objects.create(
        source="mars",
        expected_interval=timedelta(hours=1),
        last_success_at=NOW - timedelta(hours=3, minutes=1),
    )
    return SourceStatus.objects.order_by("source")


@pytest.fixture
def snapshots():
    first = make_snapshot(
        "open-meteo",
        NOW - timedelta(minutes=30),
        [om_point(utc(2026, 11, 27, h), 10) for h in (19, 20, 21)],
        raw={"hourly": {"time": []}},
    )
    second = make_snapshot(
        "7timer",
        NOW - timedelta(hours=2),
        [st_point(utc(2026, 11, 27, h)) for h in (18, 21)],
        issued_at=utc(2026, 11, 26, 0),
    )
    return first, second


def _cells(response, column: str) -> list[str]:
    """Text of the changelist cells of a column (the first column is a <th>, the rest <td>)."""
    root = parse(response.content.decode())
    return [
        cell.text
        for cell in root.descendants()
        if cell.tag in {"td", "th"} and has_class(cell, f"field-{column}")
    ]


# --- lists -------------------------------------------------------------------------------------


def test_source_status_list_shows_every_source_with_the_columns_of_the_spec(admin_client, statuses):
    response = admin_client.get(STATUS_LIST)
    assert response.status_code == 200
    model_admin = admin.site._registry[SourceStatus]
    assert list(model_admin.list_display) == [
        "source",
        "last_success_at",
        "last_error_at",
        "consecutive_failures",
        "is_stale_now",
        "needs_attention",
    ]
    assert _cells(response, "source") == ["7timer", "mars", "open-meteo"]
    assert sorted(_cells(response, "consecutive_failures")) == ["0", "0", "1"]


@pytest.mark.usefixtures("freeze_forecast_now")
def test_source_status_stale_column_is_a_boolean_computed_for_the_current_time(
    admin_client, statuses
):
    response = admin_client.get(STATUS_LIST)
    assert_yes_no_cells(
        response,
        "is_stale_now",
        "source",
        {"7timer": False, "mars": True, "open-meteo": True},  # open-meteo: never succeeded
    )


def test_source_status_stale_column_has_the_label_stale():
    from django.utils import translation

    column = admin.site._registry[SourceStatus].is_stale_now
    assert getattr(column, "boolean", False) is True
    with translation.override("en"):
        assert str(getattr(column, "short_description", "")) == "Stale"
    with translation.override("sr"):
        assert str(getattr(column, "short_description", "")) not in {"", "Stale"}


def test_forecast_snapshot_list_shows_snapshots_with_point_counts(admin_client, snapshots):
    response = admin_client.get(SNAPSHOT_LIST)
    assert response.status_code == 200
    model_admin = admin.site._registry[ForecastSnapshot]
    assert list(model_admin.list_display) == ["source", "fetched_at", "issued_at", "point_count"]
    assert list(model_admin.list_filter) == ["source"]
    assert model_admin.date_hierarchy == "fetched_at"
    counts = dict(zip(_cells(response, "source"), _cells(response, "point_count"), strict=True))
    assert counts == {"Open-Meteo": "3", "7Timer": "2"}


def test_forecast_snapshot_list_filter_by_source_keeps_only_that_source(admin_client, snapshots):
    response = admin_client.get(SNAPSHOT_LIST, {"source__exact": "7timer"})
    assert response.status_code == 200
    assert _cells(response, "source") == ["7Timer"]


def test_forecast_snapshot_list_is_newest_first(admin_client, snapshots):
    response = admin_client.get(SNAPSHOT_LIST)
    assert _cells(response, "source") == ["Open-Meteo", "7Timer"]


def test_forecast_snapshot_list_empty_table_returns_200(admin_client):
    assert admin_client.get(SNAPSHOT_LIST).status_code == 200
    assert admin_client.get(STATUS_LIST).status_code == 200


def test_forecast_points_are_not_registered_in_the_admin():
    from apps.sky.models import ForecastPoint

    assert ForecastPoint not in admin.site._registry


# --- detail pages ------------------------------------------------------------------------------


def test_forecast_snapshot_detail_page_opens_for_viewing(admin_client, snapshots):
    first, _ = snapshots
    response = admin_client.get(f"{SNAPSHOT_LIST}{first.pk}/change/")
    assert response.status_code == 200
    assert "hourly" in response.content.decode()  # the raw JSON is shown


def test_source_status_detail_page_shows_the_last_error(admin_client, statuses):
    pk = SourceStatus.objects.get(source="open-meteo").pk
    response = admin_client.get(f"{STATUS_LIST}{pk}/change/")
    assert response.status_code == 200
    assert "SourceUnavailable: 503" in response.content.decode()


def test_forecast_snapshot_detail_page_has_no_save_buttons(admin_client, snapshots):
    first, _ = snapshots
    html = admin_client.get(f"{SNAPSHOT_LIST}{first.pk}/change/").content.decode()
    root = parse(html)
    names = {n.get("name") for n in root.find_all(tag="input") if n.get("type") == "submit"}
    assert not names & {"_save", "_addanother", "_continue"}


# --- no writing through the admin --------------------------------------------------------------


@pytest.mark.parametrize("url", [f"{STATUS_LIST}add/", f"{SNAPSHOT_LIST}add/"])
def test_admin_add_page_is_forbidden(admin_client, url):
    assert admin_client.get(url).status_code == 403


def test_admin_add_post_is_forbidden_and_creates_nothing(admin_client):
    response = admin_client.post(
        f"{STATUS_LIST}add/",
        {"source": "x", "expected_interval": "01:00:00", "consecutive_failures": 0},
    )
    assert response.status_code == 403
    assert SourceStatus.objects.count() == 0


def test_admin_change_post_of_snapshot_is_forbidden_and_leaves_the_record(admin_client, snapshots):
    first, _ = snapshots
    response = admin_client.post(
        f"{SNAPSHOT_LIST}{first.pk}/change/",
        {"source": "7timer", "content_hash": "changed", "raw": "{}"},
    )
    assert response.status_code == 403
    first.refresh_from_db()
    assert first.source == "open-meteo"
    assert first.raw == {"hourly": {"time": []}}


def test_admin_change_post_of_source_status_is_forbidden_and_leaves_the_record(
    admin_client, statuses
):
    status = SourceStatus.objects.get(source="open-meteo")
    response = admin_client.post(
        f"{STATUS_LIST}{status.pk}/change/",
        {"source": "open-meteo", "consecutive_failures": 0, "expected_interval": "01:00:00"},
    )
    assert response.status_code == 403
    status.refresh_from_db()
    assert status.consecutive_failures == 1
    assert status.last_error == "SourceUnavailable: 503"


@pytest.mark.parametrize("method", ["get", "post"])
def test_admin_delete_snapshot_is_forbidden_and_keeps_it(admin_client, snapshots, method):
    first, _ = snapshots
    response = getattr(admin_client, method)(f"{SNAPSHOT_LIST}{first.pk}/delete/", {"post": "yes"})
    assert response.status_code == 403
    assert ForecastSnapshot.objects.filter(pk=first.pk).exists()
    assert first.points.count() == 3


@pytest.mark.parametrize("method", ["get", "post"])
def test_admin_delete_source_status_is_forbidden_and_keeps_it(admin_client, statuses, method):
    status = SourceStatus.objects.get(source="7timer")
    response = getattr(admin_client, method)(f"{STATUS_LIST}{status.pk}/delete/", {"post": "yes"})
    assert response.status_code == 403
    assert SourceStatus.objects.filter(pk=status.pk).exists()


def test_admin_bulk_delete_action_does_not_remove_snapshots(admin_client, snapshots):
    pks = [s.pk for s in snapshots]
    admin_client.post(
        SNAPSHOT_LIST,
        {"action": "delete_selected", "_selected_action": pks, "post": "yes"},
    )
    assert ForecastSnapshot.objects.count() == 2


def test_admin_model_permissions_are_all_false_even_for_a_superuser(rf, admin_user):
    request = rf.get("/admin/")
    request.user = admin_user
    for model in (SourceStatus, ForecastSnapshot):
        model_admin = admin.site._registry[model]
        assert model_admin.has_add_permission(request) is False
        assert model_admin.has_change_permission(request) is False
        assert model_admin.has_delete_permission(request) is False
        assert model_admin.has_view_permission(request) is True


def test_admin_anonymous_user_is_redirected_to_login(client, snapshots):
    response = client.get(SNAPSHOT_LIST)
    assert response.status_code == 302
    assert "login" in response["Location"]
