"""The sky of a past night and what the forecast promised for it (for posts about an observing).

Reads the database only. ``SkyTonight`` rows give the sky (the same ``NightView`` as the page
"Sky"); ``ForecastRecord`` rows give the last forecast made before the observing window. Rules:
docs/proposals/stage-r4.md, section 6.4.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from django.urls import reverse
from django.utils.translation import gettext

from apps.core.dates import BELGRADE, format_day_month, format_long_date

from .formatting import reason_text, verdict_label
from .models import ForecastRecord, SkyTonight
from .night import SKY_FIRST_NIGHT, SKY_LAST_NIGHT
from .services import OBSERVING_WEEKDAYS
from .sources import OPEN_METEO_LICENSE_URL, OPEN_METEO_SITE_URL, SEVENTIMER_SITE_URL
from .tonight import MoonNoteView, NightView, moon_note_view, night_view
from .verdict import NO_SESSION, Reason

__all__ = [
    "FORECAST_AVAILABLE",
    "FORECAST_MISSING",
    "FORECAST_NOT_OBSERVING_DAY",
    "SKY_AVAILABLE",
    "SKY_MISSING",
    "SKY_OUT_OF_RANGE",
    "ArchiveSource",
    "BadgeView",
    "ForecastArchiveView",
    "NightArchive",
    "ReasonView",
    "night_archive",
]

logger = logging.getLogger(__name__)

SKY_AVAILABLE = "available"
SKY_OUT_OF_RANGE = "out_of_range"
SKY_MISSING = "missing"
FORECAST_AVAILABLE = "available"
FORECAST_NOT_OBSERVING_DAY = "not_observing_day"
FORECAST_MISSING = "missing"
# Before this night only Friday and Saturday forecasts were kept; from it on, every night's.
ALL_NIGHTS_SINCE = date(2026, 12, 7)


@dataclass(frozen=True, slots=True)
class ArchiveSource:
    """A forecast source to credit under the archived forecast."""

    name: str
    site_url: str
    license_url: str = ""


@dataclass(frozen=True, slots=True)
class BadgeView:
    """Input of ``components/verdict_badge.html`` (it reads ``state`` and ``state_label``)."""

    state: str
    state_label: str


@dataclass(frozen=True, slots=True)
class ReasonView:
    code: str
    text: str


@dataclass(frozen=True, slots=True)
class ForecastArchiveView:
    state: str
    badge: BadgeView | None
    reasons: tuple[ReasonView, ...]
    window_label: str
    computed_label: str
    is_final: bool
    moon_note: MoonNoteView | None
    sources: tuple[ArchiveSource, ...]
    message: str


@dataclass(frozen=True, slots=True)
class NightArchive:
    date: date
    date_label: str
    sky_state: str
    sky_message: str
    night: NightView | None
    sky_url: str
    forecast: ForecastArchiveView


def _reasons(record: ForecastRecord) -> tuple[ReasonView, ...]:
    """Texts of the stored reasons; an unknown code or a malformed item is skipped (logged)."""
    stored: Any = record.reasons
    items = stored if isinstance(stored, list) else []
    views: list[ReasonView] = []
    for item in items:
        if not isinstance(item, dict):
            logger.warning(
                "Skipped a malformed reason of the forecast of %s: %r", record.night, item
            )
            continue
        try:
            reason = Reason(
                code=str(item["code"]),
                cloud=item.get("cloud"),
                wind=item.get("wind"),
                source=item.get("source"),
                other_cloud=item.get("other_cloud"),
                other_source=item.get("other_source"),
            )
            views.append(ReasonView(code=reason.code, text=reason_text(reason)))
        except (KeyError, ValueError, TypeError):
            logger.warning(
                "Skipped an unknown reason of the forecast of %s: %r", record.night, item
            )
    return tuple(views)


def _sources(record: ForecastRecord) -> tuple[ArchiveSource, ...]:
    sources: list[ArchiveSource] = []
    if record.seventimer_fetched_at is not None:
        sources.append(ArchiveSource(name="7Timer", site_url=SEVENTIMER_SITE_URL))
    if record.open_meteo_fetched_at is not None:
        sources.append(
            ArchiveSource(
                name="Open-Meteo",
                site_url=OPEN_METEO_SITE_URL,
                license_url=OPEN_METEO_LICENSE_URL,
            )
        )
    return tuple(sources)


def _available(
    record: ForecastRecord, has_sky: bool, illumination: int, now: datetime
) -> ForecastArchiveView:
    start = record.window_start.astimezone(BELGRADE)
    end = record.window_end.astimezone(BELGRADE)
    is_final = now >= record.window_start
    if is_final:
        computed = record.computed_at.astimezone(BELGRADE)
        computed_label = gettext("Last forecast before the observing: %(date)s at %(time)s") % {
            "date": format_day_month(computed.date()),
            "time": f"{computed:%H:%M}",
        }
    else:
        computed_label = gettext(
            "The forecast may still change until the observing starts at %(time)s."
        ) % {"time": f"{start:%H:%M}"}
    moon_note = (
        moon_note_view(record.moon_note, illumination) if record.moon_note and has_sky else None
    )
    return ForecastArchiveView(
        state=FORECAST_AVAILABLE,
        badge=BadgeView(record.verdict, verdict_label(record.verdict)),
        reasons=_reasons(record),
        window_label=gettext("Forecast for %(start)s–%(end)s")
        % {"start": f"{start:%H:%M}", "end": f"{end:%H:%M}"},
        computed_label=computed_label,
        is_final=is_final,
        moon_note=moon_note,
        sources=_sources(record),
        message="",
    )


def _unavailable(day: date) -> ForecastArchiveView:
    if day < ALL_NIGHTS_SINCE and day.isoweekday() not in OBSERVING_WEEKDAYS:
        state = FORECAST_NOT_OBSERVING_DAY
        badge: BadgeView | None = BadgeView(NO_SESSION, verdict_label(NO_SESSION))
        message = gettext(
            "Until 7 December 2026 the forecast was kept only for Friday and Saturday, when the "
            "observatory is open to the public."
        )
    else:
        state = FORECAST_MISSING
        badge = None
        message = gettext("No forecast was saved for this night.")
    return ForecastArchiveView(
        state=state,
        badge=badge,
        reasons=(),
        window_label="",
        computed_label="",
        is_final=False,
        moon_note=None,
        sources=(),
        message=message,
    )


def night_archive(day: date, now: datetime) -> NightArchive:
    """The sky and the archived forecast of the observing night ``day`` (database only).

    A night outside the ephemeris range costs no queries: no sky row and no forecast row can exist
    for it, so the forecast state follows from the weekday alone.
    """
    in_range = SKY_FIRST_NIGHT <= day <= SKY_LAST_NIGHT
    row: SkyTonight | None = None
    record: ForecastRecord | None = None
    if in_range:
        row = SkyTonight.objects.filter(date=day).prefetch_related("planets").first()
        record = ForecastRecord.objects.filter(night=day).first()

    if not in_range:
        sky_state = SKY_OUT_OF_RANGE
        sky_message = gettext("The sky is calculated for nights from %(min)s to %(max)s.") % {
            "min": format_long_date(SKY_FIRST_NIGHT),
            "max": format_long_date(SKY_LAST_NIGHT),
        }
        sky_url = ""
    else:
        sky_url = f"{reverse('sky:tonight')}?datum={day.isoformat()}"
        if row is None:
            sky_state = SKY_MISSING
            sky_message = gettext("The sky of this night has not been calculated yet.")
        else:
            sky_state = SKY_AVAILABLE
            sky_message = ""

    forecast = (
        _available(record, row is not None, row.moon_illumination if row else 0, now)
        if record is not None
        else _unavailable(day)
    )
    return NightArchive(
        date=day,
        date_label=format_long_date(day),
        sky_state=sky_state,
        sky_message=sky_message,
        night=night_view(row) if row is not None else None,
        sky_url=sky_url,
        forecast=forecast,
    )
