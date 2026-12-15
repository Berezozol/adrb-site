from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import PurePosixPath
from typing import Any

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

from apps.core.images import (
    PHOTO_EXTENSIONS,
    delete_file_after_commit,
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

from .formatting import format_time_range, format_weekdays
from .weekdays import Weekday

__all__ = [
    "HistorySection",
    "Meeting",
    "OpeningHours",
    "Person",
    "PriceItem",
    "Telescope",
    "Weekday",
    "society_photo_path",
]


def society_photo_path(instance: models.Model, filename: str) -> str:
    """Upload path ``society/<people|telescopes>/<uuid4 hex>.<ext>`` (original name dropped)."""
    folder = "people" if isinstance(instance, Person) else "telescopes"
    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower().lstrip(".")
    name = uuid.uuid4().hex
    return f"society/{folder}/{name}.{extension}" if extension else f"society/{folder}/{name}"


def _photo_field() -> models.ImageField:
    return models.ImageField(
        _("Photo"),
        upload_to=society_photo_path,
        blank=True,
        width_field="photo_width",
        height_field="photo_height",
        validators=[
            FileExtensionValidator(PHOTO_EXTENSIONS),
            validate_photo_size,
            validate_photo_image,
        ],
        help_text=_("JPG, PNG or WebP, up to 5 MB."),
    )


def _clean_photo_credit(obj: Person | Telescope) -> None:
    """Authorship rules of the photo (6.2): errors go to the author and source fields."""
    errors = validate_photo_credit(
        bool(obj.photo),
        obj.photo_credit,
        obj.photo_license,
        obj.photo_source_url,
        prefix="photo_",
    )
    if errors:
        raise ValidationError(errors)


class HistorySection(models.Model):
    """A section of the society's history (plain text; paragraphs separated by a blank line)."""

    objects: models.Manager[HistorySection] = models.Manager()

    title = models.CharField(_("Title"), max_length=200)
    body = models.TextField(_("Text"))
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("History section")
        verbose_name_plural = _("History sections")
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return str(self.title)


class Person(models.Model):
    """A founder, president or board member."""

    objects: models.Manager[Person] = models.Manager()

    class Role(models.TextChoices):
        FOUNDER = "founder", _("Founder")
        PRESIDENT = "president", _("President")
        BOARD = "board", _("Board member")

    name = models.CharField(_("Name"), max_length=200)
    role = models.CharField(_("Role"), max_length=20, choices=Role.choices)
    year_from = models.PositiveSmallIntegerField(
        _("Year from"),
        null=True,
        blank=True,
        validators=[MinValueValidator(1000), MaxValueValidator(2100)],
        help_text=_("For a founder: years of life. For a president or board member: term."),
    )
    year_to = models.PositiveSmallIntegerField(
        _("Year to"),
        null=True,
        blank=True,
        validators=[MinValueValidator(1000), MaxValueValidator(2100)],
    )
    bio = models.TextField(_("Biography"), blank=True)
    photo = _photo_field()
    photo_width = models.PositiveIntegerField(null=True, editable=False)
    photo_height = models.PositiveIntegerField(null=True, editable=False)
    photo_credit = credit_field()
    photo_license = license_field()
    photo_source_url = source_url_field()
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Person")
        verbose_name_plural = _("People")
        ordering = ["order", "year_from", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(year_from__isnull=True)
                | Q(year_to__isnull=True)
                | Q(year_to__gte=models.F("year_from")),
                name="society_person_years_order",
                violation_error_message=_("The end year cannot be earlier than the start year."),
            )
        ]

    def __str__(self) -> str:
        return str(self.name)

    def save(self, *args: Any, **kwargs: Any) -> None:
        old_name = stored_photo_name(self)
        sanitize_photo_upload(self)
        super().save(*args, **kwargs)
        if old_name and old_name != (self.photo.name or ""):
            delete_file_after_commit(self.photo.storage, old_name)

    def clean(self) -> None:
        super().clean()
        _clean_photo_credit(self)

    @property
    def photo_attribution(self) -> PhotoAttribution | None:
        """Author and licence of the photo; ``None`` without an author."""
        return build_attribution(self.photo_credit, self.photo_license, self.photo_source_url)

    @property
    def years_label(self) -> str:
        """Years as "1934–1946", "since 2020", "until 1946" or an empty string."""
        if self.year_from is not None and self.year_to is not None:
            return f"{self.year_from}–{self.year_to}"
        if self.year_from is not None:
            return gettext("since %(year)s") % {"year": self.year_from}
        if self.year_to is not None:
            return gettext("until %(year)s") % {"year": self.year_to}
        return ""


