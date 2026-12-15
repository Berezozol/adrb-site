from __future__ import annotations

from datetime import date
from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _
from modeltranslation.utils import get_translation_fields

from apps.core.dates import BELGRADE
from apps.core.html import plain_text, sanitize_html
from apps.core.images import (
    PHOTO_EXTENSIONS,
    delete_file_after_commit,
    random_image_path,
    sanitize_photo_upload,
    stored_photo_name,
    validate_photo_image,
    validate_photo_size,
)
from apps.core.licenses import (
    PhotoAttribution,
    credit_field,
    license_field,
    source_url_field,
    validate_photo_credit,
)
from apps.core.licenses import photo_attribution as build_attribution
from apps.core.slugs import slug_base, unique_slug

EXCERPT_FALLBACK_LENGTH = 200
TAG_SLUG_BASE_LENGTH = 50
OBSERVATION_PHOTOS_MAX = 12
# Earliest observing night that can be entered (before the first photographs of the sky).
OBSERVED_NIGHT_MIN = date(1900, 1, 1)
# Addresses that belong to fixed pages under ``blog/``: no post may take them.
RESERVED_POST_SLUGS = frozenset({"posmatranja"})


def post_cover_path(instance: models.Model, filename: str) -> str:
    """Upload path ``blog/<uuid4 hex>.<ext>`` (the original name is dropped)."""
    return random_image_path("blog", filename)


def observation_photo_path(instance: models.Model, filename: str) -> str:
    """Upload path ``blog/observations/<uuid4 hex>.<ext>`` (the original name is dropped)."""
    return random_image_path("blog/observations", filename)


def _unique_post_slug(base: str, pk: object | None) -> str:
    """A free slug for a post; reserved addresses are skipped (``posmatranja-2``)."""
    candidate = unique_slug(Post, base, pk)
    number = 2
    while candidate in RESERVED_POST_SLUGS:
        candidate = unique_slug(Post, f"{base}-{number}", pk)
        number += 1
    return candidate


class Tag(models.Model):
    """A topic label of blog posts."""

    objects: models.Manager[Tag] = models.Manager()

    name = models.CharField(_("Name"), max_length=60)
    slug = models.SlugField(
        _("Address"),
        max_length=60,
        unique=True,
        blank=True,
        help_text=_("Leave empty to fill it in from the name."),
    )

    class Meta:
        verbose_name = _("Tag")
        verbose_name_plural = _("Tags")
        ordering = ["slug"]

    def __str__(self) -> str:
        return str(self.name)

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self.slug:
            base = slug_base(
                str(getattr(self, "name_sr", "") or getattr(self, "name_en", "") or ""),
                "tag",
                TAG_SLUG_BASE_LENGTH,
            )
            self.slug = unique_slug(Tag, base, self.pk)
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "slug"}
        super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("blog:tag", kwargs={"slug": self.slug})


