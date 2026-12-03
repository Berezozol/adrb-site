# ruff: noqa: E501, B905, S101, RUF007  (one-off reference tooling)
"""Sun and Moon references from JPL Horizons tables (used by build_sky_references.py).

Offline: reads tests/fixtures/sky/raw/horizons_series_*.json recorded by
`scripts/sky_horizons.py series`.

Definitions (spec decision 5), implemented on airless apparent Horizons rows:
- Sun events: the Sun's centre crosses -0.8333 deg (sunrise/sunset), -6, -12, -18 deg.
- Moon rise/set: the Moon's centre crosses -(34' + semi-diameter), i.e. the upper limb is on
  the horizon with 34' refraction; semi-diameter = Ang-diam / 2 from the same row (topocentric).
- Moon transit: the azimuth crosses 180 deg upward.
- Phases: the Moon-Sun difference of geocentric apparent ecliptic longitudes crosses 0/90/180/270.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sky_horizons import SERIES

RAW = Path("tests/fixtures/sky/raw")
RETRIEVED = "2026-11-30"
BELGRADE = ZoneInfo("Europe/Belgrade")
REFRACTION = 34.0 / 60.0
SUN_HORIZON = -0.8333
SUN_EVENTS = (
    ("sunset", SUN_HORIZON, False),
    ("civil_dusk", -6.0, False),
    ("nautical_dusk", -12.0, False),
    ("astronomical_dusk", -18.0, False),
    ("astronomical_dawn", -18.0, True),
    ("nautical_dawn", -12.0, True),
    ("civil_dawn", -6.0, True),
    ("sunrise", SUN_HORIZON, True),
)
SUN_NIGHTS = {
    "R1": ("2026-03-20", "sun_r1r2"),
    "R2": ("2026-03-28", "sun_r1r2"),
    "R3": ("2026-06-21", "sun_r3"),
    "R4": ("2026-10-24", "sun_r4"),
    "R5": ("2026-12-21", "sun_r5"),
}
MOON_DAYS = [
    ("R1", "2026-03-20", "moon_r1r2"),
    ("R2", "2026-03-28", "moon_r1r2"),
    ("R3", "2026-06-21", "moon_r3"),
    ("R4", "2026-10-24", "moon_r4r7r8"),
    ("R5", "2026-12-21", "moon_r5r6"),
    ("R6", "2026-12-23", "moon_r5r6"),
    ("R7", "2026-11-08", "moon_r4r7r8"),
    ("R8", "2026-11-04", "moon_r4r7r8"),
    ("R8", "2026-11-19", "moon_r8b"),
]
# 00:00 local of D+1 for every night (UTC), plus the full and the new Moon of R6 and R7.
ILLUMINATION_MOMENTS = [
    "2026-03-20T23:00",
    "2026-03-28T23:00",
    "2026-06-21T22:00",
    "2026-10-24T22:00",
    "2026-12-21T23:00",
    "2026-12-23T23:00",
    "2026-11-08T23:00",
    "2026-11-04T23:00",
    "2026-11-19T23:00",
    "2026-12-24T01:00",
    "2026-11-09T07:00",
]
HORIZONS = "https://ssd.jpl.nasa.gov/api/horizons.api?format=json"
SITE = "&CENTER='coord@399'&COORD_TYPE='GEODETIC'&SITE_COORD='20.4503,44.8233,0'&TIME_TYPE='UT'"
GEOCENTRE = "&CENTER='500@399'&COORD_TYPE='GEODETIC'&SITE_COORD='20.4503,44.8233,0'&TIME_TYPE='UT'"


def iso(moment: datetime, seconds: bool = True) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ" if seconds else "%Y-%m-%dT%H:%MZ")


def near_second(moment: datetime) -> str:
    return iso(
        moment.replace(microsecond=0) + timedelta(seconds=1 if moment.microsecond >= 500000 else 0)
    )


def series(name: str) -> list[tuple[datetime, list[float]]]:
    """Rows of a Horizons table: UTC moment and the numeric columns after the two flag columns."""
    path = RAW / f"horizons_series_{name}.json"
    block = (
        json.loads(path.read_text(encoding="utf-8"))["result"].split("$$SOE")[1].split("$$EOE")[0]
    )
    parsed = []
    for line in block.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 5:
            continue
        moment = datetime.strptime(parts[0], "%Y-%b-%d %H:%M").replace(tzinfo=UTC)
        parsed.append((moment, [float(value) for value in parts[3:] if value]))
    return parsed


def crossings(data: list[tuple[datetime, float]], threshold: float, rising: bool) -> list[datetime]:
    """Moments the value crosses `threshold` upward (rising) or downward, linear between rows."""
    found = []
    for (t0, v0), (t1, v1) in zip(data, data[1:]):
        if (rising and v0 < threshold <= v1) or (not rising and v0 >= threshold > v1):
            found.append(t0 + (t1 - t0) * ((threshold - v0) / (v1 - v0)))
    return found


def url(command: str, name: str) -> str:
    _, start, stop, step, quantities, centre = SERIES[name]
    return (
        f"{HORIZONS}&COMMAND='{command}'&OBJ_DATA='NO'&MAKE_EPHEM='YES'&EPHEM_TYPE='OBSERVER'"
        f"{SITE if centre == 'coord@399' else GEOCENTRE}&START_TIME='{start}'&STOP_TIME='{stop}'"
        f"&STEP_SIZE='{step}'&QUANTITIES='{quantities}'&APPARENT='AIRLESS'&ANG_FORMAT='DEG'&CSV_FORMAT='YES'"
    )


def sources() -> dict[str, dict[str, str]]:
    result = {}
    for name in sorted({value[1] for value in SUN_NIGHTS.values()}):
        result[f"horizons-sun-{name[4:]}"] = {
            "title": "JPL Horizons, Sun, topocentric airless apparent elevation every minute",
            "url": url("10", name),
            "retrieved": RETRIEVED,
            "raw": f"raw/horizons_series_{name}.json",
            "notes": "Event = the minute table crosses the altitude of the Sun's centre (airless apparent, "
            "no refraction) of -0.8333 deg (sunrise/sunset: 50' = 34' refraction + 16' radius), -6, -12, -18 deg "
            "(twilights); linear interpolation between minute rows (error < 1 s). UTC, not rounded. "
            "Horizons does not apply the 34' constant itself: the definition is applied by the build script.",
        }
    for name in sorted({value[2] for value in MOON_DAYS}):
        result[f"horizons-moon-{name[5:]}"] = {
            "title": "JPL Horizons, Moon, topocentric airless apparent azimuth, elevation and angular diameter every minute",
            "url": url("301", name),
            "retrieved": RETRIEVED,
            "raw": f"raw/horizons_series_{name}.json",
            "notes": "Moonrise/moonset = the minute table crosses the altitude of the Moon's centre of "
            "-(34' + semi-diameter) (upper limb on the horizon with 34' refraction; semi-diameter = Ang-diam/2 "
            "of the same row, topocentric); transit = azimuth crossing 180 deg upward (the Moon culminates "
            "south of the zenith at 44.8 N). Interval = the UTC day; linear interpolation between minute rows "
            "(error about 1 s); UTC, not rounded.",
        }
    result["horizons-sun-ecliptic-hourly"] = {
        "title": "JPL Horizons, Sun, geocentric apparent ecliptic longitude (ObsEcLon), hourly, 2025-12-31 .. 2027-01-02",
        "url": url("10", "hourly_sun"),
        "retrieved": RETRIEVED,
        "raw": "raw/horizons_series_hourly_sun.json",
        "notes": "Used with the Moon table for the moments of the principal phases.",
    }
    result["horizons-moon-phases"] = {
        "title": "JPL Horizons, Moon and Sun, geocentric apparent ecliptic longitudes, hourly (principal phases 2026)",
        "url": url("301", "hourly_moon") + "  +  " + url("10", "hourly_sun"),
        "retrieved": RETRIEVED,
        "raw": "raw/horizons_series_hourly_moon.json",
        "notes": "Second raw file: raw/horizons_series_hourly_sun.json. Principal phase = the Moon-Sun difference "
        "of apparent geocentric ecliptic longitudes crosses 0, 90, 180, 270 deg (the Astronomical Almanac / USNO "
        "definition), cubic interpolation of four hourly rows (error < 1 s); UTC. Fifty phases in 2026.",
    }
    result["horizons-moon-ecliptic-hourly"] = {
        "title": "JPL Horizons, Moon, geocentric apparent ecliptic longitude (ObsEcLon) and illuminated fraction (Illu%), hourly",
        "url": url("301", "hourly_moon"),
        "retrieved": RETRIEVED,
        "raw": "raw/horizons_series_hourly_moon.json",
        "notes": "Illumination = Horizons Illu% (geocentric, percent of the lit disc) at whole hours, UTC.",
    }
    return result


def sun_events() -> list[dict[str, Any]]:
    events = []
    for night, (day, name) in SUN_NIGHTS.items():
        local_noon = datetime.fromisoformat(day).replace(hour=12)
        start = local_noon.replace(tzinfo=BELGRADE).astimezone(UTC)
        end = (local_noon + timedelta(days=1)).replace(tzinfo=BELGRADE).astimezone(UTC)
        data = [(t, v[1]) for t, v in series(name) if start <= t <= end]
        for kind, threshold, rising in SUN_EVENTS:
            found = crossings(data, threshold, rising)
            assert len(found) == 1, (night, kind, found)
            events.append(
                {
                    "night": night,
                    "kind": kind,
                    "interval": [iso(start, False), iso(end, False)],
                    "utc": near_second(found[0]),
                    "source": f"horizons-sun-{name[4:]}",
                }
            )
    return events


def moon_events() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    events, absent = [], []
    for night, day, name in MOON_DAYS:
        start = datetime.fromisoformat(day).replace(tzinfo=UTC)
        end = start + timedelta(days=1)
        rows = [(t, v) for t, v in series(name) if start <= t <= end]
        limb = [(t, v[1] + REFRACTION + v[2] / 2 / 3600) for t, v in rows]
        azimuth = [(t, v[0]) for t, v in rows]
        transits = [
            t0 + (t1 - t0) * ((180.0 - a0) / (a1 - a0))
            for (t0, a0), (t1, a1) in zip(azimuth, azimuth[1:])
            if a0 < 180.0 <= a1 < a0 + 5
        ]
        found = {
            "moonrise": crossings(limb, 0.0, True),
            "moonset": crossings(limb, 0.0, False),
            "moon_transit": transits,
        }
        sid = f"horizons-moon-{name[5:]}"
        interval = [iso(start, False), iso(end, False)]
        for kind, moments in found.items():
            assert len(moments) <= 1, (night, day, kind, moments)
            if moments:
                events.append(
                    {
                        "night": night,
                        "kind": kind,
                        "interval": interval,
                        "utc": near_second(moments[0]),
                        "source": sid,
                    }
                )
            else:
                absent.append({"night": night, "kind": kind, "interval": interval, "source": sid})
    return events, absent


def _cubic_root(points: list[tuple[float, float]]) -> float:
    """Root in [x1, x2] of the cubic through four (x, y) points (bisection)."""

    def poly(x: float) -> float:
        total = 0.0
        for i, (xi, yi) in enumerate(points):
            term = yi
            for j, (xj, _) in enumerate(points):
                if i != j:
                    term *= (x - xj) / (xi - xj)
            total += term
        return total

    a, b = points[1][0], points[2][0]
    for _ in range(60):
        m = (a + b) / 2
        a, b = (m, b) if poly(m) < 0.0 else (a, m)
    return (a + b) / 2


def moon_phases_and_illumination() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    sun = {t: v[0] for t, v in series("hourly_sun")}
    moon = dict(series("hourly_moon"))
    times = sorted(sun)
    elongation = [(t, (moon[t][1] - sun[t]) % 360.0) for t in times]
    kinds = {0: "new_moon", 90: "first_quarter", 180: "full_moon", 270: "last_quarter"}
    lo, hi = datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC)
    phases = []
    for angle, kind in kinds.items():
        diff = [(t, ((e - angle + 180.0) % 360.0) - 180.0) for t, e in elongation]
        for index in range(1, len(diff) - 2):
            (t0, g0), (_, g1) = diff[index], diff[index + 1]
            if g0 < 0.0 <= g1 and g1 - g0 < 10.0:
                points = [
                    ((t - t0).total_seconds() / 3600.0, g) for t, g in diff[index - 1 : index + 3]
                ]
                moment = t0 + timedelta(hours=_cubic_root(points))
                if lo <= moment < hi:
                    phases.append((moment, kind))
    phases.sort()
    source = "horizons-moon-phases"
    moon_phases = [
        {"kind": kind, "utc": near_second(moment), "source": source} for moment, kind in phases
    ]
    illumination = []
    for stamp in ILLUMINATION_MOMENTS:
        moment = datetime.fromisoformat(stamp).replace(tzinfo=UTC)
        illumination.append(
            {
                "utc": iso(moment),
                "percent": round(moon[moment][0], 3),
                "source": "horizons-moon-ecliptic-hourly",
            }
        )
    return moon_phases, illumination
