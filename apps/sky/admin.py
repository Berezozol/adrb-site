from __future__ import annotations

from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin

from .models import ForecastSnapshot


@admin.register(ForecastSnapshot)
class ForecastSnapshotAdmin(ModelAdmin):
    """Read-only: snapshots are written only by the refresh commands."""

    list_display = ("source", "fetched_at", "issued_at", "point_count")
    list_filter = ("source",)
    date_hierarchy = "fetched_at"
    readonly_fields = ("source", "fetched_at", "issued_at", "content_hash", "raw")

    def get_queryset(self, request: HttpRequest) -> QuerySet[ForecastSnapshot]:
        queryset: QuerySet[ForecastSnapshot] = super().get_queryset(request)
        return queryset.defer("raw").annotate(_point_count=Count("points"))

    @admin.display(description=_("Points"), ordering="_point_count")
    def point_count(self, obj: ForecastSnapshot) -> int:
        return int(getattr(obj, "_point_count", 0))

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: ForecastSnapshot | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: ForecastSnapshot | None = None
    ) -> bool:
        return False