class Post(models.Model):  # type: ignore[django-manager-missing]
    """A news item or a blog post."""

    objects: models.Manager[Post] = models.Manager()

    class Kind(models.TextChoices):
        NEWS = "news", _("News")
        BLOG = "blog", _("Blog")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")

    title = models.CharField(_("Title"), max_length=200)
    slug = models.SlugField(
        _("Address"),
        max_length=120,
        unique=True,
        blank=True,
        help_text=_("Leave empty to fill it in from the title."),
    )
    kind = models.CharField(_("Type"), max_length=10, choices=Kind.choices, default=Kind.NEWS)
    status = models.CharField(
        _("Status"), max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    published_at = models.DateTimeField(
        _("Published at"),
        default=timezone.now,
        help_text=_("A post with a future date appears on the site when that time comes."),
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="blog_posts",
        verbose_name=_("Author"),
    )
    author_name = models.CharField(
        _("Guest author"),
        max_length=120,
        blank=True,
        help_text=_("Only for an author without an account on the site."),
    )
    observed_night = models.DateField(
        _("Observing night"),
        null=True,
        blank=True,
        help_text=_("The date of the evening of the observing; the night ends the next morning."),
    )
    excerpt = models.CharField(
        _("Short summary"),
        max_length=300,
        blank=True,
        help_text=_("Shown on cards and in search results."),
    )
    body = models.TextField(_("Text"))
    cover = models.ImageField(
        _("Cover"),
        upload_to=post_cover_path,
        blank=True,
        width_field="cover_width",
        height_field="cover_height",
        validators=[
            FileExtensionValidator(PHOTO_EXTENSIONS),
            validate_photo_size,
            validate_photo_image,
        ],
        help_text=_("JPG, PNG or WebP, up to 5 MB."),
    )
    cover_width = models.PositiveIntegerField(null=True, editable=False)
    cover_height = models.PositiveIntegerField(null=True, editable=False)
    cover_alt = models.CharField(
        _("Cover description"),
        max_length=200,
        blank=True,
        help_text=_("For screen readers. Leave empty if the picture is only decoration."),
    )
    cover_credit = credit_field()
    cover_license = license_field()
    cover_source_url = source_url_field()
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts", verbose_name=_("Tags"))
    created_at = models.DateTimeField(_("Created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated"), auto_now=True)

    class Meta:
        verbose_name = _("Post")
        verbose_name_plural = _("Posts")
        ordering = ["-published_at", "-pk"]
        indexes = [
            models.Index(fields=["status", "published_at"], name="blog_post_status_pub_idx"),
            models.Index(fields=["observed_night"], name="blog_post_observed_night_idx"),
        ]

    def __str__(self) -> str:
        return str(self.title)

    def save(self, *args: Any, **kwargs: Any) -> None:
        changed: set[str] = set()
        for field in get_translation_fields("body"):
            value = getattr(self, field)
            if value:
                clean = sanitize_html(value)
                if clean != value:
                    setattr(self, field, clean)
                    changed.add(field)
        if not self.slug:
            base = slug_base(
                str(getattr(self, "title_sr", "") or getattr(self, "title_en", "") or ""), "post"
            )
            self.slug = _unique_post_slug(base, self.pk)
            changed.add("slug")
        old_cover = stored_photo_name(self, "cover")
        sanitize_photo_upload(self, "cover")
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, *changed}
        super().save(*args, **kwargs)
        if old_cover and old_cover != (self.cover.name or ""):
            delete_file_after_commit(self.cover.storage, old_cover)

    def get_absolute_url(self) -> str:
        return reverse("blog:detail", kwargs={"slug": self.slug})

    def clean(self) -> None:
        super().clean()
        errors: dict[str, ValidationError] = {}
        night = self.observed_night
        if night is not None:
            today = timezone.now().astimezone(BELGRADE).date()
            if night > today:
                errors["observed_night"] = ValidationError(
                    _("The observing night cannot be in the future."),
                    code="observed_night_future",
                )
            elif night < OBSERVED_NIGHT_MIN:
                errors["observed_night"] = ValidationError(
                    _("The observing night is too early."), code="observed_night_too_early"
                )
        if self.author_id is not None and any(
            getattr(self, field) for field in get_translation_fields("author_name")
        ):
            errors["author"] = ValidationError(
                _("Choose an author with an account or enter a guest author, not both."),
                code="author_conflict",
            )
        if self.slug in RESERVED_POST_SLUGS:
            errors["slug"] = ValidationError(
                _("This address is reserved for a page of the site."), code="slug_reserved"
            )
        errors.update(
            validate_photo_credit(
                bool(self.cover),
                self.cover_credit,
                self.cover_license,
                self.cover_source_url,
                prefix="cover_",
            )
        )
        if errors:
            raise ValidationError(errors)

    @property
    def cover_attribution(self) -> PhotoAttribution | None:
        """Author and licence of the cover; ``None`` without an author."""
        return build_attribution(self.cover_credit, self.cover_license, self.cover_source_url)

    @property
    def excerpt_text(self) -> str:
        """The summary, or the start of the text without markup if there is no summary."""
        excerpt = str(self.excerpt or "")
        if excerpt:
            return excerpt
        return Truncator(plain_text(str(self.body or ""))).chars(EXCERPT_FALLBACK_LENGTH)

    @property
    def is_visible(self) -> bool:
        """Published and its publication time has come."""
        return self.status == self.Status.PUBLISHED and self.published_at <= timezone.now()


@receiver(post_delete, sender=Post)
def delete_cover_file(sender: type[models.Model], instance: Post, **kwargs: Any) -> None:
    """Remove the cover file after a post is deleted (also by bulk deletes in the admin)."""
    delete_file_after_commit(instance.cover.storage, instance.cover.name or "")


class ObservationPhoto(models.Model):
    """A photograph of a post about an observing (a post can have up to 12)."""

    objects: models.Manager[ObservationPhoto] = models.Manager()

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="observation_photos",
        verbose_name=_("Post"),
    )
    image = models.ImageField(
        _("Photo"),
        upload_to=observation_photo_path,
        width_field="image_width",
        height_field="image_height",
        validators=[
            FileExtensionValidator(PHOTO_EXTENSIONS),
            validate_photo_size,
            validate_photo_image,
        ],
        help_text=_("JPG, PNG or WebP, up to 5 MB."),
    )
    image_width = models.PositiveIntegerField(null=True, editable=False)
    image_height = models.PositiveIntegerField(null=True, editable=False)
    caption = models.CharField(_("Caption"), max_length=300, blank=True)
    alt = models.CharField(
        _("Description for screen readers"),
        max_length=200,
        help_text=_("What is in the picture, in one sentence."),
    )
    credit = models.CharField(_("Photo by"), max_length=120)
    license = license_field()
    source_url = source_url_field()
    sort_order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Observation photo")
        verbose_name_plural = _("Observation photos")
        ordering = ["sort_order", "pk"]
        indexes = [models.Index(fields=["post", "sort_order"], name="blog_obsphoto_post_order_idx")]

    def __str__(self) -> str:
        return str(self.caption or self.alt or self.credit)

    def save(self, *args: Any, **kwargs: Any) -> None:
        old_image = stored_photo_name(self, "image")
        sanitize_photo_upload(self, "image")
        super().save(*args, **kwargs)
        if old_image and old_image != (self.image.name or ""):
            delete_file_after_commit(self.image.storage, old_image)

    def clean(self) -> None:
        super().clean()
        errors = validate_photo_credit(
            bool(self.image), self.credit, self.license, self.source_url, prefix=""
        )
        # An empty author is already reported by the required field itself.
        errors.pop("credit", None)
        if errors:
            raise ValidationError(errors)

    @property
    def attribution(self) -> PhotoAttribution | None:
        """Author and licence of the photo; ``None`` without an author."""
        return build_attribution(self.credit, self.license, self.source_url)


@receiver(post_delete, sender=ObservationPhoto)
def delete_observation_photo_file(
    sender: type[models.Model], instance: ObservationPhoto, **kwargs: Any
) -> None:
    """Remove the file after a photo is deleted (also by a cascade from its post)."""
    delete_file_after_commit(instance.image.storage, instance.image.name or "")
