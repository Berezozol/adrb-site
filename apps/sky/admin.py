from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline

from .models import ForecastRecord, ForecastSnapshot, SkyPlanet, SkyTonight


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


class ReadOnlyAdmin(ModelAdmin):
    """Rows are written only by the refresh commands: nothing can be added, changed or deleted."""

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


class SkyPlanetInline(TabularInline):
    model = SkyPlanet
    extra = 0
    fields = (
        "body",
        "is_visible",
        "visible_from",
        "visible_until",
        "best_altitude",
        "best_azimuth",
    )
    readonly_fields = fields

    def has_add_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


@admin.register(SkyTonight)
class SkyTonightAdmin(ReadOnlyAdmin):
    list_display = (
        "date",
        "sunset",
        "astronomical_dusk",
        "moon_phase",
        "moon_illumination",
        "visible_planets",
        "computed_at",
    )
    list_filter = ("moon_phase",)
    ordering = ("-date",)
    date_hierarchy = "date"
    inlines = (SkyPlanetInline,)

    def get_queryset(self, request: HttpRequest) -> QuerySet[SkyTonight]:
        queryset: QuerySet[SkyTonight] = super().get_queryset(request)
        return queryset.annotate(_visible=Count("planets", filter=Q(planets__is_visible=True)))

    @admin.display(description=_("Visible planets"), ordering="_visible")
    def visible_planets(self, obj: SkyTonight) -> int:
        return int(getattr(obj, "_visible", 0))


@admin.register(ForecastRecord)
class ForecastRecordAdmin(ReadOnlyAdmin):
    list_display = (
        "night",
        "verdict",
        "cloud_open_meteo",
        "cloud_seventimer",
        "transparency",
        "wind_max",
        "moon_note",
        "computed_at",
    )
    list_filter = ("verdict",)
    ordering = ("-night",)
    date_hierarchy = "night"
