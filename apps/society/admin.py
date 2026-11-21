from __future__ import annotations

from django.contrib import admin
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin

from .formatting import format_time_range, format_weekdays
from .forms import OpeningHoursAdminForm
from .models import HistorySection, Meeting, OpeningHours, Person, PriceItem, Telescope


@admin.register(HistorySection)
class HistorySectionAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("title", "order")
    search_fields = ("title_sr", "title_en")
    list_editable = ("order",)


@admin.register(Person)
class PersonAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("name", "role", "year_from", "year_to", "has_photo", "order")
    list_filter = ("role",)
    search_fields = ("name_sr", "name_en")
    list_editable = ("order",)

    @admin.display(boolean=True, description=_("Photo"))
    def has_photo(self, obj: Person) -> bool:
        return bool(obj.photo)


@admin.register(Telescope)
class TelescopeAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = (
        "name",
        "kind",
        "aperture_mm",
        "focal_length_mm",
        "location",
        "is_public",
        "order",
    )
    list_filter = ("kind", "location", "is_public")
    search_fields = ("name_sr", "name_en")
    list_editable = ("order",)


@admin.register(PriceItem)
class PriceItemAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = (
        "name",
        "category",
        "price_rsd",
        "unit",
        "valid_from",
        "valid_until",
        "is_active_today",
        "order",
    )
    list_filter = ("category",)
    search_fields = ("name_sr", "name_en")
    list_editable = ("price_rsd", "order")

    @admin.display(boolean=True, description=_("Valid today"))
    def is_active_today(self, obj: PriceItem) -> bool:
        return obj.is_active_on(timezone.localdate())


@admin.register(OpeningHours)
class OpeningHoursAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    form = OpeningHoursAdminForm
    list_display = ("venue", "weekdays_display", "time_display", "season", "order")
    list_filter = ("venue", "season")
    list_editable = ("order",)

    @admin.display(description=_("Days of the week"))
    def weekdays_display(self, obj: OpeningHours) -> str:
        return format_weekdays(obj.weekdays)

    @admin.display(description=_("Time"))
    def time_display(self, obj: OpeningHours) -> str:
        return format_time_range(obj.opens_at, obj.closes_at)


@admin.register(Meeting)
class MeetingAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("name", "recurrence", "starts_at", "location", "order")
    search_fields = ("name_sr", "name_en")
    list_editable = ("order",)
