from __future__ import annotations

import re
from typing import Any

from django.db import models
from django.utils.translation import gettext_lazy as _


class SiteSettings(models.Model):
    """Singleton with the society's contact details and site-wide settings (pk=1)."""

    objects: models.Manager[SiteSettings] = models.Manager()

    society_name = models.CharField(_("Society name"), max_length=200)
    address = models.CharField(_("Address"), max_length=300, blank=True)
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
