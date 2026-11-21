from __future__ import annotations

from typing import Any

from django.core.validators import FileExtensionValidator
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _
from modeltranslation.utils import get_translation_fields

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
from apps.core.slugs import slug_base, unique_slug

EXCERPT_FALLBACK_LENGTH = 200
TAG_SLUG_BASE_LENGTH = 50


def post_cover_path(instance: models.Model, filename: str) -> str:
    """Upload path ``blog/<uuid4 hex>.<ext>`` (the original name is dropped)."""
    return random_image_path("blog", filename)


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


class Post(models.Model):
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
    author_name = models.CharField(_("Author"), max_length=120, blank=True)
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
    tags = models.ManyToManyField(Tag, blank=True, related_name="posts", verbose_name=_("Tags"))
    created_at = models.DateTimeField(_("Created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated"), auto_now=True)

    class Meta:
        verbose_name = _("Post")
        verbose_name_plural = _("Posts")
        ordering = ["-published_at", "-pk"]
        indexes = [models.Index(fields=["status", "published_at"], name="blog_post_status_pub_idx")]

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
            self.slug = unique_slug(Post, base, self.pk)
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
