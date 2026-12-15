"""Photo authorship: licences, the attribution shown under a photo, and the rules for its fields.

The same rules are used by the models' ``clean()``, by the demo manifest check and by the display
(demo content specification, 6.1 and 6.2; ADR 0017).
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

__all__ = [
    "LICENSE_URLS",
    "PhotoAttribution",
    "PhotoLicense",
    "photo_attribution",
    "validate_photo_credit",
]


class PhotoLicense(models.TextChoices):
    """Licence of a photo file. Creative Commons labels are names and are not translated."""

    CC0 = "cc0", "CC0"
    PUBLIC_DOMAIN = "pd", _("Public domain")
    CC_BY_2 = "cc-by-2.0", "CC BY 2.0"
    CC_BY_3 = "cc-by-3.0", "CC BY 3.0"
    CC_BY_4 = "cc-by-4.0", "CC BY 4.0"
    CC_BY_SA_2 = "cc-by-sa-2.0", "CC BY-SA 2.0"
    CC_BY_SA_3 = "cc-by-sa-3.0", "CC BY-SA 3.0"
    CC_BY_SA_4 = "cc-by-sa-4.0", "CC BY-SA 4.0"
    ADRB = "adrb", _("© ADRB")


# Deeds of the licences; public domain and the society's own photos have no page to link to.
LICENSE_URLS: dict[str, str] = {
    PhotoLicense.CC0.value: "https://creativecommons.org/publicdomain/zero/1.0/",
    **{
        code: f"https://creativecommons.org/licenses/by/{code.rsplit('-', 1)[1]}/"
        for code in ("cc-by-2.0", "cc-by-3.0", "cc-by-4.0")
    },
    **{
        code: f"https://creativecommons.org/licenses/by-sa/{code.rsplit('-', 1)[1]}/"
        for code in ("cc-by-sa-2.0", "cc-by-sa-3.0", "cc-by-sa-4.0")
    },
}

# Licences whose terms need a link to the file's page (every Creative Commons one, CC0, PD).
_SOURCE_REQUIRED = frozenset(LICENSE_URLS) | {PhotoLicense.PUBLIC_DOMAIN.value}
_HTTPS = "https://"


def credit_field() -> models.CharField[str, str]:
    """The ``*_credit`` field: who took the photo (not translated; a name)."""
    return models.CharField(
        _("Photo author"),
        max_length=200,
        blank=True,
        help_text=_("Who took the photo. Required if there is a photo."),
    )


def license_field() -> models.CharField[str, str]:
    """The ``*_license`` field: a choice from ``PhotoLicense``."""
    return models.CharField(
        _("Licence"),
        max_length=20,
        blank=True,
        choices=PhotoLicense.choices,
        help_text=_(
            "Licence of the file from Wikimedia Commons; for the society's photos, “© ADRB”. "
            "Leave empty for your own photo."
        ),
    )


def source_url_field() -> models.URLField[str, str]:
    """The ``*_source_url`` field: the page of the file (https only, checked in ``clean()``)."""
    return models.URLField(
        _("Source page"),
        max_length=500,
        blank=True,
        help_text=_(
            "Page of the file (https://…). Required for Creative Commons and public domain."
        ),
    )


@dataclass(frozen=True, slots=True)
class PhotoAttribution:
    """What is shown under a photo: author, licence (label and link) and the source page."""

    credit: str
    license: str
    license_label: str
    license_url: str
    source_url: str


def _safe_source(source_url: str) -> str:
    """The source address if it is an https link, otherwise an empty string."""
    value = (source_url or "").strip()
    return value if value.lower().startswith(_HTTPS) else ""


def photo_attribution(credit: str, license: str, source_url: str) -> PhotoAttribution | None:
    """The attribution of a photo; ``None`` when the author is empty (nothing to show).

    For the society's own photos (``adrb``) the author is the translated name of the society, so
    the line reads "Photo: ADRB" in every language. A source that is not https is dropped.
    """
    name = (credit or "").strip()
    if not name:
        return None
    code = license if license in PhotoLicense.values else ""
    label = str(PhotoLicense(code).label) if code else ""
    if code == PhotoLicense.ADRB:
        name = gettext("ADRB")
    return PhotoAttribution(
        credit=name,
        license=code,
        license_label=label,
        license_url=LICENSE_URLS.get(code, ""),
        source_url=_safe_source(source_url),
    )


def validate_photo_credit(
    photo_set: bool,
    credit: str,
    license: str,
    source_url: str,
    *,
    prefix: str,
) -> dict[str, ValidationError]:
    """Rules of 6.2: errors by field name (``prefix + "credit"`` / ``prefix + "source_url"``).

    * a photo needs an author (``photo_credit_required``);
    * a Creative Commons, CC0 or public-domain photo needs the source page
      (``photo_source_required``);
    * a source, when given, must be an https address (``photo_source_https``), photo or not.
    """
    errors: dict[str, ValidationError] = {}
    credit_key = f"{prefix}credit"
    source_key = f"{prefix}source_url"
    source = (source_url or "").strip()
    if photo_set and not (credit or "").strip():
        errors[credit_key] = ValidationError(
            _("Enter who took the photo."), code="photo_credit_required"
        )
    if source and not source.lower().startswith(_HTTPS):
        errors[source_key] = ValidationError(
            _("The source must be a link starting with https://."), code="photo_source_https"
        )
    elif photo_set and (credit or "").strip() and not source and license in _SOURCE_REQUIRED:
        errors[source_key] = ValidationError(
            _("Enter the page of the file for this licence."), code="photo_source_required"
        )
    return errors
