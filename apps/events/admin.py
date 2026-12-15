from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db import models
from django.forms import Field
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from apps.core.admin_base import TranslatedModelAdmin
from apps.core.admin_editor import rich_text_widget

from .models import Event


@admin.register(Event)
class EventAdmin(TranslatedModelAdmin):
    list_display = ("title", "kind", "starts_at", "status", "has_cover")
    list_filter = ("kind", "status")
    search_fields = ("title_sr", "title_en", "slug")
    date_hierarchy = "starts_at"
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "slug",
                    "kind",
                    "status",
                    "starts_at",
                    "ends_at",
                    "location",
                    "price_rsd",
                    "price_note",
                    "registration_url",
                    "summary",
                    "description",
                    "cover",
                    "cover_alt",
                    "cover_credit",
                    "cover_license",
                    "cover_source_url",
                )
            },
        ),
        (
            _("Service information"),
            {"fields": ("uid", "sequence", "created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )
    readonly_fields = ("uid", "sequence", "created_at", "updated_at")

    def formfield_for_dbfield(
        self, db_field: models.Field[Any, Any], request: HttpRequest, **kwargs: Any
    ) -> Field | None:
        if db_field.name.startswith("description_"):
            kwargs["widget"] = rich_text_widget()
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @admin.display(boolean=True, description=_("Cover"))
    def has_cover(self, obj: Event) -> bool:
        return bool(obj.cover)
