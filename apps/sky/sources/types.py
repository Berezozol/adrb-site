"""Source-independent result types: what every forecast client returns."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class NormalizedPoint:
    """Fields of ``ForecastPoint`` without the snapshot. ``time`` is aware, UTC."""

    time: datetime
    cloud_cover: int | None = None
    cloud_low: int | None = None
    cloud_mid: int | None = None
    cloud_high: int | None = None
    precipitation_mm: Decimal | None = None
    precipitation_type: str = ""
    wind_speed: Decimal | None = None
    seeing: int | None = None
    transparency: int | None = None


@dataclass(frozen=True, slots=True)
class SourceForecast:
    """A parsed response: ``raw`` is the decoded body as received, ``issued_at`` is UTC or None."""

    issued_at: datetime | None
    raw: object
    points: tuple[NormalizedPoint, ...]
