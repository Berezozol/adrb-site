from django.apps import AppConfig
from django.core.checks import register
from django.utils.translation import gettext_lazy as _


class SkyConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sky"
    verbose_name = _("Sky")

    def ready(self) -> None:
        from .checks import check_ephemeris_file

        register(check_ephemeris_file)
