from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.db import models
from django.db.models import Count, QuerySet
from django.forms import Field
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TabbedTranslationAdmin

from apps.core.admin_editor import rich_text_widget

from .models import Post, Tag


@admin.register(Tag)
class TagAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("name", "slug", "post_count")
    search_fields = ("name_sr", "name_en")
    fields = ("name", "slug")

    def get_queryset(self, request: HttpRequest) -> QuerySet[Tag]:
        queryset: QuerySet[Tag] = super().get_queryset(request)
        return queryset.annotate(_post_count=Count("posts"))

    @admin.display(description=_("Posts"), ordering="_post_count")
    def post_count(self, obj: Tag) -> int:
        return int(getattr(obj, "_post_count", 0))


@admin.register(Post)
class PostAdmin(TabbedTranslationAdmin):  # type: ignore[type-arg]
    list_display = ("title", "kind", "status", "published_at", "is_visible", "author_name")
    list_filter = ("kind", "status", "tags")
    search_fields = ("title_sr", "title_en", "slug")
    date_hierarchy = "published_at"
    autocomplete_fields = ("tags",)
    fields = (
        "title",
        "slug",
        "kind",
        "status",
        "published_at",
        "author_name",
        "excerpt",
        "body",
        "cover",
        "cover_alt",
        "tags",
    )

    def formfield_for_dbfield(
        self, db_field: models.Field[Any, Any], request: HttpRequest, **kwargs: Any
    ) -> Field | None:
        if db_field.name.startswith("body_"):
            kwargs["widget"] = rich_text_widget()
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @admin.display(boolean=True, description=_("Visible on the site"))
    def is_visible(self, obj: Post) -> bool:
        return obj.is_visible
