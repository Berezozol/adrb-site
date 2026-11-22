"""Open-Meteo client and parser. The only place that knows the Open-Meteo wire format.

The request has no ``timezone`` parameter, so times are GMT strings ``YYYY-MM-DDTHH:MM``
(verified against tests/fixtures/upstream/open_meteo/).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, Self

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .http import BaseSourceClient, SourceFormatError
from .types import NormalizedPoint, SourceForecast

_HOURLY_VARIABLES = (
    "cloud_cover",
    "cloud_cover_low",
    "cloud_cover_mid",
    "cloud_cover_high",
    "precipitation",
    "wind_speed_10m",
)
_TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
_ONE_DECIMAL = Decimal("0.1")
_MAX_PRECIPITATION = Decimal("9999.9")  # DecimalField(5, 1)
_MAX_WIND = Decimal("999.9")  # DecimalField(4, 1)
_TIME_PAST = timedelta(days=2)
_TIME_FUTURE = timedelta(days=16)
_NEEDED_AHEAD = timedelta(days=3)


def _number(value: object) -> Decimal | None:
    """A finite JSON number as ``Decimal``; None for null, bool, text, NaN and infinity."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return Decimal(str(value))


def _percent(value: object) -> int | None:
    number = _number(value)
    if number is None or not 0 <= number <= 100:
        return None
    return int(number.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _amount(value: object, maximum: Decimal) -> Decimal | None:
    number = _number(value)
    if number is None or number < 0:
        return None
    rounded = number.quantize(_ONE_DECIMAL, rounding=ROUND_HALF_UP)
    return rounded if rounded <= maximum else None


def _parse_time(value: object) -> datetime:
    if not isinstance(value, str) or not _TIME_RE.fullmatch(value):
        raise SourceFormatError("Open-Meteo: time is not YYYY-MM-DDTHH:MM", status=200)
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M").replace(tzinfo=UTC)
    except ValueError:
        raise SourceFormatError("Open-Meteo: time is not a valid date", status=200) from None


def _hourly_series(payload: Mapping[str, Any]) -> dict[str, list[Any]]:
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict):
        raise SourceFormatError("Open-Meteo: 'hourly' is missing", status=200)
    series: dict[str, list[Any]] = {}
    for key in ("time", *_HOURLY_VARIABLES):
        values = hourly.get(key)
        if not isinstance(values, list):
            raise SourceFormatError(f"Open-Meteo: hourly.{key} is missing", status=200)
        series[key] = values
    if len({len(values) for values in series.values()}) != 1:
        raise SourceFormatError("Open-Meteo: hourly arrays differ in length", status=200)
    return series


def parse_forecast(payload: object, *, now: datetime) -> SourceForecast:
    """Parse a decoded Open-Meteo response; raise ``SourceFormatError`` if it is malformed.

    ``now`` is used for plausibility: every time must be near it and some point must lie ahead.
    """
    try:
        return _parse_forecast(payload, now)
    except (OverflowError, InvalidOperation, ValueError) as exc:
        raise SourceFormatError(f"Open-Meteo: unparsable response ({exc!r})", status=200) from exc


def _parse_forecast(payload: object, now: datetime) -> SourceForecast:
    if not isinstance(payload, dict):
        raise SourceFormatError("Open-Meteo: expected a JSON object", status=200)
    offset = payload.get("utc_offset_seconds", 0)
    if isinstance(offset, bool) or offset != 0:
        raise SourceFormatError("Open-Meteo: times are not in UTC", status=200)
    units = payload.get("hourly_units")
    if not isinstance(units, dict) or units.get("wind_speed_10m") != "m/s":
        raise SourceFormatError("Open-Meteo: wind speed is not in m/s", status=200)
    series = _hourly_series(payload)
    if not series["time"]:
        raise SourceFormatError("Open-Meteo: 'hourly.time' is empty", status=200)

    points: list[NormalizedPoint] = []
    seen: set[datetime] = set()
    for index, raw_time in enumerate(series["time"]):
        moment = _parse_time(raw_time)
        if not now - _TIME_PAST <= moment <= now + _TIME_FUTURE:
            raise SourceFormatError("Open-Meteo: time is implausible", status=200)
        if moment in seen:
            raise SourceFormatError("Open-Meteo: repeated time", status=200)
        seen.add(moment)
        points.append(
            NormalizedPoint(
                time=moment,
                cloud_cover=_percent(series["cloud_cover"][index]),
                cloud_low=_percent(series["cloud_cover_low"][index]),
                cloud_mid=_percent(series["cloud_cover_mid"][index]),
                cloud_high=_percent(series["cloud_cover_high"][index]),
                precipitation_mm=_amount(series["precipitation"][index], _MAX_PRECIPITATION),
                wind_speed=_amount(series["wind_speed_10m"][index], _MAX_WIND),
            )
        )
    if not any(now <= p.time <= now + _NEEDED_AHEAD for p in points):
        raise SourceFormatError("Open-Meteo: no points in the next 3 days", status=200)
    return SourceForecast(issued_at=None, raw=payload, points=tuple(points))


class OpenMeteoClient(BaseSourceClient):
    """Open-Meteo forecast client (UTC, wind in m/s, 3 days)."""

    name = "Open-Meteo"

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = "adrb-site",
        timeout: float = 15.0,
        connect_timeout: float = 5.0,
        max_attempts: int = 3,
        backoff_seconds: float = 5.0,
        max_bytes: int = 2_000_000,
    ) -> None:
        super().__init__(
            base_url,
            user_agent=user_agent,
            timeout=timeout,
            connect_timeout=connect_timeout,
            max_attempts=max_attempts,
            backoff_seconds=backoff_seconds,
            max_bytes=max_bytes,
        )

    @classmethod
    def from_settings(cls) -> Self:
        if not settings.OPEN_METEO_BASE_URL:
            raise ImproperlyConfigured("OPEN_METEO_BASE_URL is not set")
        return cls(settings.OPEN_METEO_BASE_URL, user_agent=f"adrb-site/{settings.APP_VERSION}")

    def _error_reason(self, body: object) -> str | None:
        if isinstance(body, dict) and body.get("error") is True:
            reason = body.get("reason")
            if isinstance(reason, str):
                return reason
        return None

    def fetch(self, lat: Decimal, lon: Decimal) -> SourceForecast:
        """Request the hourly forecast for the point and parse it."""
        payload = self._get_json(
            "/v1/forecast",
            {
                "latitude": f"{lat:.4f}",
                "longitude": f"{lon:.4f}",
                "hourly": ",".join(_HOURLY_VARIABLES),
                "wind_speed_unit": "ms",
                "forecast_days": "3",
            },
        )
        return parse_forecast(payload, now=datetime.now(UTC))
