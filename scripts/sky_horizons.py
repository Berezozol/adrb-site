# ruff: noqa: E501  (one-off reference tooling)
"""Record JPL Horizons reference data for planet positions and transits (stage 6).

One request per planet and kind, one thread, 2 s pause, User-Agent
"adrb-site/fixtures". Raw JSON responses go to tests/fixtures/sky/raw/.
Positions: airless apparent azimuth/elevation (QUANTITIES=4, APPARENT=AIRLESS)
for an observer at 44.8233 N, 20.4503 E, 0 m (CENTER=coord@399).
Transits: azimuth every 10 s for +-150 s around the approximate transit time
(found locally with Skyfield, selection only); the reference transit is the
moment the airless azimuth crosses 180 deg, interpolated by build step.
(Horizons rise/transit/set search, R_T_S_ONLY=YES, has only 1-minute resolution;
it was recorded once for Venus as a cross-check: raw/horizons_rts_venus.json.)

Series (kind "series"): minute or hourly tables of the Sun and the Moon, used to find
Sun and Moon events, Moon phases and illumination (see SERIES and the tests README).

Run: docker compose -f docker-compose.dev.yml exec web python scripts/sky_horizons.py positions|transits [body ...]
     docker compose -f docker-compose.dev.yml exec web python scripts/sky_horizons.py series [name ...]
"""

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

URL = "https://ssd.jpl.nasa.gov/api/horizons.api"
RAW = Path("tests/fixtures/sky/raw")
HEADERS = {"User-Agent": "adrb-site/fixtures"}
COMMANDS = {"mercury": "199", "venus": "299", "mars": "499", "jupiter": "599", "saturn": "699"}

# Reference moments (UTC), chosen with scripts/sky_pick_planets.py: the planet is
# at least 10 degrees up with the Sun below -6 degrees (Mercury: only just).
MOMENTS = {
    "venus": ["2026-05-15T18:40", "2026-05-15T19:00", "2026-05-15T19:20"],
    "mars": ["2026-10-15T23:40", "2026-10-16T02:00", "2026-10-16T04:20"],
    "jupiter": ["2026-12-01T22:30", "2026-12-02T01:00", "2026-12-02T03:50"],
    "saturn": ["2026-10-15T17:00", "2026-10-15T21:45", "2026-10-16T02:30"],
    "mercury": ["2026-11-22T04:30", "2026-11-22T04:50", "2026-11-22T05:05"],
}
# Transit search intervals (UTC): noon to noon around the night of MOMENTS.
INTERVALS = {
    "venus": ("2026-05-15 12:00", "2026-05-16 12:00"),
    "mars": ("2026-10-15 12:00", "2026-10-16 12:00"),
    "jupiter": ("2026-12-01 12:00", "2026-12-02 12:00"),
    "saturn": ("2026-10-15 12:00", "2026-10-16 12:00"),
    "mercury": ("2026-11-21 12:00", "2026-11-22 12:00"),
}


# name: (command, start UTC, stop UTC, step, quantities, centre)
TOPO = "coord@399"
GEO = "500@399"
SERIES = {
    # Sun, topocentric airless apparent azimuth/elevation every minute (nights R1..R5).
    "sun_r1r2": ("10", "2026-03-20 10:00", "2026-03-29 12:00", "1 min", "4", TOPO),
    "sun_r3": ("10", "2026-06-21 09:00", "2026-06-22 11:00", "1 min", "4", TOPO),
    "sun_r4": ("10", "2026-10-24 09:00", "2026-10-25 12:00", "1 min", "4", TOPO),
    "sun_r5": ("10", "2026-12-21 10:00", "2026-12-22 12:00", "1 min", "4", TOPO),
    # Moon, topocentric azimuth/elevation and angular diameter every minute (UTC days of R1..R8).
    "moon_r1r2": ("301", "2026-03-20 00:00", "2026-03-30 00:00", "1 min", "4,13", TOPO),
    "moon_r3": ("301", "2026-06-21 00:00", "2026-06-22 00:00", "1 min", "4,13", TOPO),
    "moon_r4r7r8": ("301", "2026-10-24 00:00", "2026-11-09 00:00", "1 min", "4,13", TOPO),
    "moon_r8b": ("301", "2026-11-19 00:00", "2026-11-20 00:00", "1 min", "4,13", TOPO),
    "moon_r5r6": ("301", "2026-12-21 00:00", "2026-12-24 00:00", "1 min", "4,13", TOPO),
    # Geocentric hourly tables for 2026: ecliptic longitudes (31) and, for the Moon, illuminated fraction (10).
    "hourly_sun": ("10", "2025-12-31 00:00", "2027-01-02 00:00", "1 h", "31", GEO),
    "hourly_moon": ("301", "2025-12-31 00:00", "2027-01-02 00:00", "1 h", "10,31", GEO),
}


