"""Cached raw photos of the Mars rovers (the newest full frames, as received from the Mars API)."""

from __future__ import annotations

from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.db.models import Q
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _

from apps.core.images import delete_file_after_commit

from .sources.mars_api import ROVERS

__all__ = ["MarsPhoto", "Rover", "mars_preview_path", "mars_preview_small_path"]


class Rover(models.TextChoices):
    PERSEVERANCE = "perseverance", _("Perseverance")
    CURIOSITY = "curiosity", _("Curiosity")


def _check_rovers() -> None:
    """The client's rover list and the model choices must not drift apart."""
    if tuple(Rover.values) != ROVERS:
        raise ImproperlyConfigured("apps.mars: ROVERS and Rover choices differ")


_check_rovers()


def mars_preview_path(instance: MarsPhoto, filename: str) -> str:
    """Preview path ``mars/<rover>/<api_id>.webp``: built from the data, never from a URL."""
    return f"mars/{instance.rover}/{instance.api_id}.webp"


def mars_preview_small_path(instance: MarsPhoto, filename: str) -> str:
    """Small preview path ``mars/<rover>/<api_id>-400.webp``."""
    return f"mars/{instance.rover}/{instance.api_id}-400.webp"


class MarsPhoto(models.Model):
    """One raw frame of a rover plus its locally stored preview (written by refresh_mars)."""

    objects: models.Manager[MarsPhoto] = models.Manager()

    api_id = models.PositiveIntegerField(_("API id"), unique=True)
    rover = models.CharField(_("Rover"), max_length=20, choices=Rover.choices)
    sol = models.PositiveIntegerField(_("Sol"))
    earth_date = models.DateField(_("Earth date"))
    taken_at = models.DateTimeField(_("Taken at"), help_text=_("Time of the shot (UTC)."))
    camera_code = models.CharField(_("Camera code"), max_length=40)
    camera_name = models.CharField(_("Camera"), max_length=200)
    credit = models.CharField(_("Credit"), max_length=300)
    image_url = models.URLField(
        _("Preview source"),
        max_length=1000,
        help_text=_("Address the preview is downloaded from."),
    )
    full_image_url = models.URLField(_("Full image"), max_length=1000)
    source_link = models.URLField(_("Source page"), max_length=1000, blank=True)
    preview = models.ImageField(
        _("Preview"), upload_to=mars_preview_path, max_length=200, blank=True
    )
    preview_small = models.ImageField(
        _("Small preview"), upload_to=mars_preview_small_path, max_length=200, blank=True
    )
    preview_width = models.PositiveSmallIntegerField(_("Preview width"), null=True, blank=True)
    preview_height = models.PositiveSmallIntegerField(_("Preview height"), null=True, blank=True)
    is_hidden = models.BooleanField(
        _("Hidden"),
        default=False,
        help_text=_("A hidden photo is not shown on the site and its preview is not downloaded."),
    )
    fetched_at = models.DateTimeField(
        _("Fetched at"), help_text=_("The last successful response that contained the photo (UTC).")
    )

    class Meta:
        verbose_name = _("Mars photo")
        verbose_name_plural = _("Mars photos")
        ordering = ["rover", "-sol", "-taken_at", "-api_id"]
        indexes = [
            models.Index(
                fields=["rover", "-sol", "-taken_at", "-api_id"], name="mars_photo_rover_order_ix"
            )
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(credit=""), name="mars_photo_credit_nonempty"),
            models.CheckConstraint(
                condition=Q(rover__in=[value for value, _label in Rover.choices]),
                name="mars_photo_rover_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(preview="", preview_width__isnull=True, preview_height__isnull=True)
                    | (
                        ~Q(preview="")
                        & Q(preview_width__isnull=False, preview_height__isnull=False)
                    )
                ),
                name="mars_photo_preview_dims",
            ),
            models.CheckConstraint(
                condition=Q(preview_small="") | ~Q(preview=""),
                name="mars_photo_small_needs_preview",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.rover} {self.api_id} sol {self.sol} {self.camera_code}"

    @property
    def has_preview(self) -> bool:
        return bool(self.preview)

    @property
    def nasa_url(self) -> str:
        """The photo page on the NASA website: only an http(s) link from the source is used."""
        if self.source_link.startswith(("https://", "http://")):
            return self.source_link
        return ""


@receiver(post_delete, sender=MarsPhoto)
def delete_preview_file(sender: type[MarsPhoto], instance: MarsPhoto, **kwargs: object) -> None:
    """Remove both preview files once the deleting transaction commits."""
    delete_file_after_commit(instance.preview.storage, instance.preview.name or "")
    delete_file_after_commit(instance.preview_small.storage, instance.preview_small.name or "")
