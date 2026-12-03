"""Cached forecasts of external weather sources: a snapshot of one response + its points."""

from __future__ import annotations

from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

__all__ = [
    "ForecastPoint",
    "ForecastRecord",
    "ForecastSnapshot",
    "MoonPhase",
    "Planet",
    "SkyPlanet",
    "SkyTonight",
]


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


class MoonPhase(models.TextChoices):
    NEW_MOON = "new_moon", _("New Moon")
    WAXING_CRESCENT = "waxing_crescent", _("Waxing crescent")
    FIRST_QUARTER = "first_quarter", _("First quarter")
    WAXING_GIBBOUS = "waxing_gibbous", _("Waxing gibbous")
    FULL_MOON = "full_moon", _("Full Moon")
    WANING_GIBBOUS = "waning_gibbous", _("Waning gibbous")
    LAST_QUARTER = "last_quarter", _("Last quarter")
    WANING_CRESCENT = "waning_crescent", _("Waning crescent")


class Planet(models.TextChoices):
    MERCURY = "mercury", _("Mercury")
    VENUS = "venus", _("Venus")
    MARS = "mars", _("Mars")
    JUPITER = "jupiter", _("Jupiter")
    SATURN = "saturn", _("Saturn")


class SkyTonight(models.Model):
    """Calculated sky of one night (12:00 of ``date`` to 12:00 of the next day, Belgrade time).

    Written only by ``refresh_sky``; pages read it. Rows are never deleted.
    """

    objects: models.Manager[SkyTonight] = models.Manager()

    date = models.DateField(
        _("Night of"),
        unique=True,
        help_text=_("The evening date; the night ends the next morning."),
    )
    latitude = models.DecimalField(_("Latitude"), max_digits=9, decimal_places=6)
    longitude = models.DecimalField(_("Longitude"), max_digits=9, decimal_places=6)
    computed_at = models.DateTimeField(_("Computed at"))
    sunset = models.DateTimeField(_("Sunset"), null=True, blank=True)
    civil_dusk = models.DateTimeField(_("End of civil twilight"), null=True, blank=True)
    nautical_dusk = models.DateTimeField(_("End of nautical twilight"), null=True, blank=True)
    astronomical_dusk = models.DateTimeField(
        _("End of astronomical twilight"), null=True, blank=True
    )
    astronomical_dawn = models.DateTimeField(
        _("Start of astronomical twilight"), null=True, blank=True
    )
    nautical_dawn = models.DateTimeField(_("Start of nautical twilight"), null=True, blank=True)
    civil_dawn = models.DateTimeField(_("Start of civil twilight"), null=True, blank=True)
    sunrise = models.DateTimeField(_("Sunrise"), null=True, blank=True)
    moonrise = models.DateTimeField(_("Moonrise"), null=True, blank=True)
    moonset = models.DateTimeField(_("Moonset"), null=True, blank=True)
    moon_transit = models.DateTimeField(_("Highest in the sky"), null=True, blank=True)
    moon_up_at_start = models.BooleanField(
        _("Moon up at noon"), help_text=_("The Moon is above the horizon at 12:00 of the date.")
    )
    moon_phase = models.CharField(_("Moon phase"), max_length=20, choices=MoonPhase.choices)
    moon_phase_at = models.DateTimeField(
        _("Phase at"), null=True, blank=True, help_text=_("Moment of a principal phase this night.")
    )
    moon_illumination = models.PositiveSmallIntegerField(
        _("Moon illumination, %"), help_text=_("At midnight after the evening of the date.")
    )

    class Meta:
        verbose_name = _("Sky tonight")
        verbose_name_plural = _("Sky tonight")
        ordering = ["date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(moon_illumination__lte=100),
                name="sky_tonight_illumination_range",
            ),
            models.CheckConstraint(
                condition=Q(moon_phase__in=MoonPhase.values),
                name="sky_tonight_moon_phase_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.date:%Y-%m-%d}"


class SkyPlanet(models.Model):
    """Visibility of one planet during one night."""

    objects: models.Manager[SkyPlanet] = models.Manager()

    night = models.ForeignKey(
        SkyTonight,
        on_delete=models.CASCADE,
        related_name="planets",
        verbose_name=_("Night of"),
    )
    body = models.CharField(_("Planet"), max_length=10, choices=Planet.choices)
    sort_order = models.PositiveSmallIntegerField(_("Order"))
    is_visible = models.BooleanField(_("Visible"))
    visible_from = models.DateTimeField(_("Visible from"), null=True, blank=True)
    visible_until = models.DateTimeField(_("Visible until"), null=True, blank=True)
    best_time = models.DateTimeField(_("Highest at"), null=True, blank=True)
    best_altitude = models.DecimalField(
        _("Highest altitude"), max_digits=4, decimal_places=1, null=True, blank=True
    )
    best_azimuth = models.DecimalField(
        _("Azimuth"), max_digits=4, decimal_places=1, null=True, blank=True
    )

    class Meta:
        verbose_name = _("Planet")
        verbose_name_plural = _("Planets")
        ordering = ["night", "sort_order"]
        constraints = [
            models.UniqueConstraint(fields=["night", "body"], name="sky_planet_unique_body"),
            models.CheckConstraint(
                condition=Q(body__in=Planet.values), name="sky_planet_body_valid"
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        is_visible=True,
                        visible_from__isnull=False,
                        visible_until__isnull=False,
                        best_time__isnull=False,
                        best_altitude__isnull=False,
                        best_azimuth__isnull=False,
                    )
                    | Q(
                        is_visible=False,
                        visible_from__isnull=True,
                        visible_until__isnull=True,
                        best_time__isnull=True,
                        best_altitude__isnull=True,
                        best_azimuth__isnull=True,
                    )
                ),
                name="sky_planet_visible_fields",
            ),
            models.CheckConstraint(
                condition=Q(best_altitude__isnull=True)
                | Q(best_altitude__gte=10, best_altitude__lte=90),
                name="sky_planet_altitude_range",
            ),
            models.CheckConstraint(
                condition=Q(best_azimuth__isnull=True)
                | Q(best_azimuth__gte=0, best_azimuth__lt=360),
                name="sky_planet_azimuth_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_body_display()} {self.night.date:%Y-%m-%d}"


class ForecastRecord(models.Model):
    """What the forecast promised for an observing night: the last forecast before the window.

    Written by the forecast refresh commands while the window has not started, then frozen.
    Rows are never deleted.
    """

    objects: models.Manager[ForecastRecord] = models.Manager()

    class Verdict(models.TextChoices):
        GO = "go", _("Observing")
        MAYBE = "maybe", _("Uncertain")
        NO_GO = "no_go", _("Not observing")

    night = models.DateField(_("Observing night"), unique=True)
    window_start = models.DateTimeField(_("Window start"))
    window_end = models.DateTimeField(_("Window end"))
    verdict = models.CharField(_("Verdict"), max_length=10, choices=Verdict.choices)
    reasons = models.JSONField(_("Reasons"))
    cloud_open_meteo = models.PositiveSmallIntegerField(
        _("Cloud cover, Open-Meteo, %"), null=True, blank=True
    )
    cloud_seventimer = models.PositiveSmallIntegerField(
        _("Cloud cover, 7Timer, %"), null=True, blank=True
    )
    seeing = models.PositiveSmallIntegerField(_("Seeing (1 is best)"), null=True, blank=True)
    transparency = models.PositiveSmallIntegerField(
        _("Transparency (1 is best)"), null=True, blank=True
    )
    wind_max = models.DecimalField(
        _("Wind speed, m/s"), max_digits=4, decimal_places=1, null=True, blank=True
    )
    precipitation = models.BooleanField(_("Precipitation"))
    moon_note = models.CharField(_("Moon note"), max_length=12, blank=True)
    open_meteo_fetched_at = models.DateTimeField(_("Open-Meteo fetched at"), null=True, blank=True)
    seventimer_fetched_at = models.DateTimeField(_("7Timer fetched at"), null=True, blank=True)
    computed_at = models.DateTimeField(_("Computed at"))

    class Meta:
        verbose_name = _("Forecast record")
        verbose_name_plural = _("Forecast records")
        ordering = ["-night"]
        constraints = [
            models.CheckConstraint(
                condition=Q(verdict__in=("go", "maybe", "no_go")),
                name="sky_forecastrecord_verdict_valid",
            ),
            models.CheckConstraint(
                condition=Q(window_end__gt=models.F("window_start")),
                name="sky_forecastrecord_window_order",
            ),
            models.CheckConstraint(
                condition=Q(computed_at__lt=models.F("window_start")),
                name="sky_forecastrecord_computed_before_window",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(cloud_open_meteo__isnull=True) | Q(cloud_open_meteo__lte=100))
                    & (Q(cloud_seventimer__isnull=True) | Q(cloud_seventimer__lte=100))
                ),
                name="sky_forecastrecord_cloud_range",
            ),
            models.CheckConstraint(
                condition=Q(seeing__isnull=True) | Q(seeing__gte=1, seeing__lte=8),
                name="sky_forecastrecord_seeing_range",
            ),
            models.CheckConstraint(
                condition=Q(transparency__isnull=True)
                | Q(transparency__gte=1, transparency__lte=8),
                name="sky_forecastrecord_transparency_range",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.night:%Y-%m-%d} {self.verdict}"
