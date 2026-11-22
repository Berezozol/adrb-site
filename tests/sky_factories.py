"""Builders for stage 4 tests (data is created in tests; recorded fixtures only for parsing).

Contents:
- fixture loaders for `tests/fixtures/upstream/7timer` and `open_meteo`;
- unsaved `ForecastPoint` builders for the verdict rules (spec 6.3.4) and the set S1 (6.3.7);
- `make_s1` - the S1 set and its variants (stale, nosat, short, empty) in the database.

The tables of 7Timer codes are written out here on purpose: the rules tests must not depend on the
constants of `apps.sky.sources` (those are checked by their own tests).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from django.conf import settings

from apps.sky.models import ForecastPoint, ForecastSnapshot
from tests.society_factories import make_hours

BELGRADE = ZoneInfo("Europe/Belgrade")
from tests.conftest import FORECAST_NOW  # noqa: E402  (the single definition, 11:00Z a Thursday)

FIXTURE_ROOT = Path(__file__).resolve().parent / "fixtures" / "upstream"

SEVENTIMER_BASE = settings.SEVENTIMER_BASE_URL.rstrip("/")  # https://www.7timer.info by default
SEVENTIMER_PATH = "/bin/astro.php"
OPEN_METEO_BASE = "https://api.open-meteo.com"
OPEN_METEO_PATH = "/v1/forecast"

# Spec 6.4.1 (code -> percent of the sky covered / lower bound of the wind speed in m/s).
CLOUD_PERCENT = {1: 3, 2: 13, 3: 25, 4: 38, 5: 50, 6: 63, 7: 75, 8: 88, 9: 97}
WIND_LOWER_BOUND = {
    1: Decimal("0.0"),
    2: Decimal("0.3"),
    3: Decimal("3.4"),
    4: Decimal("8.0"),
    5: Decimal("10.8"),
    6: Decimal("17.2"),
    7: Decimal("24.5"),
    8: Decimal("32.6"),
}


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def bg(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=BELGRADE)


# --- recorded and synthetic fixtures ----------------------------------------------------------


def fixture_path(source_dir: str, name: str) -> Path:
    return FIXTURE_ROOT / source_dir / name


def load_json(source_dir: str, name: str) -> Any:
    """A fresh copy of a JSON fixture, safe to mutate."""
    return json.loads(fixture_path(source_dir, name).read_text(encoding="utf-8"))


def load_text(source_dir: str, name: str) -> str:
    return fixture_path(source_dir, name).read_text(encoding="utf-8")


def load_7timer(name: str = "astro_kalemegdan.json") -> Any:
    return load_json("7timer", name)


def load_open_meteo(name: str = "forecast_kalemegdan.json") -> Any:
    return load_json("open_meteo", name)


# --- unsaved points for the rules --------------------------------------------------------------


def om_point(
    when: datetime,
    cloud: int | None = 10,
    *,
    low: int | None = 0,
    mid: int | None = 0,
    high: int | None = 0,
    precipitation: str | Decimal | None = "0.0",
    wind: str | Decimal | None = "3.0",
) -> ForecastPoint:
    """An Open-Meteo point (no seeing, transparency, precipitation type)."""
    return ForecastPoint(
        time=when,
        cloud_cover=cloud,
        cloud_low=low,
        cloud_mid=mid,
        cloud_high=high,
        precipitation_mm=None if precipitation is None else Decimal(str(precipitation)),
        wind_speed=None if wind is None else Decimal(str(wind)),
    )


def st_point(
    when: datetime,
    cloud_code: int | None = 2,
    *,
    seeing: int | None = 3,
    transparency: int | None = 3,
    wind_code: int | None = 2,
    precipitation_type: str = "none",
) -> ForecastPoint:
    """A 7Timer point built from the raw codes of the scales (6.4.1)."""
    return ForecastPoint(
        time=when,
        cloud_cover=None if cloud_code is None else CLOUD_PERCENT[cloud_code],
        wind_speed=None if wind_code is None else WIND_LOWER_BOUND[wind_code],
        seeing=seeing,
        transparency=transparency,
        precipitation_type=precipitation_type,
    )


def om_hours(
    day: tuple[int, int, int],
    hours: Iterable[int],
    cloud: Sequence[int | None],
    *,
    precipitation: Sequence[Any] | None = None,
    wind: Sequence[Any] | None = None,
) -> list[ForecastPoint]:
    hours = list(hours)
    return [
        om_point(
            utc(*day, hour),
            cloud[i],
            precipitation=None if precipitation is None else precipitation[i],
            wind="3.0" if wind is None else wind[i],
        )
        for i, hour in enumerate(hours)
    ]


# --- hours of the observatory ------------------------------------------------------------------


def r1():
    """R1: observatory Fri+Sat from 20:00, winter, no closing time."""
    return make_hours(season="winter", closes_at=None)


def r2():
    """R2: observatory Fri+Sat from 21:00, summer, no closing time."""
    return make_hours(season="summer", opens_at=time(21, 0), closes_at=None)


def r3():
    """R3: planetarium Saturday 19:00, all year (not an observing session)."""
    return make_hours(venue="planetarium", weekdays=[6], opens_at=time(19, 0), closes_at=None)


# --- database snapshots ------------------------------------------------------------------------


def make_snapshot(
    source: str,
    fetched_at: datetime,
    points: Iterable[ForecastPoint] = (),
    *,
    issued_at: datetime | None = None,
    raw: Any = None,
    content_hash: str | None = None,
) -> ForecastSnapshot:
    snapshot = ForecastSnapshot.objects.create(
        source=source,
        fetched_at=fetched_at,
        issued_at=issued_at,
        content_hash=content_hash
        or hashlib.sha256(f"{source}{fetched_at.isoformat()}".encode()).hexdigest(),
        raw={} if raw is None else raw,
    )
    batch = list(points)
    for point in batch:
        point.snapshot = snapshot
    ForecastPoint.objects.bulk_create(batch)
    return snapshot


def hourly(start: datetime, end: datetime, step_hours: int = 1) -> list[datetime]:
    """Aware UTC instants from start to end inclusive."""
    out = []
    current = start
    while current <= end:
        out.append(current)
        current += timedelta(hours=step_hours)
    return out


# --- the set S1 (spec 6.3.7) -------------------------------------------------------------------

S1_OM_START = utc(2026, 11, 26, 0)
S1_OM_END = utc(2026, 11, 28, 23)
S1_ST_START = utc(2026, 11, 26, 3)
S1_ST_END = utc(2026, 11, 29, 0)
S1_SHORT_END = utc(2026, 11, 27, 23)

FRIDAY_OM = {  # hour (UTC) -> (cloud, low, mid, high, wind)
    19: (10, 0, 0, 10, "2.0"),
    20: (10, 0, 0, 10, "2.5"),
    21: (20, 5, 0, 15, "3.0"),
    22: (20, 5, 0, 15, "3.5"),
}
SATURDAY_OM = {
    19: (80, 70, 20, 0, "5.0"),
    20: (85, 80, 20, 0, "5.0"),
    21: (90, 85, 30, 0, "5.0"),
    22: (85, 80, 20, 0, "5.0"),
}
FRIDAY_ST = {18: (2, 3, 3), 21: (2, 4, 3)}  # hour -> (cloud code, seeing, transparency)
SATURDAY_ST = {18: (7, 5, 5), 21: (7, 5, 5)}


def s1_open_meteo_points(end: datetime = S1_OM_END) -> list[ForecastPoint]:
    points = []
    for when in hourly(S1_OM_START, end):
        cloud, low, mid, high, wind = 50, 50, 0, 0, "4.0"
        if when.day == 27 and when.hour in FRIDAY_OM:
            cloud, low, mid, high, wind = FRIDAY_OM[when.hour]
        if when.day == 28 and when.hour in SATURDAY_OM:
            cloud, low, mid, high, wind = SATURDAY_OM[when.hour]
        points.append(om_point(when, cloud, low=low, mid=mid, high=high, wind=wind))
    return points


def s1_seventimer_points(end: datetime = S1_ST_END) -> list[ForecastPoint]:
    points = []
    for when in hourly(S1_ST_START, end, step_hours=3):
        code, seeing, transparency = 5, 4, 4
        if when.day == 27 and when.hour in FRIDAY_ST:
            code, seeing, transparency = FRIDAY_ST[when.hour]
        if when.day == 28 and when.hour in SATURDAY_ST:
            code, seeing, transparency = SATURDAY_ST[when.hour]
        points.append(st_point(when, code, seeing=seeing, transparency=transparency))
    return points


def make_s1(
    *,
    seventimer_age: timedelta = timedelta(hours=2),
    open_meteo_age: timedelta = timedelta(minutes=30),
    nosat: bool = False,
    short: bool = False,
    empty: bool = False,
    hours: bool = True,
) -> dict[str, ForecastSnapshot | None]:
    """The S1 set at FORECAST_NOW = 2026-11-26 11:00Z.

    Variants: `seventimer_age` / `open_meteo_age` (S1-stale), `nosat` (S1-nosat: the observatory
    is open on Fridays only), `short` (S1-short: points only to 2026-11-27 23:00Z),
    `empty` (S1-empty: hours exist, no snapshots), `hours=False` (no OpeningHours at all).
    """
    if hours:
        make_hours(weekdays=[5] if nosat else [5, 6], opens_at=time(20, 0), closes_at=None)
    if empty:
        return {"open-meteo": None, "7timer": None}
    now = FORECAST_NOW.astimezone(UTC)
    om = make_snapshot(
        "open-meteo",
        now - open_meteo_age,
        s1_open_meteo_points(S1_SHORT_END if short else S1_OM_END),
    )
    st = make_snapshot(
        "7timer",
        now - seventimer_age,
        s1_seventimer_points(S1_SHORT_END if short else S1_ST_END),
        issued_at=utc(2026, 11, 26, 0),
    )
    return {"open-meteo": om, "7timer": st}
