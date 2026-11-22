from __future__ import annotations

from django.contrib import admin
from django.http import HttpRequest
from django.utils.html import format_html
from django.utils.safestring import SafeString
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin

from .models import MarsPhoto


@admin.register(MarsPhoto)
class MarsPhotoAdmin(ModelAdmin):
    """Read-only view of the photo cache; a volunteer may only hide a photo (``is_hidden``)."""

    list_display = (
        "preview_thumb",
        "api_id",
        "rover",
        "camera_name",
        "sol",
        "taken_at",
        "has_preview",
        "is_hidden",
        "fetched_at",
    )
    list_filter = ("rover", "is_hidden")
    search_fields = ("camera_code", "camera_name", "=api_id")
    fields = (
        "is_hidden",
        "preview_thumb",
        "api_id",
        "rover",
        "sol",
        "earth_date",
        "taken_at",
        "camera_code",
        "camera_name",
        "credit",
        "image_url",
        "full_image_url",
        "source_link",
        "preview_width",
        "preview_height",
        "fetched_at",
    )
    readonly_fields = tuple(name for name in fields if name != "is_hidden")

    @admin.display(description=_("Preview"))
    def preview_thumb(self, obj: MarsPhoto) -> SafeString | str:
        if not obj.preview:
            return "—"
        return format_html('<img src="{}" alt="" width="80" loading="lazy">', obj.preview.url)

    @admin.display(boolean=True, description=_("Has preview"))
    def has_preview(self, obj: MarsPhoto) -> bool:
        return obj.has_preview

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: MarsPhoto | None = None) -> bool:
        return False
