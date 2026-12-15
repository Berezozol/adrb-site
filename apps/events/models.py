from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, URLValidator
from django.db import models
from django.db.models import F, Q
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

from .formatting import format_event_when

SUMMARY_FALLBACK_LENGTH = 200
RESERVED_SLUGS = frozenset({"arhiva"})
# Changing any of these tells subscribed calendars that the event was updated (RFC 5545).
SEQUENCE_FIELDS = ("starts_at", "ends_at", "status", "location_sr", "location_en")


def event_cover_path(instance: models.Model, filename: str) -> str:
    """Upload path ``events/<uuid4 hex>.<ext>`` (the original name is dropped)."""
    return random_image_path("events", filename)


def validate_event_slug(value: str) -> None:
    """Reject slugs that would shadow a fixed address (the archive page)."""
    if value in RESERVED_SLUGS:
        raise ValidationError(_("This address is reserved."), code="reserved_slug")


def _make_slug(event: Event) -> str:
    """``<title>-<local start date>``; ``-2``, ``-3`` ... if taken."""
    title = str(getattr(event, "title_sr", "") or getattr(event, "title_en", "") or "")
    slug = f"{slug_base(title, 'event')}-{event.starts_at.astimezone(BELGRADE):%Y-%m-%d}"
    return unique_slug(Event, slug, event.pk)


class Event(models.Model):
    """A dated event of the society: lecture, course, observation, weekend, assembly."""

    objects: models.Manager[Event] = models.Manager()

    class Kind(models.TextChoices):
        COURSE = "course", _("Course")
        LECTURE = "lecture", _("Lecture")
        OBSERVATION = "observation", _("Observation")
        WEEKEND = "weekend", _("Astronomy weekend")
        ASSEMBLY = "assembly", _("General assembly")
        OTHER = "other", _("Other")

    class Status(models.TextChoices):
        DRAFT = "draft", _("Draft")
        PUBLISHED = "published", _("Published")
        CANCELLED = "cancelled", _("Cancelled")

    title = models.CharField(_("Title"), max_length=200)
    slug = models.SlugField(
        _("Address"),
        max_length=120,
        unique=True,
        blank=True,
        validators=[validate_event_slug],
        help_text=_("Leave empty to fill it in from the title and the date."),
    )
    kind = models.CharField(_("Type"), max_length=20, choices=Kind.choices)
    status = models.CharField(
        _("Status"), max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    starts_at = models.DateTimeField(_("Starts at"))
    ends_at = models.DateTimeField(
        _("Ends at"), help_text=_("If the end is unknown, enter an approximate one.")
    )
    location = models.CharField(
        _("Place"),
        max_length=200,
        blank=True,
        help_text=_("Leave empty to use the address of the society."),
    )
    price_rsd = models.PositiveIntegerField(
        _("Price (RSD)"), null=True, blank=True, help_text=_("Empty: not shown. 0 means free.")
    )
    price_note = models.CharField(_("Price note"), max_length=200, blank=True)
    registration_url = models.URLField(
        _("Registration link"),
        blank=True,
        validators=[URLValidator(schemes=["http", "https"])],
    )
    summary = models.CharField(
        _("Short summary"),
        max_length=300,
        blank=True,
        help_text=_("Shown on cards, in search results and in calendars."),
    )
    description = models.TextField(_("Description"), blank=True)
    cover = models.ImageField(
        _("Cover"),
        upload_to=event_cover_path,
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
    uid = models.UUIDField(_("Calendar ID"), default=uuid.uuid4, unique=True, editable=False)
    sequence = models.PositiveIntegerField(_("Revision"), default=0, editable=False)
    created_at = models.DateTimeField(_("Created"), auto_now_add=True)
    updated_at = models.DateTimeField(_("Updated"), auto_now=True)

    class Meta:
        verbose_name = _("Event")
        verbose_name_plural = _("Events")
        ordering = ["starts_at", "pk"]
        indexes = [
            models.Index(fields=["status", "starts_at"], name="events_event_status_start_idx")
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(ends_at__gt=F("starts_at")),
                name="events_event_ends_after_starts",
                violation_error_message=_("The end must be later than the start."),
            )
        ]

    def __str__(self) -> str:
        return str(self.title)

    def save(self, *args: Any, **kwargs: Any) -> None:
        changed: set[str] = set()
        for field in get_translation_fields("description"):
            value = getattr(self, field)
            if value:
                clean = sanitize_html(value)
                if clean != value:
                    setattr(self, field, clean)
                    changed.add(field)
        if not self.slug:
            self.slug = _make_slug(self)
            changed.add("slug")
        if self._state.adding:
            self.sequence = 0
        else:
            stored = Event.objects.filter(pk=self.pk).values(*SEQUENCE_FIELDS).first()
            if stored is not None and any(
                stored[name] != getattr(self, name) for name in SEQUENCE_FIELDS
            ):
                self.sequence += 1
                changed.add("sequence")
        old_cover = stored_photo_name(self, "cover")
        sanitize_photo_upload(self, "cover")
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, *changed}
        super().save(*args, **kwargs)
        if old_cover and old_cover != (self.cover.name or ""):
            delete_file_after_commit(self.cover.storage, old_cover)

    def get_absolute_url(self) -> str:
        return reverse("events:detail", kwargs={"slug": self.slug})

    def clean(self) -> None:
        super().clean()
        errors = validate_photo_credit(
            bool(self.cover),
            self.cover_credit,
            self.cover_license,
            self.cover_source_url,
            prefix="cover_",
        )
        if errors:
            raise ValidationError(errors)

    @property
    def cover_attribution(self) -> PhotoAttribution | None:
        """Author and licence of the cover; ``None`` without an author."""
        return build_attribution(self.cover_credit, self.cover_license, self.cover_source_url)

    # --- derived values --------------------------------------------------------------------

    @property
    def when_label(self) -> str:
        """Date and time interval in Belgrade time, in the active language."""
        return format_event_when(self.starts_at, self.ends_at)

    @property
    def summary_text(self) -> str:
        """The summary, or the start of the description without markup if there is no summary."""
        summary = str(self.summary or "")
        if summary:
            return summary
        return Truncator(plain_text(str(self.description or ""))).chars(SUMMARY_FALLBACK_LENGTH)

    @property
    def safe_registration_url(self) -> str:
        """The registration link if its scheme is http or https, otherwise an empty string."""
        url = str(self.registration_url or "")
        return url if urlsplit(url).scheme.lower() in {"http", "https"} else ""

    @property
    def is_upcoming(self) -> bool:
        """True until the event ends."""
        return self.ends_at > timezone.now()

    @property
    def shows_calendar_links(self) -> bool:
        """Calendar buttons are shown for published events that have not ended."""
        return self.status == self.Status.PUBLISHED and self.is_upcoming


@receiver(post_delete, sender=Event)
def delete_cover_file(sender: type[models.Model], instance: Event, **kwargs: Any) -> None:
    """Remove the cover file after an event is deleted (also by bulk deletes in the admin)."""
    delete_file_after_commit(instance.cover.storage, instance.cover.name or "")
