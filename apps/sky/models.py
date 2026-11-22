"""Cached forecasts of external weather sources: a snapshot of one response + its points."""

from __future__ import annotations

from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

__all__ = ["ForecastPoint", "ForecastSnapshot"]


class ForecastSnapshot(models.Model):
    """One received (or re-confirmed) response of a forecast source."""

    objects: models.Manager[ForecastSnapshot] = models.Manager()

    class Source(models.TextChoices):
        # Labels are product names and are not translated.
        SEVENTIMER = "7timer", "7Timer"
        OPEN_METEO = "open-meteo", "Open-Meteo"

    source = models.CharField(_("Source"), max_length=20, choices=Source.choices)
    fetched_at = models.DateTimeField(
        _("Fetched at"), help_text=_("Time of the last successful fetch or confirmation (UTC).")
    )
    issued_at = models.DateTimeField(
        _("Issued at"),
        null=True,
        blank=True,
        help_text=_("Model run time reported by the source, if any."),
    )
    content_hash = models.CharField(_("Content hash"), max_length=64)
    raw = models.JSONField(_("Raw response"))

    class Meta:
        verbose_name = _("Forecast snapshot")
        verbose_name_plural = _("Forecast snapshots")
        ordering = ["-fetched_at", "-pk"]
        indexes = [
            models.Index(
                fields=["source", "-fetched_at"],
                name="sky_snapshot_source_fetched_ix",
            )
        ]

    def __str__(self) -> str:
        return f"{self.get_source_display()} {self.fetched_at:%Y-%m-%d %H:%M}Z"


class ForecastPoint(models.Model):
    """One normalised forecast value set for an instant (UTC)."""

    objects: models.Manager[ForecastPoint] = models.Manager()

    class PrecipitationType(models.TextChoices):
        NONE = "none", _("none")
        RAIN = "rain", _("rain")
        SNOW = "snow", _("snow")
        FREEZING_RAIN = "frzr", _("freezing rain")
        ICE_PELLETS = "icep", _("ice pellets")

    snapshot = models.ForeignKey(
        ForecastSnapshot,
        on_delete=models.CASCADE,
        related_name="points",
        verbose_name=_("Snapshot"),
    )
    time = models.DateTimeField(_("Time"))
    cloud_cover = models.PositiveSmallIntegerField(_("Cloud cover, %"), null=True, blank=True)
    cloud_low = models.PositiveSmallIntegerField(_("Low clouds, %"), null=True, blank=True)
    cloud_mid = models.PositiveSmallIntegerField(_("Middle clouds, %"), null=True, blank=True)
    cloud_high = models.PositiveSmallIntegerField(_("High clouds, %"), null=True, blank=True)
    precipitation_mm = models.DecimalField(
        _("Precipitation, mm"), max_digits=5, decimal_places=1, null=True, blank=True
    )
    precipitation_type = models.CharField(
        _("Precipitation type"), max_length=10, choices=PrecipitationType.choices, blank=True
    )
    wind_speed = models.DecimalField(
        _("Wind speed, m/s"), max_digits=4, decimal_places=1, null=True, blank=True
    )
    seeing = models.PositiveSmallIntegerField(_("Seeing (1 is best)"), null=True, blank=True)
    transparency = models.PositiveSmallIntegerField(
        _("Transparency (1 is best)"), null=True, blank=True
    )

    class Meta:
        verbose_name = _("Forecast point")
        verbose_name_plural = _("Forecast points")
        ordering = ["time"]
        constraints = [
            models.UniqueConstraint(
                fields=["snapshot", "time"], name="sky_forecastpoint_unique_time"
            ),
            models.CheckConstraint(
                condition=(
                    (Q(cloud_cover__isnull=True) | Q(cloud_cover__lte=100))
                    & (Q(cloud_low__isnull=True) | Q(cloud_low__lte=100))
                    & (Q(cloud_mid__isnull=True) | Q(cloud_mid__lte=100))
                    & (Q(cloud_high__isnull=True) | Q(cloud_high__lte=100))
                ),
                name="sky_forecastpoint_cloud_range",
            ),
            models.CheckConstraint(
                condition=Q(seeing__isnull=True) | Q(seeing__gte=1, seeing__lte=8),
                name="sky_forecastpoint_seeing_range",
            ),
            models.CheckConstraint(
                condition=Q(transparency__isnull=True)
                | Q(transparency__gte=1, transparency__lte=8),
                name="sky_forecastpoint_transparency_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.time:%Y-%m-%d %H:%M}Z"
