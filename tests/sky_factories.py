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
from datetime import UTC, date, datetime, time, timedelta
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


# --- wire payloads of the S1 set (so that refresh_* can be run over it, stage 6 AC-49/50) --------

_CODE_BY_PERCENT = {percent: code for code, percent in CLOUD_PERCENT.items()}
_CODE_BY_WIND = {bound: code for code, bound in WIND_LOWER_BOUND.items()}


def om_payload(points: Iterable[ForecastPoint]) -> dict[str, Any]:
    """An Open-Meteo response body (the wire format of the fixture) carrying the given points."""
    batch = sorted(points, key=lambda p: p.time)
    return {
        "latitude": 44.83,
        "longitude": 20.44,
        "utc_offset_seconds": 0,
        "hourly_units": {"time": "iso8601", "wind_speed_10m": "m/s"},
        "hourly": {
            "time": [p.time.strftime("%Y-%m-%dT%H:%M") for p in batch],
            "cloud_cover": [p.cloud_cover for p in batch],
            "cloud_cover_low": [p.cloud_low for p in batch],
            "cloud_cover_mid": [p.cloud_mid for p in batch],
            "cloud_cover_high": [p.cloud_high for p in batch],
            "precipitation": [
                None if p.precipitation_mm is None else float(p.precipitation_mm) for p in batch
            ],
            "wind_speed_10m": [
                None if p.wind_speed is None else float(p.wind_speed) for p in batch
            ],
        },
    }


