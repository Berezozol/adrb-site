"""Volunteer permission groups, defined in code and synced after every migrate."""

from __future__ import annotations

import logging

from django.apps import apps as django_apps
from django.contrib.auth.management import create_permissions
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

logger = logging.getLogger(__name__)

EDITOR_GROUP = "Уредник садржаја"
BOARD_GROUP = "Управа"

_CRUD = ("add", "change", "delete", "view")


def _perms(app_label: str, model: str, actions: tuple[str, ...] = _CRUD) -> tuple[str, ...]:
    return tuple(f"{app_label}.{action}_{model}" for action in actions)


_EDITOR_PERMS: tuple[str, ...] = (
    *_perms("events", "event"),
    *_perms("blog", "post"),
    *_perms("blog", "tag"),
    *_perms("blog", "observationphoto"),
    *_perms("mars", "marsphoto", ("change", "view")),
)

_BOARD_PERMS: tuple[str, ...] = (
    *_EDITOR_PERMS,
    *(
        perm
        for model in (
            "historysection",
            "person",
            "telescope",
            "priceitem",
            "openinghours",
            "meeting",
        )
        for perm in _perms("society", model)
    ),
    *_perms("core", "sitesettings", ("change", "view")),
    "core.view_sourcestatus",
)

# key -> (group name in the DB, permissions as "app_label.codename")
VOLUNTEER_GROUPS: dict[str, tuple[str, tuple[str, ...]]] = {
    "editor": (EDITOR_GROUP, _EDITOR_PERMS),
    "board": (BOARD_GROUP, _BOARD_PERMS),
}


def sync_volunteer_groups(using: str = "default") -> dict[str, int]:
    """Create the volunteer groups and set exactly the permissions defined in code.

    Returns ``{group name: number of permissions}``.
    """
    for app_config in django_apps.get_app_configs():
        create_permissions(app_config, verbosity=0, using=using)

    # Resolve and validate every permission of every group before changing anything.
    resolved: dict[str, list[Permission]] = {}
    for name, codenames in VOLUNTEER_GROUPS.values():
        permissions: list[Permission] = []
        for dotted in codenames:
            app_label, _, codename = dotted.partition(".")
            try:
                permissions.append(
                    Permission.objects.using(using).get(
                        content_type__app_label=app_label, codename=codename
                    )
                )
            except Permission.DoesNotExist as exc:
                raise ImproperlyConfigured(
                    f"Unknown permission '{dotted}' for group '{name}'"
                ) from exc
        resolved[name] = permissions

    result: dict[str, int] = {}
    with transaction.atomic(using=using):
        for name, permissions in resolved.items():
            group, _created = Group.objects.using(using).get_or_create(name=name)
            group.permissions.set(permissions)
            result[name] = len(permissions)
    logger.info("Volunteer groups synced: %s", result)
    return result
