"""Observing verdict: a pure function of the window and the forecast points (no clock, no I/O).

The rules are in docs/DATA-SOURCES.md ("Правила оценки") and docs/proposals/stage-4.md 6.3.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from .windows import Window, expected_hours, expected_points

__all__ = [
    "CLOUDY_MIN",
    "GO_CLOUD_MAX",
    "SOURCE_NAMES",
    "TRANSPARENCY_POOR_MIN",
    "WIND_MIN",
    "WIND_STRONG_MIN",
    "PointLike",
    "Reason",
    "Verdict",
    "WindowSummary",
    "cloud_band",
    "evaluate",
    "window_summary",
]

# Verdict codes.
GO = "go"
MAYBE = "maybe"
NO_GO = "no_go"
NO_DATA = "no_data"
NO_SESSION = "no_session"

# Reason codes.
CLEAR = "clear"
PRECIPITATION = "precipitation"
CLOUDY = "cloudy"
WIND_STRONG = "wind_strong"
PARTLY_CLOUDY = "partly_cloudy"
WIND = "wind"
TRANSPARENCY_POOR = "transparency_poor"
SINGLE_SOURCE = "single_source"
NOT_YET = "not_yet"

# Thresholds (percent, m/s, scale codes).
CLOUDY_MIN = 70
GO_CLOUD_MAX = 30
WIND_MIN = Decimal("8.0")
WIND_STRONG_MIN = Decimal("10.8")
TRANSPARENCY_POOR_MIN = 6
PRECIPITATION_MM_MIN = Decimal("0.1")
_WET_TYPES = frozenset({"rain", "snow", "frzr", "icep"})

OPEN_METEO = "Open-Meteo"
SEVENTIMER = "7Timer"
SOURCE_NAMES = (SEVENTIMER, OPEN_METEO)


class PointLike(Protocol):
    """What ``evaluate`` reads from a point: ``ForecastPoint`` and ``NormalizedPoint`` fit."""

    @property
    def time(self) -> datetime: ...
    @property
    def cloud_cover(self) -> int | None: ...
    @property
    def precipitation_mm(self) -> Decimal | None: ...
    @property
    def precipitation_type(self) -> str: ...
    @property
    def wind_speed(self) -> Decimal | None: ...
    @property
    def transparency(self) -> int | None: ...


@dataclass(frozen=True, slots=True)
class Reason:
    """Why the verdict is what it is; the parameters fill the text of ``code``."""

    code: str
    cloud: int | None = None
    wind: int | None = None
    source: str | None = None
    # Set on a cloud reason when the other covering source falls into another cloud band.
    other_cloud: int | None = None
    other_source: str | None = None


def cloud_band(cloud: int) -> str:
    """Cloud cover band: ``clear`` up to ``GO_CLOUD_MAX``, ``cloudy`` from ``CLOUDY_MIN``."""
    if cloud <= GO_CLOUD_MAX:
        return "clear"
    if cloud < CLOUDY_MIN:
        return "partly"
    return "cloudy"


@dataclass(frozen=True, slots=True)
class Verdict:
    code: str
    reasons: tuple[Reason, ...]


@dataclass(frozen=True, slots=True)
class _Summary:
    """One covering source reduced over the window."""

    name: str
    cloud: int
    wind: Decimal | None
    wet: bool
    transparency: int | None = None
    seeing: int | None = None


def _round(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _mean(values: list[int]) -> int:
    return _round(Decimal(sum(values)) / Decimal(len(values)))


def _mean_known(values: Iterable[int | None]) -> int | None:
    known = [int(value) for value in values if value is not None]
    return _mean(known) if known else None


def _select(
    points: Iterable[PointLike], wanted: Sequence[datetime]
) -> Mapping[datetime, PointLike] | None:
    """Points at the wanted times with known cloud cover, or None if any of them is missing."""
    by_time = {point.time: point for point in points}
    chosen: dict[datetime, PointLike] = {}
    for moment in wanted:
        point = by_time.get(moment)
        if point is None or point.cloud_cover is None:
            return None
        chosen[moment] = point
    return chosen


def _max_wind(points: Iterable[PointLike]) -> Decimal | None:
    known = [Decimal(str(point.wind_speed)) for point in points if point.wind_speed is not None]
    return max(known) if known else None


def _summarize_open_meteo(points: Iterable[PointLike], window: Window) -> _Summary | None:
    chosen = _select(points, expected_hours(window))
    if chosen is None:
        return None
    values = list(chosen.values())
    return _Summary(
        name=OPEN_METEO,
        cloud=_mean([int(p.cloud_cover) for p in values if p.cloud_cover is not None]),
        wind=_max_wind(values),
        wet=any(
            p.precipitation_mm is not None
            and Decimal(str(p.precipitation_mm)) >= PRECIPITATION_MM_MIN
            for p in values
        ),
    )


def _summarize_seventimer(points: Iterable[PointLike], window: Window) -> _Summary | None:
    chosen = _select(points, expected_points(window))
    if chosen is None:
        return None
    values = list(chosen.values())
    if any(p.transparency is None for p in values):
        return None
    return _Summary(
        name=SEVENTIMER,
        cloud=_mean([int(p.cloud_cover) for p in values if p.cloud_cover is not None]),
        wind=_max_wind(values),
        wet=any(p.precipitation_type in _WET_TYPES for p in values),
        transparency=_mean([int(p.transparency) for p in values if p.transparency is not None]),
        seeing=_mean_known([getattr(p, "seeing", None) for p in values]),
    )


def evaluate(
    window: Window,
    open_meteo_points: Iterable[PointLike],
    seventimer_points: Iterable[PointLike],
) -> Verdict:
    """Decide whether public observing is possible in ``window`` (rules: 6.3.3 of the stage spec).

    ``no_go`` needs one covering source; ``go`` needs both to cover the window and agree.
    """
    summaries = [
        summary
        for summary in (
            _summarize_open_meteo(open_meteo_points, window),
            _summarize_seventimer(seventimer_points, window),
        )
        if summary is not None
    ]
    if not summaries:
        return Verdict(NO_DATA, (Reason(NOT_YET),))

    # On a tie the cloud figure is attributed to Open-Meteo (it comes first in the list).
    cloud_summary = max(summaries, key=lambda s: s.cloud)
    cloud = cloud_summary.cloud
    # The other covering source, named in the reason only when it sees another cloud band.
    other = next((s for s in summaries if s is not cloud_summary), None)
    other_cloud: int | None = None
    other_source: str | None = None
    if other is not None and cloud_band(other.cloud) != cloud_band(cloud):
        other_cloud, other_source = other.cloud, other.name
    winds = [s.wind for s in summaries if s.wind is not None]
    wind = max(winds) if winds else None
    wind_text = _round(wind) if wind is not None else None

    no_go: list[Reason] = []
    if any(s.wet for s in summaries):
        no_go.append(Reason(PRECIPITATION))
    if cloud >= CLOUDY_MIN:
        no_go.append(
            Reason(
                CLOUDY,
                cloud=cloud,
                source=cloud_summary.name,
                other_cloud=other_cloud,
                other_source=other_source,
            )
        )
    if wind is not None and wind >= WIND_STRONG_MIN:
        no_go.append(Reason(WIND_STRONG, wind=wind_text))
    if no_go:
        return Verdict(NO_GO, tuple(no_go))

    maybe: list[Reason] = []
    if cloud > GO_CLOUD_MAX:
        maybe.append(
            Reason(
                PARTLY_CLOUDY,
                cloud=cloud,
                source=cloud_summary.name,
                other_cloud=other_cloud,
                other_source=other_source,
            )
        )
    if wind is not None and wind >= WIND_MIN:
        maybe.append(Reason(WIND, wind=wind_text))
    seventimer = next((s for s in summaries if s.name == SEVENTIMER), None)
    if (
        seventimer is not None
        and seventimer.transparency is not None
        and seventimer.transparency >= TRANSPARENCY_POOR_MIN
    ):
        maybe.append(Reason(TRANSPARENCY_POOR))
    if len(summaries) == 1:
        maybe.append(Reason(SINGLE_SOURCE, source=summaries[0].name))
    if maybe:
        return Verdict(MAYBE, tuple(maybe))
    return Verdict(GO, (Reason(CLEAR, cloud=cloud),))


@dataclass(frozen=True, slots=True)
class WindowSummary:
    """Forecast figures of a window, as ``evaluate`` sees them; None where a source is missing."""

    cloud_open_meteo: int | None
    cloud_seventimer: int | None
    seeing: int | None
    transparency: int | None
    wind_max: Decimal | None
    precipitation: bool


def window_summary(
    window: Window,
    open_meteo_points: Iterable[PointLike],
    seventimer_points: Iterable[PointLike],
) -> WindowSummary:
    """Reduce the forecast points over the window with the same rules as ``evaluate``."""
    open_meteo = _summarize_open_meteo(open_meteo_points, window)
    seventimer = _summarize_seventimer(seventimer_points, window)
    covering = [item for item in (open_meteo, seventimer) if item is not None]
    winds = [item.wind for item in covering if item.wind is not None]
    return WindowSummary(
        cloud_open_meteo=open_meteo.cloud if open_meteo else None,
        cloud_seventimer=seventimer.cloud if seventimer else None,
        seeing=seventimer.seeing if seventimer else None,
        transparency=seventimer.transparency if seventimer else None,
        wind_max=max(winds) if winds else None,
        precipitation=any(item.wet for item in covering),
    )