class Telescope(models.Model):
    """A telescope of the society."""

    objects: models.Manager[Telescope] = models.Manager()

    class Kind(models.TextChoices):
        REFRACTOR = "refractor", _("Refractor")
        REFLECTOR = "reflector", _("Reflector")
        CATADIOPTRIC = "catadioptric", _("Catadioptric")
        OTHER = "other", _("Other")

    class Location(models.TextChoices):
        OBSERVATORY = "observatory", _("Observatory")
        PORTABLE = "portable", _("Portable")

    name = models.CharField(_("Name"), max_length=200)
    kind = models.CharField(_("Type"), max_length=20, choices=Kind.choices, default=Kind.OTHER)
    aperture_mm = models.PositiveSmallIntegerField(
        _("Aperture (mm)"), null=True, blank=True, validators=[MinValueValidator(1)]
    )
    focal_length_mm = models.PositiveIntegerField(
        _("Focal length (mm)"), null=True, blank=True, validators=[MinValueValidator(1)]
    )
    mount = models.CharField(_("Mount"), max_length=120, blank=True)
    year = models.PositiveSmallIntegerField(
        _("Year"),
        null=True,
        blank=True,
        validators=[MinValueValidator(1600), MaxValueValidator(2100)],
        help_text=_("Year of manufacture or acquisition."),
    )
    location = models.CharField(
        _("Location"), max_length=20, choices=Location.choices, default=Location.OBSERVATORY
    )
    is_public = models.BooleanField(
        _("Used at public observations"),
        default=True,
        help_text=_("Shown with a mark on the telescopes page."),
    )
    description = models.TextField(_("Description"), blank=True)
    photo = _photo_field()
    photo_width = models.PositiveIntegerField(null=True, editable=False)
    photo_height = models.PositiveIntegerField(null=True, editable=False)
    photo_credit = credit_field()
    photo_license = license_field()
    photo_source_url = source_url_field()
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Telescope")
        verbose_name_plural = _("Telescopes")
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return str(self.name)

    def save(self, *args: Any, **kwargs: Any) -> None:
        old_name = stored_photo_name(self)
        sanitize_photo_upload(self)
        super().save(*args, **kwargs)
        if old_name and old_name != (self.photo.name or ""):
            delete_file_after_commit(self.photo.storage, old_name)

    def clean(self) -> None:
        super().clean()
        _clean_photo_credit(self)

    @property
    def photo_attribution(self) -> PhotoAttribution | None:
        """Author and licence of the photo; ``None`` without an author."""
        return build_attribution(self.photo_credit, self.photo_license, self.photo_source_url)

    @property
    def focal_ratio(self) -> Decimal | None:
        """Focal ratio (focal length / aperture), rounded half up to 0.1; None if unknown."""
        if not self.aperture_mm or not self.focal_length_mm:
            return None
        ratio = Decimal(self.focal_length_mm) / Decimal(self.aperture_mm)
        return ratio.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


