from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TranslationInlineModelAdmin
from unfold.admin import ModelAdmin, StackedInline
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from apps.core.admin_base import TranslatedModelAdmin
from apps.core.monitoring import MONITORED_SOURCES, row_reasons

from .models import SiteSettings, SourceStatus, UserProfile


@admin.register(SiteSettings)
class SiteSettingsAdmin(TranslatedModelAdmin):
    list_display = ("society_name", "phone", "email")
    fieldsets = (
        (
            _("Contacts"),
            {
                "fields": (
                    "society_name",
                    "address",
                    "directions",
                    "planetarium_address",
                    "phone",
                    "email",
                )
            },
        ),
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


@admin.register(SourceStatus)
class SourceStatusAdmin(ModelAdmin):
    """Read-only view: only the refresh commands write source statuses."""

    list_display = (
        "source",
        "last_success_at",
        "last_error_at",
        "consecutive_failures",
        "is_stale_now",
        "needs_attention",
    )

    @admin.display(boolean=True, description=_("Stale"))
    def is_stale_now(self, obj: SourceStatus) -> bool:
        return obj.is_stale(timezone.now())

    @admin.display(boolean=True, description=_("Needs attention"))
    def needs_attention(self, obj: SourceStatus) -> bool:
        """Same rule as the alerts (``apps.core.monitoring``); unknown sources never alert."""
        return obj.source in MONITORED_SOURCES and bool(row_reasons(obj, timezone.now()))

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: SourceStatus | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: SourceStatus | None = None) -> bool:
        return False


# Volunteer accounts are managed here: the stock auth admins have no Unfold styling.
admin.site.unregister(User)
admin.site.unregister(Group)


class UserProfileInline(TranslationInlineModelAdmin, StackedInline):  # type: ignore[type-arg]
    """Role shown after the name of a post author (only the superuser can open users)."""

    model = UserProfile
    can_delete = False
    max_num = 1
    extra = 1
    fields = ("role",)
    verbose_name = _("Profile")
    verbose_name_plural = _("Profile")


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):  # type: ignore[type-arg]
    inlines = (UserProfileInline,)
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass
