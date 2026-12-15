from __future__ import annotations

from typing import Any

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Count, Q, QuerySet
from django.forms import Field, ModelChoiceField, ModelForm
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _
from modeltranslation.admin import TranslationInlineModelAdmin
from unfold.admin import StackedInline
from unfold.forms import PaginationInlineFormSet

from apps.core.admin_base import TranslatedModelAdmin
from apps.core.admin_editor import rich_text_widget

from .models import OBSERVATION_PHOTOS_MAX, ObservationPhoto, Post, Tag


@admin.register(Tag)
class TagAdmin(TranslatedModelAdmin):
    list_display = ("name", "slug", "post_count")
    search_fields = ("name_sr", "name_en")
    fields = ("name", "slug")

    def get_queryset(self, request: HttpRequest) -> QuerySet[Tag]:
        queryset: QuerySet[Tag] = super().get_queryset(request)
        return queryset.annotate(_post_count=Count("posts"))

    @admin.display(description=_("Posts"), ordering="_post_count")
    def post_count(self, obj: Tag) -> int:
        return int(getattr(obj, "_post_count", 0))


class ObservationPhotoFormSet(PaginationInlineFormSet):
    """Photos belong to a post about an observing: they need its observing night."""

    def clean(self) -> None:
        super().clean()
        if getattr(self.instance, "observed_night", None) is not None:
            return
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if data and not data.get("DELETE") and data.get("image"):
                raise ValidationError(
                    _("Observation photos need an observing night."), code="photos_need_night"
                )


class ObservationPhotoInline(TranslationInlineModelAdmin, StackedInline):  # type: ignore[type-arg]
    model = ObservationPhoto
    formset = ObservationPhotoFormSet
    extra = 1
    max_num = OBSERVATION_PHOTOS_MAX
    fields = ("image", "alt", "caption", "credit", "license", "source_url", "sort_order")
    verbose_name = _("Observation photo")
    verbose_name_plural = _("Observation photos")

    def get_formset(self, request: HttpRequest, obj: Any | None = None, **kwargs: Any) -> Any:
        # ``InlineModelAdmin`` has no ``validate_max``: without it a forged management form could
        # post more than ``max_num`` photos.
        kwargs.setdefault("validate_max", True)
        return super().get_formset(request, obj, **kwargs)


class ObservationFilter(admin.SimpleListFilter):
    """Posts about an observing (with an observing night) or the others."""

    title = _("Observation")
    parameter_name = "observation"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("yes", str(_("Yes"))), ("no", str(_("No")))]

    def queryset(self, request: HttpRequest, queryset: QuerySet[Post]) -> QuerySet[Post]:
        if self.value() == "yes":
            return queryset.filter(observed_night__isnull=False)
        if self.value() == "no":
            return queryset.filter(observed_night__isnull=True)
        return queryset


def _author_label(user: Any, fallback: str | None = None) -> str:
    """ "Name Surname" of an account; without a name: ``fallback``, or the login if it is None."""
    full_name = f"{user.first_name} {user.last_name}".strip()
    if full_name:
        return full_name
    return str(user.get_username()) if fallback is None else fallback


@admin.register(Post)
class PostAdmin(TranslatedModelAdmin):
    list_display = (
        "title",
        "kind",
        "status",
        "published_at",
        "is_visible",
        "observed_night",
        "author_display",
        "author_name",
    )
    list_filter = ("kind", "status", ObservationFilter, "tags")
    list_select_related = ("author",)
    search_fields = ("title_sr", "title_en", "slug")
    date_hierarchy = "published_at"
    autocomplete_fields = ("tags",)
    inlines = (ObservationPhotoInline,)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "title",
                    "slug",
                    "kind",
                    "status",
                    "published_at",
                    "excerpt",
                    "body",
                    "cover",
                    "cover_alt",
                    "cover_credit",
                    "cover_license",
                    "cover_source_url",
                    "tags",
                )
            },
        ),
        (_("Author"), {"fields": ("author", "author_name")}),
        (_("Observation"), {"fields": ("observed_night",)}),
    )

    def get_form(
        self, request: HttpRequest, obj: Any | None = None, change: bool = False, **kwargs: Any
    ) -> type[ModelForm[Any]]:
        # formfield_for_foreignkey only gets the request: pass the edited post through it.
        request._post_admin_obj = obj  # type: ignore[attr-defined]
        return super().get_form(request, obj, change=change, **kwargs)

    def get_changeform_initial_data(self, request: HttpRequest) -> dict[str, Any]:
        """A new post is written by its creator by default (editable)."""
        initial = dict(super().get_changeform_initial_data(request))
        initial.setdefault("author", str(request.user.pk))
        return initial

    def formfield_for_foreignkey(
        self, db_field: models.ForeignKey[Any, Any], request: HttpRequest, **kwargs: Any
    ) -> ModelChoiceField[Any] | None:
        if db_field.name == "author":
            current = getattr(request, "_post_admin_obj", None)
            allowed = Q(is_active=True, is_staff=True)
            if current is not None and current.author_id is not None:
                allowed |= Q(pk=current.author_id)
            kwargs["queryset"] = (
                get_user_model()._default_manager.filter(allowed).order_by("last_name", "username")
            )
        field = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if db_field.name == "author" and field is not None:
            field.label_from_instance = _author_label  # type: ignore[method-assign,assignment]
        return field

    def formfield_for_dbfield(
        self, db_field: models.Field[Any, Any], request: HttpRequest, **kwargs: Any
    ) -> Field | None:
        if db_field.name.startswith("body_"):
            kwargs["widget"] = rich_text_widget()
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @admin.display(description=_("Author"), ordering="author__last_name")
    def author_display(self, obj: Post) -> str:
        """Name of the account author; never the login."""
        return _author_label(obj.author, fallback="—") if obj.author else "—"

    @admin.display(boolean=True, description=_("Visible on the site"))
    def is_visible(self, obj: Post) -> bool:
        return obj.is_visible
