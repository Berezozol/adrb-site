from typing import Any

from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _


def _sync_groups_after_migrate(sender: AppConfig, **kwargs: Any) -> None:
    """Sync volunteer groups once per migrate run (when the core app is the sender)."""
    if sender.name != "apps.core":
        return
    # Like auth's create_permissions: skip when the historical registry (e.g. during
    # "migrate auth zero") lacks the models the sync depends on.
    migration_apps = kwargs.get("apps")
    if migration_apps is not None:
        try:
            migration_apps.get_model("auth", "Group")
            migration_apps.get_model("auth", "Permission")
            migration_apps.get_model("contenttypes", "ContentType")
        except LookupError:
            return

    from apps.core.groups import sync_volunteer_groups

    sync_volunteer_groups(using=kwargs.get("using", "default"))


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = _("Core")

    def ready(self) -> None:
        post_migrate.connect(_sync_groups_after_migrate, dispatch_uid="adrb_volunteer_groups")