def st_payload(points: Iterable[ForecastPoint], init: datetime) -> dict[str, Any]:
    """A 7Timer ASTRO response body carrying the given points (built from raw scale codes)."""
    series = []
    for point in sorted(points, key=lambda p: p.time):
        assert point.cloud_cover is not None and point.wind_speed is not None
        series.append(
            {
                "timepoint": int((point.time - init).total_seconds() // 3600),
                "cloudcover": _CODE_BY_PERCENT[point.cloud_cover],
                "seeing": -9999 if point.seeing is None else point.seeing,
                "transparency": -9999 if point.transparency is None else point.transparency,
                "wind10m": {"direction": "N", "speed": _CODE_BY_WIND[Decimal(point.wind_speed)]},
                "prec_type": point.precipitation_type or "none",
            }
        )
    return {"product": "astro", "init": init.strftime("%Y%m%d%H"), "dataseries": series}


def s1_open_meteo_payload(cloud_by_day: dict[date, int] | None = None) -> dict[str, Any]:
    """The S1 Open-Meteo hours as a response; `cloud_by_day` sets the cloud cover of 19-22Z."""
    points = s1_open_meteo_points()
    for point in points:
        if cloud_by_day and point.time.date() in cloud_by_day and 19 <= point.time.hour <= 22:
            point.cloud_cover = cloud_by_day[point.time.date()]
    return om_payload(points)


def s1_seventimer_payload(code_by_day: dict[date, int] | None = None) -> dict[str, Any]:
    """The S1 7Timer points as a response; `code_by_day` sets the cloud code of 18Z and 21Z."""
    points = s1_seventimer_points()
    for point in points:
        if code_by_day and point.time.date() in code_by_day and point.time.hour in (18, 21):
            point.cloud_cover = CLOUD_PERCENT[code_by_day[point.time.date()]]
    return st_payload(points, utc(2026, 11, 26, 0))


# --- stage 6: sky nights (spec 6.3.8) ------------------------------------------------------------

PLANET_BODIES = ("mercury", "venus", "mars", "jupiter", "saturn")  # the order of `PLANETS`
N1_DATE = date(2026, 12, 4)
N1_COMPUTED_AT = datetime(2026, 12, 4, 1, 17, tzinfo=UTC)
# Spec 6.3.8, set N1: synthetic values that check the display, not the astronomy.
N1_FIELDS: dict[str, Any] = {
    "latitude": Decimal("44.8233"),
    "longitude": Decimal("20.4503"),
    "computed_at": N1_COMPUTED_AT,
    "sunset": datetime(2026, 12, 4, 15, 58, 10, tzinfo=UTC),
    "civil_dusk": datetime(2026, 12, 4, 16, 30, 40, tzinfo=UTC),
    "nautical_dusk": datetime(2026, 12, 4, 17, 6, 20, tzinfo=UTC),
    "astronomical_dusk": datetime(2026, 12, 4, 17, 22, 40, tzinfo=UTC),
    "astronomical_dawn": datetime(2026, 12, 5, 4, 58, 0, tzinfo=UTC),
    "nautical_dawn": datetime(2026, 12, 5, 5, 30, 0, tzinfo=UTC),
    "civil_dawn": datetime(2026, 12, 5, 6, 6, 0, tzinfo=UTC),
    "sunrise": datetime(2026, 12, 5, 6, 38, 0, tzinfo=UTC),
    "moonrise": datetime(2026, 12, 4, 13, 40, 0, tzinfo=UTC),
    "moonset": datetime(2026, 12, 5, 3, 10, 0, tzinfo=UTC),
    "moon_transit": datetime(2026, 12, 4, 20, 25, 0, tzinfo=UTC),
    "moon_up_at_start": False,
    "moon_phase": "waxing_gibbous",
    "moon_phase_at": None,
    "moon_illumination": 78,
}
_DATETIME_FIELDS = [
    k for k, v in N1_FIELDS.items() if isinstance(v, datetime) and k != "computed_at"
]


def _n1_visible(body: str) -> dict[str, Any] | None:
    """The N1 values of a planet, or None if it is not visible in N1."""
    d4, d5 = (2026, 12, 4), (2026, 12, 5)
    return {
        "venus": {
            "visible_from": utc(*d4, 16, 30) + timedelta(seconds=40),
            "visible_until": utc(*d4, 17, 40),
            "best_time": utc(*d4, 16, 30) + timedelta(seconds=40),
            "best_altitude": Decimal("18.0"),
            "best_azimuth": Decimal("225.0"),
        },
        "saturn": {
            "visible_from": utc(*d4, 16, 45),
            "visible_until": utc(*d4, 21, 50),
            "best_time": utc(*d4, 17, 55),
            "best_altitude": Decimal("32.4"),
            "best_azimuth": Decimal("180.4"),
        },
        "jupiter": {
            "visible_from": utc(*d4, 19, 30),
            "visible_until": utc(*d5, 6, 6),
            "best_time": utc(*d5, 2, 10),
            "best_altitude": Decimal("64.0"),
            "best_azimuth": Decimal("181.0"),
        },
    }.get(body)


def _spare_visible(body: str) -> dict[str, Any]:
    """Visible-planet values for the planets that N1 shows as invisible (variant 'all five')."""
    index = PLANET_BODIES.index(body)
    start = utc(2026, 12, 4, 18 + index % 2, 0)
    return {
        "visible_from": start,
        "visible_until": start + timedelta(hours=2),
        "best_time": start + timedelta(hours=1),
        "best_altitude": Decimal("20.0") + index,
        "best_azimuth": Decimal("100.0") + 10 * index,
    }


ALL_PLANETS_VISIBLE: dict[str, dict[str, Any] | None] = {
    body: (_n1_visible(body) or _spare_visible(body)) for body in PLANET_BODIES
}
NO_PLANETS_VISIBLE: dict[str, dict[str, Any] | None] = dict.fromkeys(PLANET_BODIES)


def make_night(
    day: date,
    *,
    planets: dict[str, dict[str, Any] | None] | None = None,
    **overrides: Any,
):
    """A `SkyTonight` row with five `SkyPlanet` rows: the set N1 shifted to `day`.

    `overrides` are fields of `SkyTonight` (absolute values, applied after the shift);
    `planets` maps a body to `None` (not visible) or to a dict of `SkyPlanet` fields (merged over
    the N1 values of that planet; a planet that is invisible in N1 needs all five visibility
    fields; datetimes are written for N1 and shifted with the night). Bodies not mentioned keep
    their N1 state, moved to `day`.
    """
    from apps.sky.models import SkyPlanet, SkyTonight

    shift = timedelta(days=(day - N1_DATE).days)
    fields = dict(N1_FIELDS)
    for name in _DATETIME_FIELDS:
        if fields[name] is not None:
            fields[name] = fields[name] + shift
    fields.update(overrides)
    night = SkyTonight.objects.create(date=day, **fields)

    rows = []
    for order, body in enumerate(PLANET_BODIES, start=1):
        if planets is not None and body in planets:
            wanted = planets[body]
            values = None if wanted is None else {**(_n1_visible(body) or {}), **wanted}
        else:
            values = _n1_visible(body)
        base: dict[str, Any] = dict.fromkeys(
            ("visible_from", "visible_until", "best_time", "best_altitude", "best_azimuth")
        )
        if values is not None:  # planet datetimes are written for N1 and move with the night
            base.update({k: v + shift if isinstance(v, datetime) else v for k, v in values.items()})
        rows.append(
            SkyPlanet(
                night=night, body=body, sort_order=order, is_visible=values is not None, **base
            )
        )
    SkyPlanet.objects.bulk_create(rows)
    return night


def make_n1_range() -> list:
    """N1-range (6.3.8): 2025-01-01, 2026-11-01, 2026-12-04 .. 2026-12-11 and 2027-02-02."""
    days = [date(2025, 1, 1), date(2026, 11, 1)]
    days += [date(2026, 12, 4) + timedelta(days=n) for n in range(8)]
    days.append(date(2027, 2, 2))
    return [make_night(day) for day in days]


def make_n2() -> list:
    """N2 (6.3.8): the nights of Fri 2026-11-27 and Sat 2026-11-28, Moon up in the window."""
    nights = []
    for day in (date(2026, 11, 27), date(2026, 11, 28)):
        nights.append(
            make_night(
                day,
                moonrise=utc(day.year, day.month, day.day, 15),
                moonset=utc(day.year, day.month, day.day, 4) + timedelta(days=1),
                moon_up_at_start=False,
                moon_illumination=80,
                astronomical_dusk=utc(day.year, day.month, day.day, 17, 22) + timedelta(seconds=40),
            )
        )
    return nights


def make_record(night: date = date(2026, 11, 27), **overrides: Any):
    """A valid `ForecastRecord` of an observing night (window 19-22Z, computed a day before)."""
    from apps.sky.models import ForecastRecord

    start = utc(night.year, night.month, night.day, 19)
    fields: dict[str, Any] = {
        "night": night,
        "window_start": start,
        "window_end": start + timedelta(hours=3),
        "verdict": "go",
        "reasons": [{"code": "clear", "cloud": 15, "wind": None, "source": None}],
        "cloud_open_meteo": 15,
        "cloud_seventimer": 13,
        "seeing": 4,
        "transparency": 3,
        "wind_max": Decimal("3.5"),
        "precipitation": False,
        "moon_note": "",
        "open_meteo_fetched_at": start - timedelta(hours=30),
        "seventimer_fetched_at": start - timedelta(hours=32),
        "computed_at": start - timedelta(hours=20),
    }
    fields.update(overrides)
    return ForecastRecord.objects.create(**fields)


# --- critique fixes, stage E1: nights covered by data at an explicit moment

T1 = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)  # Thursday 16:00 Belgrade; nights 10, 11, 12 Dec
T2 = datetime(2026, 12, 10, 22, 30, tzinfo=UTC)  # Thursday 23:30; the evening is over: 11, 12, 13
T3 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)  # Monday 10:00; the next observatory evening: Fri 11
PHONE = "011 303-2133"
PHONE_HREF = "tel:+381113032133"
EMAIL = "adrb@adrb.org"


