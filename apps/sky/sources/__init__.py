"""Clients and parsers of the external forecast sources.

Only this package knows the wire formats of 7Timer and Open-Meteo; everything outside works with
``SourceForecast`` / ``NormalizedPoint``.
"""

from __future__ import annotations

from .http import (
    SourceError,
    SourceFormatError,
    SourceRateLimited,
    SourceRequestError,
    SourceUnavailable,
)
from .open_meteo import OpenMeteoClient, parse_forecast
from .seventimer import (
    CLOUD_COVER_PERCENT,
    WIND_SPEED_LOWER_BOUND,
    SevenTimerClient,
    parse_astro,
)
from .types import NormalizedPoint, SourceForecast

# Links shown next to the forecast (attribution; the licence requires naming the source).
# 7Timer over https works (tests/fixtures/upstream/7timer/https_probe.md).
SEVENTIMER_SITE_URL = "https://www.7timer.info/"
OPEN_METEO_SITE_URL = "https://open-meteo.com/"
OPEN_METEO_LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

__all__ = [
    "CLOUD_COVER_PERCENT",
    "OPEN_METEO_LICENSE_URL",
    "OPEN_METEO_SITE_URL",
    "SEVENTIMER_SITE_URL",
    "WIND_SPEED_LOWER_BOUND",
    "NormalizedPoint",
    "OpenMeteoClient",
    "SevenTimerClient",
    "SourceError",
    "SourceForecast",
    "SourceFormatError",
    "SourceRateLimited",
    "SourceRequestError",
    "SourceUnavailable",
    "parse_astro",
    "parse_forecast",
]