def julian_day(stamp: str) -> float:
    moment = datetime.fromisoformat(stamp).replace(tzinfo=UTC)
    return moment.timestamp() / 86400.0 + 2440587.5


def params(body: str, kind: str) -> dict[str, str]:
    common = {
        "format": "json",
        "COMMAND": f"'{COMMANDS[body]}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": "'coord@399'",
        "COORD_TYPE": "'GEODETIC'",
        "SITE_COORD": "'20.4503,44.8233,0'",
        "TIME_TYPE": "'UT'",
        "ANG_FORMAT": "'DEG'",
        "CSV_FORMAT": "'YES'",
    }
    if kind == "positions":
        tlist = " ".join(f"{julian_day(m):.6f}" for m in MOMENTS[body])
        return common | {
            "TLIST": f"'{tlist}'",
            "QUANTITIES": "'4'",
            "APPARENT": "'AIRLESS'",
            "EXTRA_PREC": "'YES'",
        }
    centre = approximate_transit(body)
    tlist = " ".join(f"{centre + k * 10 / 86400:.7f}" for k in range(-15, 16))
    return common | {
        "TLIST": f"'{tlist}'",
        "QUANTITIES": "'4'",
        "APPARENT": "'AIRLESS'",
        "EXTRA_PREC": "'YES'",
    }


def approximate_transit(body: str) -> float:
    """Julian day (UT) of the planet's upper transit, from the local ephemeris."""
    from skyfield import almanac
    from skyfield.api import load, load_file, wgs84

    eph = load_file("apps/sky/data/de440s-excerpt.bsp")
    ts = load.timescale(builtin=True)
    names = {
        "mercury": "mercury",
        "venus": "venus",
        "mars": "mars barycenter",
        "jupiter": "jupiter barycenter",
        "saturn": "saturn barycenter",
    }
    geo = wgs84.latlon(44.8233, 20.4503, elevation_m=0)
    start, stop = INTERVALS[body]
    t0 = ts.from_datetime(datetime.fromisoformat(start).replace(tzinfo=UTC))
    t1 = ts.from_datetime(datetime.fromisoformat(stop).replace(tzinfo=UTC))
    times = almanac.find_transits(eph["earth"] + geo, eph[names[body]], t0, t1)
    return float(times.ut1[0]) if len(times) else float("nan")


def series_params(name: str) -> dict[str, str]:
    command, start, stop, step, quantities, centre = SERIES[name]
    return {
        "format": "json",
        "COMMAND": f"'{command}'",
        "OBJ_DATA": "'NO'",
        "MAKE_EPHEM": "'YES'",
        "EPHEM_TYPE": "'OBSERVER'",
        "CENTER": f"'{centre}'",
        "COORD_TYPE": "'GEODETIC'",
        "SITE_COORD": "'20.4503,44.8233,0'",
        "TIME_TYPE": "'UT'",
        "ANG_FORMAT": "'DEG'",
        "CSV_FORMAT": "'YES'",
        "START_TIME": f"'{start}'",
        "STOP_TIME": f"'{stop}'",
        "STEP_SIZE": f"'{step}'",
        "QUANTITIES": f"'{quantities}'",
        "APPARENT": "'AIRLESS'",
    }


def main() -> None:
    kind = sys.argv[1]
    if kind == "series":
        RAW.mkdir(parents=True, exist_ok=True)
        with httpx.Client(headers=HEADERS, timeout=180) as client:
            for index, name in enumerate(sys.argv[2:] or list(SERIES)):
                if index:
                    time.sleep(2)
                response = client.get(URL, params=series_params(name))
                path = RAW / f"horizons_series_{name}.json"
                path.write_text(response.text, encoding="utf-8")
                print(name, response.status_code, len(response.text), path)
        return
    bodies = sys.argv[2:] or list(COMMANDS)
    RAW.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers=HEADERS, timeout=60) as client:
        for index, body in enumerate(bodies):
            if index:
                time.sleep(2)
            response = client.get(URL, params=params(body, kind))
            path = RAW / f"horizons_{kind}_{body}.json"
            path.write_text(response.text, encoding="utf-8")
            print(body, kind, response.status_code, len(response.text), path)


if __name__ == "__main__":
    main()
