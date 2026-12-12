"""Human-readable texts of the forecast: verdict labels, reasons, scale labels.

msgids are English (gettext); Serbian is in locale/sr. Source names are product names and are
never translated.
"""

from __future__ import annotations

from datetime import date, timedelta

from django.utils.text import capfirst
from django.utils.translation import gettext, pgettext, pgettext_lazy
from django.utils.translation import gettext_lazy as _

from apps.core.dates import format_day_month, format_long_date
from apps.society.weekdays import Weekday

from .models import ForecastPoint, MoonPhase, Planet
from .night import MOON_ABSENT, MOON_BRIGHT, MOON_UP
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
    "FORECAST_LEAD_DAYS",
    "MISSING",
    "PENDING_NOT_YET",
    "PENDING_UNAVAILABLE",
    "cloud_level",
    "darkness_range_text",
    "darkness_text",
    "day_label",
    "direction_label",
    "event_label",
    "first_forecast_label",
    "illumination_label",
    "moon_note_text",
    "no_darkness_text",
    "no_event_label",
    "pending_for_text",
    "pending_night_text",
    "pending_tonight_text",
    "period_label",
    "phase_label",
    "planet_label",
    "planet_when_label",
    "precipitation_label",
    "reason_text",
    "seeing_label",
    "suffix_next_day",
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
    NOT_YET: _("There is no forecast for this evening yet."),
    NO_SESSION: _("The observatory has no public observing on this day."),
}
# Cloud reasons when the other source sees another cloud band (both figures are named).
_DISAGREE_TEXTS = {
    PARTLY_CLOUDY: _(
        "Partly cloudy: %(cloud)s%% cloud cover (%(source)s), "
        "%(other_cloud)s%% (%(other_source)s). The sources disagree; the higher value counts."
    ),
    CLOUDY: _(
        "Overcast: %(cloud)s%% cloud cover (%(source)s), "
        "%(other_cloud)s%% (%(other_source)s). The sources disagree; the higher value counts."
    ),
}

# Days between the first forecast of a night and the night itself (sources reach ~3 days ahead).
FORECAST_LEAD_DAYS = 2
PENDING_NOT_YET = "not_yet"
PENDING_UNAVAILABLE = "unavailable"


def verdict_label(code: str) -> str:
    """Short label of a day state (verdict code or ``no_session``)."""
    return str(_VERDICT_LABELS[code])


def reason_text(reason: Reason) -> str:
    """The sentence for a reason, with its parameters filled in (active language)."""
    template = _REASON_TEXTS.get(reason.code)
    if template is None:
        raise ValueError(f"unknown reason code {reason.code!r}")
    if reason.other_cloud is not None and reason.code in _DISAGREE_TEXTS:
        template = _DISAGREE_TEXTS[reason.code]
    return str(template) % {
        "cloud": reason.cloud,
        "wind": reason.wind,
        "source": reason.source,
        "other_cloud": reason.other_cloud,
        "other_source": reason.other_source,
    }


def first_forecast_label(first: date) -> str:
    """Day the forecast of a night first appears: "friday, 11 December" (weekday lower-case)."""
    return gettext("%(weekday)s, %(date)s") % {
        "weekday": Weekday(first.isoweekday()).label,
        "date": format_day_month(first),
    }


def pending_night_text(night: date, pending: str) -> str:
    """Line of a night without a forecast on the forecast page ("Sunday, 13 December: ...")."""
    if pending == PENDING_NOT_YET:
        return gettext("%(night)s: the forecast arrives two days earlier (%(first)s).") % {
            "night": day_label(night),
            "first": first_forecast_label(night - timedelta(days=FORECAST_LEAD_DAYS)),
        }
    return gettext("%(night)s: the forecast is not available right now.") % {
        "night": day_label(night)
    }


def pending_short_text(night: date, pending: str) -> str:
    """Line of a night without a forecast inside its own card (the card already names the date)."""
    if pending == PENDING_NOT_YET:
        return gettext("The forecast arrives two days earlier (%(first)s).") % {
            "first": first_forecast_label(night - timedelta(days=FORECAST_LEAD_DAYS)),
        }
    return gettext("The forecast is not available right now.")


def pending_for_text(day_for: str, pending: str, first: date | None) -> str:
    """Sentence "The forecast for <day_for> ..." for a night without a forecast.

    ``day_for`` is the accusative weekday ("петак"); ``first`` is the day the forecast arrives
    (needed for ``not_yet``).
    """
    if pending == PENDING_NOT_YET and first is not None:
        return gettext("The forecast for %(day)s arrives two days earlier (%(first)s).") % {
            "day": day_for,
            "first": first_forecast_label(first),
        }
    return gettext("The forecast for %(day)s is not available right now.") % {"day": day_for}


