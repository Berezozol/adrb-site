from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

ROLE_MAX_LENGTH = 60


class SiteSettings(models.Model):
    """Singleton with the society's contact details and site-wide settings (pk=1)."""

    objects: models.Manager[SiteSettings] = models.Manager()

    society_name = models.CharField(_("Society name"), max_length=200)
    address = models.CharField(_("Address"), max_length=300, blank=True)
    planetarium_address = models.CharField(
        _("Planetarium address"),
        max_length=300,
        blank=True,
        help_text=_("Shown on the home page next to the planetarium hours. Empty: not shown."),
    )
    directions = models.TextField(
        _("How to get there"),
        blank=True,
        help_text=_(
            "Directions to the observatory: plain text; separate paragraphs with an empty line."
        ),
    )
    phone = models.CharField(_("Phone"), max_length=50, blank=True)
    email = models.EmailField(_("E-mail"), blank=True)
    bank_account = models.CharField(_("Bank account"), max_length=60, blank=True)
    pib = models.CharField(_("Tax ID (PIB)"), max_length=20, blank=True)
    registration_number = models.CharField(_("Registration number"), max_length=20, blank=True)
    facebook_url = models.URLField(_("Facebook"), blank=True)
    instagram_url = models.URLField(_("Instagram"), blank=True)
    observatory_lat = models.DecimalField(
        _("Observatory latitude"), max_digits=9, decimal_places=6, default="44.8233"
    )
    observatory_lon = models.DecimalField(
        _("Observatory longitude"), max_digits=9, decimal_places=6, default="20.4503"
    )

    class Meta:
        verbose_name = _("Site settings")
        verbose_name_plural = _("Site settings")

    def __str__(self) -> str:
        return str(_("Site settings"))

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> SiteSettings:
        """Return the single settings record, creating an empty one if missing."""
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def has_directions(self) -> bool:
        """True when the "How to get there" text (current language) is not blank."""
        return bool(str(self.directions or "").strip())

    @property
    def phone_href(self) -> str:
        """Value for a tel: link, e.g. "011 303-2133" -> "tel:+381113032133"."""
        raw = self.phone.strip()
        digits = re.sub(r"\D", "", raw)
        if not digits:
            return ""
        if raw.startswith("+"):
            return f"tel:+{digits}"
        if raw.startswith("00"):
            return f"tel:+{digits[2:]}"
        if digits.startswith("0"):
            return f"tel:+381{digits[1:]}"
        return f"tel:+381{digits}"


class SourceStatus(models.Model):
    """Health of one external data source: written by the refresh commands, read by the admin."""

    objects: models.Manager[SourceStatus] = models.Manager()

    # Data is stale when the last success is older than this many expected intervals.
    STALE_FACTOR = 3
    # This many failed refreshes in a row raise an alert (see apps.core.monitoring).
    ALERT_FAILURES = 3
    MAX_ERROR_LENGTH = 500

    source = models.CharField(_("Source"), max_length=40, unique=True)
    expected_interval = models.DurationField(_("Expected update interval"))
    last_attempt_at = models.DateTimeField(_("Last attempt"), null=True, blank=True)
    last_success_at = models.DateTimeField(_("Last success"), null=True, blank=True)
    last_error_at = models.DateTimeField(_("Last error"), null=True, blank=True)
    last_error = models.CharField(_("Last error message"), max_length=500, blank=True)
    consecutive_failures = models.PositiveIntegerField(_("Consecutive failures"), default=0)

    class Meta:
        verbose_name = _("Source status")
        verbose_name_plural = _("Source statuses")
        ordering = ["source"]

    def __str__(self) -> str:
        return self.source

    def is_stale(self, now: datetime) -> bool:
        """True if there was no success yet or the last one is older than 3 intervals."""
        if self.last_success_at is None:
            return True
        return now - self.last_success_at > self.STALE_FACTOR * self.expected_interval

    @property
    def has_alert_failures(self) -> bool:
        """True after ALERT_FAILURES or more consecutive failures (staleness is checked apart)."""
        return self.consecutive_failures >= self.ALERT_FAILURES

    @classmethod
    def record_success(cls, source: str, interval: timedelta, now: datetime) -> SourceStatus:
        """Create or update the record after a successful refresh."""
        status, _created = cls.objects.get_or_create(
            source=source, defaults={"expected_interval": interval}
        )
        status.expected_interval = interval
        status.last_attempt_at = now
        status.last_success_at = now
        status.consecutive_failures = 0
        status.save()
        return status

    @classmethod
    def record_failure(
        cls, source: str, interval: timedelta, now: datetime, message: str
    ) -> SourceStatus:
        """Create or update the record after a failed refresh (the last success is kept)."""
        status, _created = cls.objects.get_or_create(
            source=source, defaults={"expected_interval": interval}
        )
        status.expected_interval = interval
        status.last_attempt_at = now
        status.last_error_at = now
        status.last_error = message[: cls.MAX_ERROR_LENGTH]
        status.consecutive_failures += 1
        status.save()
        return status


class UserProfile(models.Model):
    """Public details of a volunteer account: the role shown after the name of a post author.

    Created lazily (or by ``create_volunteer``); no profile means no role. Only the superuser
    edits it (no group has permissions on it).
    """

    objects: models.Manager[UserProfile] = models.Manager()

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
        verbose_name=_("User"),
    )
    role = models.CharField(
        _("Role"),
        max_length=ROLE_MAX_LENGTH,
        blank=True,
        help_text=_("Shown in brackets after the name, e.g. “society member”."),
    )

    class Meta:
        verbose_name = _("Profile")
        verbose_name_plural = _("Profiles")

    def __str__(self) -> str:
        return str(self.user)