class PriceItem(models.Model):
    """A price list entry. Amounts are whole dinars; 0 means free."""

    objects: models.Manager[PriceItem] = models.Manager()

    class Category(models.TextChoices):
        OBSERVATORY = "observatory", _("Observatory")
        PLANETARIUM = "planetarium", _("Planetarium")
        GROUPS = "groups", _("Groups")
        MEMBERSHIP = "membership", _("Membership")

    category = models.CharField(_("Category"), max_length=20, choices=Category.choices)
    name = models.CharField(_("Name"), max_length=200)
    price_rsd = models.PositiveIntegerField(_("Price (RSD)"), help_text=_("0 means free."))
    unit = models.CharField(_("Unit"), max_length=100, blank=True)
    note = models.CharField(_("Note"), max_length=300, blank=True)
    valid_from = models.DateField(_("Valid from"), null=True, blank=True)
    valid_until = models.DateField(
        _("Valid until"), null=True, blank=True, help_text=_("The last day the price applies.")
    )
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Price")
        verbose_name_plural = _("Prices")
        ordering = ["order", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_from__isnull=True)
                | Q(valid_until__isnull=True)
                | Q(valid_until__gte=models.F("valid_from")),
                name="society_priceitem_valid_range",
                violation_error_message=_("The end date cannot be earlier than the start date."),
            )
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_category_display()})"

    def is_active_on(self, day: date) -> bool:
        """True if the price applies on ``day`` (both bounds are inclusive and optional)."""
        return (self.valid_from is None or self.valid_from <= day) and (
            self.valid_until is None or day <= self.valid_until
        )


class OpeningHours(models.Model):
    """Opening hours of a venue on some weekdays, optionally for one season only."""

    objects: models.Manager[OpeningHours] = models.Manager()

    class Venue(models.TextChoices):
        OBSERVATORY = "observatory", _("Observatory")
        PLANETARIUM = "planetarium", _("Planetarium")

    class Season(models.TextChoices):
        ALL_YEAR = "all", _("All year")
        WINTER = "winter", _("Winter")
        SUMMER = "summer", _("Summer")

    venue = models.CharField(_("Venue"), max_length=20, choices=Venue.choices)
    weekdays = ArrayField(
        models.PositiveSmallIntegerField(choices=Weekday.choices),
        size=7,
        verbose_name=_("Days of the week"),
    )
    opens_at = models.TimeField(_("Opens at"))
    closes_at = models.TimeField(
        _("Closes at"), null=True, blank=True, help_text=_("Leave empty if unknown.")
    )
    season = models.CharField(
        _("Season"),
        max_length=10,
        choices=Season.choices,
        default=Season.ALL_YEAR,
        help_text=_("Summer is the period when daylight saving time is in effect."),
    )
    note = models.CharField(_("Note"), max_length=300, blank=True)
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Opening hours")
        verbose_name_plural = _("Opening hours")
        ordering = ["order", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(closes_at__isnull=True) | Q(closes_at__gt=models.F("opens_at")),
                name="society_openinghours_closes_after_opens",
                violation_error_message=_("The closing time must be later than the opening time."),
            )
        ]

    def __str__(self) -> str:
        return (
            f"{self.get_venue_display()}: {format_weekdays(self.weekdays or [])} "
            f"{format_time_range(self.opens_at, self.closes_at)}"
        )

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.weekdays = sorted(self.weekdays)
        super().save(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        days = list(self.weekdays or [])
        if not days:
            raise ValidationError({"weekdays": _("Choose at least one day.")})
        if any(day not in Weekday.values for day in days):
            raise ValidationError({"weekdays": _("Days must be numbered 1 to 7.")})
        if len(set(days)) != len(days):
            raise ValidationError({"weekdays": _("Days must not repeat.")})


class Meeting(models.Model):
    """A regular meeting of the society (free-text recurrence; dated events are stage 3)."""

    objects: models.Manager[Meeting] = models.Manager()

    name = models.CharField(_("Name"), max_length=200)
    recurrence = models.CharField(
        _("Recurrence"),
        max_length=200,
        help_text=_("For example: every first Monday of the month."),
    )
    starts_at = models.TimeField(_("Starts at"), null=True, blank=True)
    location = models.CharField(_("Place"), max_length=200, blank=True)
    description = models.TextField(_("Description"), blank=True)
    order = models.PositiveSmallIntegerField(_("Order"), default=0)

    class Meta:
        verbose_name = _("Meeting")
        verbose_name_plural = _("Meetings")
        ordering = ["order", "pk"]

    def __str__(self) -> str:
        return str(self.name)


@receiver(post_delete, sender=Person)
@receiver(post_delete, sender=Telescope)
def delete_photo_file(
    sender: type[models.Model], instance: Person | Telescope, **kwargs: Any
) -> None:
    """Remove the photo file after a record is deleted (also by bulk deletes in the admin)."""
    delete_file_after_commit(instance.photo.storage, instance.photo.name or "")
