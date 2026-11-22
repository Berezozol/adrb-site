"""Human-readable texts of the forecast: verdict labels, reasons, scale labels.

msgids are English (gettext); Serbian is in locale/sr. Source names are product names and are
never translated.
"""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext

from .models import ForecastPoint
from .verdict import (
    CLEAR,
    CLOUDY,
    GO,
    MAYBE,
    NO_DATA,
    NO_GO,
    NO_SESSION,
    NOT_YET,
    PARTLY_CLOUDY,
    PRECIPITATION,
    SINGLE_SOURCE,
    TRANSPARENCY_POOR,
    WIND,
    WIND_STRONG,
    Reason,
)

__all__ = [
    "MISSING",
    "cloud_level",
    "precipitation_label",
    "reason_text",
    "seeing_label",
    "transparency_label",
    "verdict_label",
]

MISSING = "—"


_VERDICT_LABELS = {
    GO: _("Observing"),
    MAYBE: _("Uncertain"),
    NO_GO: _("Not observing"),
    NO_DATA: _("No forecast yet"),
    NO_SESSION: _("No public observing"),
}

_REASON_TEXTS = {
    CLEAR: _("Clear sky: %(cloud)s%% cloud cover, no precipitation, little wind."),
    PRECIPITATION: _("Precipitation is expected."),
    CLOUDY: _("Overcast: %(cloud)s%% cloud cover (%(source)s)."),
    WIND_STRONG: _("Strong wind: about %(wind)s m/s."),
    PARTLY_CLOUDY: _("Partly cloudy: %(cloud)s%% cloud cover (%(source)s)."),
    WIND: _("Windy: about %(wind)s m/s."),
    TRANSPARENCY_POOR: _("Hazy sky (poor transparency)."),
    SINGLE_SOURCE: _("Only one forecast source is available (%(source)s)."),
    NOT_YET: _(
        "The forecast for this evening is not available yet; it appears about three days ahead."
    ),
    NO_SESSION: _("The observatory has no public observing on this day."),
}


def verdict_label(code: str) -> str:
    """Short label of a day state (verdict code or ``no_session``)."""
    return str(_VERDICT_LABELS[code])


def reason_text(reason: Reason) -> str:
    """The sentence for a reason, with its parameters filled in (active language)."""
    template = _REASON_TEXTS.get(reason.code)
    if template is None:
        raise ValueError(f"unknown reason code {reason.code!r}")
    return str(template) % {"cloud": reason.cloud, "wind": reason.wind, "source": reason.source}


def seeing_label(code: int | None) -> str:
    """Seeing code 1-8 (1 is best) as a word; ``—`` if unknown."""
    if code is None or not 1 <= code <= 8:
        return MISSING
    if code <= 2:
        return pgettext("seeing", "excellent")
    if code <= 4:
        return pgettext("seeing", "good")
    if code == 5:
        return pgettext("seeing", "average")
    return pgettext("seeing", "poor")


def transparency_label(code: int | None) -> str:
    """Transparency code 1-8 (1 is best) as a word; ``—`` if unknown."""
    if code is None or not 1 <= code <= 8:
        return MISSING
    if code <= 2:
        return pgettext("transparency", "excellent")
    if code <= 4:
        return pgettext("transparency", "good")
    if code == 5:
        return pgettext("transparency", "average")
    return pgettext("transparency", "poor")


def precipitation_label(kind: str | None) -> str:
    """Precipitation type (``none``, ``rain`` ...) as a word; ``—`` if unknown."""
    if not kind or kind not in ForecastPoint.PrecipitationType.values:
        return MISSING
    return str(ForecastPoint.PrecipitationType(kind).label)


def cloud_level(percent: int | None) -> int | None:
    """Cloud cover 0-100 % as a level 0-10 for the CSS bar; None if unknown."""
    if percent is None:
        return None
    return max(0, min(10, percent // 10))