def make_site_settings(
    phone: str = PHONE,
    email: str = EMAIL,
    *,
    directions_sr: str | None = None,
    directions_en: str | None = None,
):
    """Conditions S of the critique spec: phone and e-mail of the society (the rest is kept).

    `directions_sr` / `directions_en` fill "How to get there" (critique stage E2); None keeps it.
    """
    from apps.core.models import SiteSettings

    settings = SiteSettings.load()
    settings.phone = phone
    settings.email = email
    if directions_sr is not None:
        settings.directions_sr = directions_sr
    if directions_en is not None:
        settings.directions_en = directions_en
    settings.save()
    return settings


def make_observatory_hours(weekdays: Sequence[int] = (5, 6)):
    """Conditions H: Fri+Sat from 20:00, all year, no closing time (window 20:00-23:00)."""
    return make_hours(weekdays=list(weekdays), opens_at=time(20, 0), closes_at=None, season="all")


def make_cover(
    days: Iterable[date],
    *,
    now: datetime,
    om_cloud: int = 10,
    st_cloud: int = 13,
    clouds: dict[date, tuple[int, int]] | None = None,
    open_meteo_age: timedelta = timedelta(minutes=30),
    seventimer_age: timedelta = timedelta(hours=2),
) -> dict[str, ForecastSnapshot]:
    """Both sources cover the whole UTC day of every date in `days` ("cover the night D").

    Open-Meteo is hourly, 7Timer every 3 hours. `clouds[day] = (open_meteo, seventimer)` percent
    overrides the cloud cover of one day; the snapshots were fetched `*_age` before `now`.
    """
    clouds = clouds or {}
    om_points: list[ForecastPoint] = []
    st_points: list[ForecastPoint] = []
    for day in sorted(days):
        om_value, st_value = clouds.get(day, (om_cloud, st_cloud))
        for hour in range(24):
            om_points.append(om_point(utc(day.year, day.month, day.day, hour), om_value))
        for hour in range(0, 24, 3):
            point = st_point(utc(day.year, day.month, day.day, hour), 2)
            point.cloud_cover = st_value
            st_points.append(point)
    return {
        "open-meteo": make_snapshot("open-meteo", now - open_meteo_age, om_points),
        "7timer": make_snapshot("7timer", now - seventimer_age, st_points, issued_at=now),
    }
