"""7Timer ASTRO client and parser. The only place that knows the 7Timer wire format.

Scales (verified against tests/fixtures/upstream/7timer/): ``cloudcover`` 1-9, ``seeing`` and
``transparency`` 1-8 (1 is best), ``wind10m.speed`` 1-8, ``-9999`` marks a missing value.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Self

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .http import BaseSourceClient, SourceFormatError
from .types import NormalizedPoint, SourceForecast

# Cloud cover code -> percent (middle of the code's interval).
CLOUD_COVER_PERCENT: dict[int, int] = {
    1: 3,
    2: 13,
    3: 25,
    4: 38,
    5: 50,
    6: 63,
    7: 75,
    8: 88,
    9: 97,
}
# Wind speed code -> lower bound of the interval, m/s (so 8.0 and 10.8 are exact code borders).
WIND_SPEED_LOWER_BOUND: dict[int, Decimal] = {
    1: Decimal("0.0"),
    2: Decimal("0.3"),
    3: Decimal("3.4"),
    4: Decimal("8.0"),
    5: Decimal("10.8"),
    6: Decimal("17.2"),
    7: Decimal("24.5"),
    8: Decimal("32.6"),
}
_PRECIPITATION_TYPES = frozenset({"none", "rain", "snow", "frzr", "icep"})
_SCALE_MAX = 8
_MAX_TIMEPOINT = 400
_INIT_PAST = timedelta(days=2)
_INIT_FUTURE = timedelta(days=1)
_NEEDED_AHEAD = timedelta(days=3)


def _code(value: object, maximum: int) -> int | None:
    """A scale code 1..maximum; anything else (``-9999``, 0, bool, float, text) is missing."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        return None
    return value


def _parse_init(value: object) -> datetime:
    if not isinstance(value, str) or len(value) != 10 or not (value.isascii() and value.isdigit()):
        raise SourceFormatError("7Timer: 'init' is not a 10-digit string", status=200)
    try:
        return datetime.strptime(value, "%Y%m%d%H").replace(tzinfo=UTC)
    except ValueError:
        raise SourceFormatError("7Timer: 'init' is not a valid date", status=200) from None


def _parse_item(item: Mapping[str, Any], init: datetime) -> NormalizedPoint | None:
    hours = item.get("timepoint")
    if isinstance(hours, bool) or not isinstance(hours, int) or hours < 0:
        return None
    if hours > _MAX_TIMEPOINT:
        raise SourceFormatError("7Timer: 'timepoint' is implausible", status=200)
    cloud_code = _code(item.get("cloudcover"), 9)
    wind = item.get("wind10m")
    wind_code = _code(wind.get("speed"), _SCALE_MAX) if isinstance(wind, dict) else None
    precipitation = item.get("prec_type")
    return NormalizedPoint(
        time=init + timedelta(hours=hours),
        cloud_cover=CLOUD_COVER_PERCENT[cloud_code] if cloud_code is not None else None,
        precipitation_type=(
            precipitation
            if isinstance(precipitation, str) and precipitation in _PRECIPITATION_TYPES
            else ""
        ),
        wind_speed=WIND_SPEED_LOWER_BOUND[wind_code] if wind_code is not None else None,
        seeing=_code(item.get("seeing"), _SCALE_MAX),
        transparency=_code(item.get("transparency"), _SCALE_MAX),
    )


def parse_astro(payload: object, *, now: datetime) -> SourceForecast:
    """Parse a decoded 7Timer ASTRO response; raise ``SourceFormatError`` if it is malformed.

    ``now`` is used for plausibility: ``init`` must be near it and some point must lie ahead.
    """
    try:
        return _parse_astro(payload, now)
    except (OverflowError, InvalidOperation, ValueError) as exc:
        raise SourceFormatError(f"7Timer: unparsable response ({exc!r})", status=200) from exc


def _parse_astro(payload: object, now: datetime) -> SourceForecast:
    if not isinstance(payload, dict):
        raise SourceFormatError("7Timer: expected a JSON object", status=200)
    product = payload.get("product")
    if product is not None and product != "astro":
        raise SourceFormatError(f"7Timer: unexpected product {product!r}", status=200)
    init = _parse_init(payload.get("init"))
    if not now - _INIT_PAST <= init <= now + _INIT_FUTURE:
        raise SourceFormatError("7Timer: 'init' is implausible", status=200)
    series = payload.get("dataseries")
    if not isinstance(series, list) or not series:
        raise SourceFormatError("7Timer: 'dataseries' is missing or empty", status=200)

    points: dict[datetime, NormalizedPoint] = {}
    for item in series:
        if not isinstance(item, dict):
            continue
        point = _parse_item(item, init)
        if point is None:
            continue
        if point.time in points:
            raise SourceFormatError("7Timer: repeated 'timepoint'", status=200)
        points[point.time] = point
    if not points:
        raise SourceFormatError("7Timer: no usable points in 'dataseries'", status=200)
    if not any(now <= moment <= now + _NEEDED_AHEAD for moment in points):
        raise SourceFormatError("7Timer: no points in the next 3 days", status=200)
    return SourceForecast(issued_at=init, raw=payload, points=tuple(points.values()))


class SevenTimerClient(BaseSourceClient):
    """7Timer ASTRO client: the server is slow, so the read timeout is long."""

    name = "7Timer"

    def __init__(
        self,
        base_url: str,
        *,
        user_agent: str = "adrb-site",
        timeout: float = 30.0,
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
        if not settings.SEVENTIMER_BASE_URL:
            raise ImproperlyConfigured("SEVENTIMER_BASE_URL is not set")
        return cls(settings.SEVENTIMER_BASE_URL, user_agent=f"adrb-site/{settings.APP_VERSION}")

    def fetch(self, lat: Decimal, lon: Decimal) -> SourceForecast:
        """Request the ASTRO forecast for the point and parse it."""
        payload = self._get_json(
            "/bin/astro.php",
            {
                "lon": f"{lon:.4f}",
                "lat": f"{lat:.4f}",
                "ac": "0",
                "unit": "metric",
                "output": "json",
                "tzshift": "0",
            },
        )
        return parse_astro(payload, now=datetime.now(UTC))