def pending_tonight_text() -> str:
    return gettext("The forecast for tonight is not available right now.")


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


# --- Sky over Belgrade ------------------------------------------------------------------------

_EVENT_LABELS = {
    "sunset": _("Sunset"),
    "civil_dusk": _("End of civil twilight"),
    "nautical_dusk": _("End of nautical twilight"),
    "astronomical_dusk": _("End of astronomical twilight"),
    "astronomical_dawn": _("Start of astronomical twilight"),
    "nautical_dawn": _("Start of nautical twilight"),
    "civil_dawn": _("Start of civil twilight"),
    "sunrise": _("Sunrise"),
    "moonrise": _("Moonrise"),
    "moonset": _("Moonset"),
    "moon_transit": _("Highest in the sky"),
}
_NO_EVENT_LABELS = {
    "moonrise": _("Does not rise tonight"),
    "moonset": _("Does not set tonight"),
    "moon_transit": _("Not at its highest tonight"),
}
_DIRECTION_LABELS = {
    "N": _("north"),
    "NE": _("north-east"),
    "E": _("east"),
    "SE": _("south-east"),
    "S": _("south"),
    "SW": _("south-west"),
    "W": _("west"),
    "NW": _("north-west"),
}
_PERIOD_LABELS = {
    "evening": pgettext_lazy("sky period", "Evening"),
    "morning": pgettext_lazy("sky period", "Before dawn"),
}


def day_label(day: date) -> str:
    """ "Friday, 4 December 2026" (the weekday capitalised; Serbian: "Петак, 4. децембар 2026")."""
    weekday = capfirst(str(Weekday(day.isoweekday()).label))
    return gettext("%(weekday)s, %(date)s") % {"weekday": weekday, "date": format_long_date(day)}


def day_label_short(day: date) -> str:
    """Return "Saturday, 12 December" (no year; the weekday capitalised)."""
    weekday = capfirst(str(Weekday(day.isoweekday()).label))
    return gettext("%(weekday)s, %(date)s") % {"weekday": weekday, "date": format_day_month(day)}


def event_label(kind: str) -> str:
    return str(_EVENT_LABELS[kind])


def no_event_label(kind: str) -> str:
    """Text for an event that does not happen this night; ``—`` for the Sun."""
    label = _NO_EVENT_LABELS.get(kind)
    return str(label) if label is not None else MISSING


def suffix_next_day(time_text: str) -> str:
    return gettext("%(time)s (next day)") % {"time": time_text}


def phase_label(code: str) -> str:
    return str(MoonPhase(code).label)


def planet_label(code: str) -> str:
    return str(Planet(code).label)


def direction_label(code: str) -> str:
    return str(_DIRECTION_LABELS[code])


def period_label(code: str) -> str:
    return str(_PERIOD_LABELS[code]) if code in _PERIOD_LABELS else ""


def illumination_label(percent: int) -> str:
    return gettext("%(percent)s%%") % {"percent": percent}


def planet_when_label(
    from_text: str, until_text: str, from_dusk: bool = False, until_dawn: bool = False
) -> str:
    """Visibility interval; the ends that coincide with the twilight are named, not timed."""
    if from_dusk and until_dawn:
        return gettext("from dusk until dawn")
    if from_dusk:
        return gettext("from dusk until %(time)s") % {"time": until_text}
    if until_dawn:
        return gettext("from %(time)s until dawn") % {"time": from_text}
    return gettext("%(from)s–%(until)s") % {"from": from_text, "until": until_text}


def darkness_text(time_text: str) -> str:
    return gettext("Full darkness from %(time)s.") % {"time": time_text}


def darkness_range_text(start: str, end: str) -> str:
    """Summary of the full-darkness interval, e.g. "Full darkness from 17:12 to 05:43."."""
    return gettext("Full darkness from %(start)s to %(end)s.") % {"start": start, "end": end}


def no_darkness_text() -> str:
    return gettext("There is no full darkness this night.")


_MOON_NOTE_TEXTS = {
    MOON_BRIGHT: _(
        "The Moon is up during observing (%(illumination)s%% lit): a fine telescope target, "
        "but faint objects are harder to see."
    ),
    MOON_UP: _("The Moon is up during observing (%(illumination)s%% lit)."),
    MOON_ABSENT: _("The Moon is not up during observing."),
}


def moon_note_text(code: str, illumination: int) -> str:
    """Sentence of a moon note (forecast day)."""
    return str(_MOON_NOTE_TEXTS[code]) % {"illumination": illumination}
