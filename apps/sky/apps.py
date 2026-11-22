from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class SkyConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sky"
    verbose_name = _("Sky")
