"""Alert banner and `Needs attention` column in the admin (stage 9 rest, AC-13, AC-14)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
import time_machine
from django.contrib.auth.models import Group

from apps.core.models import SourceStatus
from apps.core.monitoring import MONITORED_SOURCES
from tests.admin_helpers import boolean_column
from tests.group_helpers import BOARD_GROUP, EDITOR_GROUP

pytestmark = [pytest.mark.views, pytest.mark.django_db]

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
HOUR = timedelta(hours=1)
EN = {"HTTP_ACCEPT_LANGUAGE": "en"}
BANNER_ONE = "1 data source needs attention"
BANNER_TWO = "2 data sources need attention"
LIST = "/admin/core/sourcestatus/"
PAGES = ["/admin/", LIST]
PAGE_IDS = ["index", "sourcestatus-list"]


@pytest.fixture(autouse=True)
def frozen_clock():
    with time_machine.travel(NOW, tick=False):
        yield


def _healthy() -> None:
    for source in MONITORED_SOURCES:
        SourceStatus.objects.create(
            source=source,
            expected_interval=3 * HOUR,
            last_attempt_at=NOW,
            last_success_at=NOW - HOUR,
        )


def _fail(source: str, failures: int = 3) -> None:
    SourceStatus.objects.filter(source=source).update(consecutive_failures=failures)


def _staff_in(group_name: str, django_user_model, username: str):
    user = django_user_model.objects.create_user(
        username, f"{username}@adrb.test", "pw-for-tests-only", is_staff=True
    )
    user.groups.add(Group.objects.get(name=group_name))
    return user


@pytest.mark.parametrize("url", PAGES, ids=PAGE_IDS)
def test_banner_superuser_with_one_failing_source_sees_the_count(admin_client, url):
    _healthy()
    _fail("mars", 3)

    response = admin_client.get(url, **EN)

    assert response.status_code == 200
    assert BANNER_ONE in response.content.decode()


def test_banner_two_failing_sources_use_the_plural_form(admin_client):
    _healthy()
    _fail("mars", 3)
    _fail("sky", 7)

    content = admin_client.get("/admin/", **EN).content.decode()

    assert BANNER_TWO in content
    assert BANNER_ONE not in content


@pytest.mark.parametrize("url", PAGES, ids=PAGE_IDS)
def test_banner_no_alerts_shows_no_text(admin_client, url):
    _healthy()
    _fail("mars", 2)  # below the threshold

    content = admin_client.get(url, **EN).content.decode()

    assert "needs attention" not in content
    assert "need attention" not in content


def test_banner_board_member_with_view_permission_sees_it(client, django_user_model):
    _healthy()
    _fail("mars", 3)
    client.force_login(_staff_in(BOARD_GROUP, django_user_model, "board"))

    content = client.get("/admin/", **EN).content.decode()

    assert BANNER_ONE in content


def test_banner_staff_without_view_sourcestatus_does_not_see_it(client, django_user_model):
    _healthy()
    _fail("mars", 3)
    client.force_login(_staff_in(EDITOR_GROUP, django_user_model, "editor"))

    response = client.get("/admin/", **EN)

    assert response.status_code == 200
    assert "needs attention" not in response.content.decode()


def test_banner_anonymous_login_page_shows_no_text_and_still_opens(client):
    _healthy()
    _fail("mars", 3)

    response = client.get("/admin/login/", **EN)

    assert response.status_code == 200
    assert "needs attention" not in response.content.decode()


def test_banner_fresh_deploy_with_no_rows_counts_all_five_as_missing(admin_client):
    content = admin_client.get("/admin/", **EN).content.decode()

    assert "5 data sources need attention" in content


# --- AC-14: the `Needs attention` column --------------------------------------------------------


def test_list_needs_attention_column_is_true_exactly_for_alerting_rows(admin_client):
    _healthy()
    _fail("mars", 3)
    SourceStatus.objects.filter(source="open-meteo").update(
        last_success_at=NOW - timedelta(hours=9, seconds=1)  # 3 x 3 h + 1 s
    )
    _fail("7timer", 2)  # below the threshold: no alert

    response = admin_client.get(LIST, **EN)

    found = boolean_column(response, "needs_attention")
    assert {obj.source: value for obj, value, _ in found} == {
        "7timer": False,
        "mars": True,
        "mars-images": False,
        "open-meteo": True,
        "sky": False,
    }


def test_list_needs_attention_column_has_its_english_title(admin_client):
    _healthy()

    content = admin_client.get(LIST, **EN).content.decode()

    assert "Needs attention" in content
