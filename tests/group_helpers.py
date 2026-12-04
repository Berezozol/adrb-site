"""Expected volunteer groups of stage R2 (spec 6): written out literally, not read from the code."""

from __future__ import annotations

from django.contrib.auth.models import Group

EDITOR_GROUP = "Уредник садржаја"
BOARD_GROUP = "Управа"

ACTIONS = ("add", "change", "delete", "view")

EDITOR_PERMISSIONS: frozenset[str] = frozenset(
    {f"events.{a}_event" for a in ACTIONS}
    | {f"blog.{a}_post" for a in ACTIONS}
    | {f"blog.{a}_tag" for a in ACTIONS}
    | {f"blog.{a}_observationphoto" for a in ACTIONS}
    | {"mars.change_marsphoto", "mars.view_marsphoto"}
)

BOARD_PERMISSIONS: frozenset[str] = frozenset(
    EDITOR_PERMISSIONS
    | {
        f"society.{a}_{model}"
        for a in ACTIONS
        for model in (
            "historysection",
            "person",
            "telescope",
            "priceitem",
            "openinghours",
            "meeting",
        )
    }
    | {"core.change_sitesettings", "core.view_sitesettings", "core.view_sourcestatus"}
)

EXPECTED = {EDITOR_GROUP: EDITOR_PERMISSIONS, BOARD_GROUP: BOARD_PERMISSIONS}


def permissions_of(group: Group) -> set[str]:
    """`app_label.codename` of every permission of the group."""
    return {
        f"{app_label}.{codename}"
        for app_label, codename in group.permissions.values_list(
            "content_type__app_label", "codename"
        )
    }
