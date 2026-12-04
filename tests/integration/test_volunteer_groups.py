"""Volunteer permission groups are created by code (stage R2, AC-1, AC-2, AC-3)."""

from io import StringIO

import pytest
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command

from apps.core.groups import BOARD_GROUP as CODE_BOARD_GROUP
from apps.core.groups import EDITOR_GROUP as CODE_EDITOR_GROUP
from apps.core.groups import sync_volunteer_groups
from tests.group_helpers import (
    BOARD_GROUP,
    BOARD_PERMISSIONS,
    EDITOR_GROUP,
    EDITOR_PERMISSIONS,
    EXPECTED,
    permissions_of,
)

pytestmark = [pytest.mark.integration]

GROUP_NAMES = [EDITOR_GROUP, BOARD_GROUP]


def _group(name: str) -> Group:
    return Group.objects.get(name=name)


def test_group_names_in_code_match_the_spec():
    assert (CODE_EDITOR_GROUP, CODE_BOARD_GROUP) == (EDITOR_GROUP, BOARD_GROUP)


def test_expected_sets_have_the_sizes_of_the_spec():
    # Guards the test data itself: editor 4+4+4+4+2, board = editor + 6*4 + 2 + 1.
    assert (len(EDITOR_PERMISSIONS), len(BOARD_PERMISSIONS)) == (18, 45)


@pytest.mark.django_db
@pytest.mark.parametrize("name", GROUP_NAMES, ids=["editor", "board"])
def test_group_after_migrate_has_exactly_the_specified_permissions(name):
    assert permissions_of(_group(name)) == EXPECTED[name]


@pytest.mark.django_db
def test_groups_after_migrate_are_exactly_the_two_volunteer_groups():
    assert sorted(Group.objects.values_list("name", flat=True)) == sorted(GROUP_NAMES)


@pytest.mark.django_db(transaction=True)
def test_groups_are_created_again_after_flush_of_the_database():
    call_command("flush", interactive=False, verbosity=0)
    assert sorted(Group.objects.values_list("name", flat=True)) == sorted(GROUP_NAMES)
    for name in GROUP_NAMES:
        assert permissions_of(_group(name)) == EXPECTED[name]


@pytest.mark.django_db
def test_sync_returns_the_number_of_permissions_per_group():
    assert sync_volunteer_groups() == {EDITOR_GROUP: 18, BOARD_GROUP: 45}


@pytest.mark.django_db
def test_sync_twice_does_not_duplicate_groups_or_permissions():
    sync_volunteer_groups()
    sync_volunteer_groups()
    assert Group.objects.filter(name__in=GROUP_NAMES).count() == 2
    for name in GROUP_NAMES:
        group = _group(name)
        assert group.permissions.count() == len(EXPECTED[name])


@pytest.mark.django_db
def test_sync_removes_a_permission_added_by_hand_and_keeps_the_rest():
    editor = _group(EDITOR_GROUP)
    editor.permissions.add(
        Permission.objects.get(content_type__app_label="society", codename="change_priceitem")
    )
    assert "society.change_priceitem" in permissions_of(editor)
    sync_volunteer_groups()
    assert permissions_of(_group(EDITOR_GROUP)) == EDITOR_PERMISSIONS


@pytest.mark.django_db
def test_sync_restores_a_missing_permission():
    board = _group(BOARD_GROUP)
    board.permissions.remove(
        Permission.objects.get(content_type__app_label="events", codename="delete_event")
    )
    assert "events.delete_event" not in permissions_of(board)
    sync_volunteer_groups()
    assert permissions_of(_group(BOARD_GROUP)) == BOARD_PERMISSIONS


@pytest.mark.django_db
def test_sync_does_not_touch_other_groups():
    other = Group.objects.create(name="Посматрачи")
    other.permissions.add(
        Permission.objects.get(content_type__app_label="events", codename="view_event")
    )
    sync_volunteer_groups()
    assert permissions_of(Group.objects.get(name="Посматрачи")) == {"events.view_event"}


@pytest.mark.django_db
def test_setup_groups_command_is_idempotent_and_reports_each_group():
    _group(EDITOR_GROUP).permissions.clear()
    out = StringIO()
    call_command("setup_groups", stdout=out)
    call_command("setup_groups", stdout=StringIO())
    assert permissions_of(_group(EDITOR_GROUP)) == EDITOR_PERMISSIONS
    assert Group.objects.count() == 2
    lines = out.getvalue().splitlines()
    assert f"{EDITOR_GROUP}: 18 permissions" in lines
    assert f"{BOARD_GROUP}: 45 permissions" in lines


@pytest.mark.django_db
def test_setup_groups_command_removes_a_hand_added_permission():
    _group(BOARD_GROUP).permissions.add(
        Permission.objects.get(content_type__app_label="auth", codename="add_user")
    )
    call_command("setup_groups", stdout=StringIO())
    assert permissions_of(_group(BOARD_GROUP)) == BOARD_PERMISSIONS


@pytest.mark.django_db
@pytest.mark.parametrize("name", GROUP_NAMES, ids=["editor", "board"])
def test_group_has_no_auth_permissions(name):
    # AC-3: users, groups and permissions are managed by the superuser only.
    group = _group(name)
    assert not group.permissions.filter(content_type__app_label="auth").exists()
    assert not {p for p in permissions_of(group) if p.startswith("auth.")}


@pytest.mark.django_db
@pytest.mark.parametrize("name", GROUP_NAMES, ids=["editor", "board"])
def test_group_has_no_auth_permissions_even_after_hand_edit_and_sync(name):
    _group(name).permissions.add(*Permission.objects.filter(content_type__app_label="auth"))
    sync_volunteer_groups()
    assert not _group(name).permissions.filter(content_type__app_label="auth").exists()


@pytest.mark.django_db
def test_sync_with_an_unknown_permission_raises_and_changes_no_group(monkeypatch):
    before = {name: permissions_of(_group(name)) for name in GROUP_NAMES}
    # Tamper with the editor group first, so that a partial sync would be visible.
    _group(EDITOR_GROUP).permissions.clear()
    before[EDITOR_GROUP] = set()
    broken = {
        "editor": (EDITOR_GROUP, ("events.view_event", "events.no_such_permission")),
        "board": (BOARD_GROUP, ("events.view_event",)),
    }
    monkeypatch.setattr("apps.core.groups.VOLUNTEER_GROUPS", broken)
    with pytest.raises(ImproperlyConfigured):
        sync_volunteer_groups()
    assert {name: permissions_of(_group(name)) for name in GROUP_NAMES} == before
    assert Group.objects.count() == 2
