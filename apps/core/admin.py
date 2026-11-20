from django.contrib import admin
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin

from .models import SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("society_name", "phone", "email")
    fieldsets = (
        (_("Contacts"), {"fields": ("society_name", "address", "phone", "email")}),
        (_("Requisites"), {"fields": ("bank_account", "pib", "registration_number")}),
        (_("Social networks"), {"fields": ("facebook_url", "instagram_url")}),
        (_("Location"), {"fields": ("observatory_lat", "observatory_lon")}),
    )

    def changelist_view(
        self, request: HttpRequest, extra_context: dict[str, object] | None = None
    ) -> HttpResponse:
        """Singleton: go straight to the only record's change form."""
        if self.has_view_or_change_permission(request):
            obj = SiteSettings.load()
            return HttpResponseRedirect(reverse("admin:core_sitesettings_change", args=[obj.pk]))
        return super().changelist_view(request, extra_context)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request: HttpRequest, obj: SiteSettings | None = None) -> bool:
        return False
