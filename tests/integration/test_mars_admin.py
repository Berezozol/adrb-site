"""Admin of `MarsPhoto`: view and hide a photo (spec stage-5, 6.2; AC-25)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib import admin

from apps.core.models import SourceStatus
from apps.mars.models import MarsPhoto
from tests.admin_helpers import has_class
from tests.html_helpers import parse
from tests.mars_factories import C, make_m1, make_photo, utc

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]

LIST = "/admin/mars/marsphoto/"


def _cells(response, column: str) -> list[str]:
    root = parse(response.content.decode())
    return [
        cell.text
        for cell in root.descendants()
        if cell.tag in {"td", "th"} and has_class(cell, f"field-{column}")
    ]


@pytest.fixture
def photos():
    return make_m1()


def test_list_shows_every_photo_with_the_columns_of_the_spec(admin_client, photos):
    response = admin_client.get(LIST)
    assert response.status_code == 200
    model_admin = admin.site._registry[MarsPhoto]
    assert list(model_admin.list_display) == [
        "preview_thumb",
        "api_id",
        "rover",
        "camera_name",
        "sol",
        "taken_at",
        "has_preview",
        "is_hidden",
        "fetched_at",
    ]
    assert len(_cells(response, "api_id")) == len(photos) == 14
    assert "201" in _cells(response, "api_id")


def test_list_filters_are_rover_and_hidden(admin_client, photos):
    assert list(admin.site._registry[MarsPhoto].list_filter) == ["rover", "is_hidden"]
    by_rover = admin_client.get(LIST, {"rover__exact": C})
    assert sorted(_cells(by_rover, "api_id")) == ["201", "202", "203", "204", "205", "206"]
    hidden = admin_client.get(LIST, {"is_hidden__exact": "1"})
    assert _cells(hidden, "api_id") == ["107"]


def test_list_search_finds_by_camera_and_by_exact_api_id(admin_client, photos):
    by_camera = admin_client.get(LIST, {"q": "MARDI"})
    assert _cells(by_camera, "api_id") == ["206"]
    by_id = admin_client.get(LIST, {"q": "103"})
    assert _cells(by_id, "api_id") == ["103"]


def test_list_thumbnail_shows_the_preview_or_a_dash(admin_client):
    make_photo(1, preview=True)
    make_photo(2, preview=False)
    response = admin_client.get(LIST)
    root = parse(response.content.decode())
    cells = {
        c.text: c
        for c in root.descendants()
        if c.tag in {"td", "th"} and has_class(c, "field-preview_thumb")
    }
    thumbs = [c for c in cells.values() if c.find_all(tag="img")]
    assert len(thumbs) == 1
    src = thumbs[0].find_all(tag="img")[0].get("src") or ""
    assert src.startswith("/media/mars/perseverance/1")
    assert "—" in cells


def test_adding_and_deleting_are_forbidden_even_for_a_superuser(admin_client, photos):
    assert admin_client.get(f"{LIST}add/").status_code == 403
    pk = MarsPhoto.objects.get(api_id=101).pk
    assert admin_client.get(f"{LIST}{pk}/delete/").status_code == 403
    assert admin_client.post(f"{LIST}{pk}/delete/", {"post": "yes"}).status_code == 403
    assert MarsPhoto.objects.filter(pk=pk).exists()


def test_change_page_opens_and_edits_only_the_hidden_flag(admin_client, photos):
    pk = MarsPhoto.objects.get(api_id=101).pk
    response = admin_client.get(f"{LIST}{pk}/change/")
    assert response.status_code == 200
    assert list(response.context["adminform"].form.fields) == ["is_hidden"]


def test_post_hides_the_photo_and_ignores_other_fields(admin_client, photos):
    row = MarsPhoto.objects.get(api_id=101)
    response = admin_client.post(
        f"{LIST}{row.pk}/change/", {"is_hidden": "on", "sol": "1", "_save": "Save"}
    )
    assert response.status_code == 302
    row.refresh_from_db()
    assert row.is_hidden is True
    assert row.sol == 2032


def test_post_without_the_flag_shows_the_photo_again(admin_client, photos):
    row = MarsPhoto.objects.get(api_id=107)
    assert row.is_hidden is True
    admin_client.post(f"{LIST}{row.pk}/change/", {"_save": "Save"})
    row.refresh_from_db()
    assert row.is_hidden is False


def test_source_status_list_contains_mars_and_mars_images(admin_client):
    now = utc(2026, 11, 22, 11)
    SourceStatus.record_success("mars", timedelta(hours=3), now)
    SourceStatus.record_failure("mars-images", timedelta(hours=3), now, "MarsImageError: x")
    response = admin_client.get("/admin/core/sourcestatus/")
    assert response.status_code == 200
    assert _cells(response, "source") == ["mars", "mars-images"]
