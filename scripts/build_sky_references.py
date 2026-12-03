# ruff: noqa: E501, B905, RUF007, S101, UP031  (one-off reference tooling)
"""Build tests/fixtures/sky/references.json from the raw responses (stage 6).

Deterministic and offline: reads tests/fixtures/sky/raw/, writes references.json.
All references come from JPL Horizons (USNO is unreachable from this network, see the README
next to the output): planet positions and transits here, Sun and Moon events, Moon phases and
illumination in sky_series_refs.py.

Run: docker compose -f docker-compose.dev.yml exec web python scripts/build_sky_references.py
"""

import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import sky_series_refs
from sky_horizons import COMMANDS, INTERVALS, MOMENTS

ROOT = Path("tests/fixtures/sky")
RAW = ROOT / "raw"
RETRIEVED = "2026-11-30"
MONTHS = {
    m: i
    for i, m in enumerate(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1
    )
}
ROW = re.compile(
    r"^\s*(\d{4})-(\w{3})-(\d{2}) (\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?,[^,]*,[^,]*,\s*([-\d.]+),\s*([-\d.]+),"
)


def rows(path: Path) -> list[tuple[datetime, float, float]]:
    result = json.loads(path.read_text(encoding="utf-8"))["result"]
    block = result.split("$$SOE")[1].split("$$EOE")[0]
    parsed = []
    for line in block.splitlines():
        match = ROW.match(line)
        if not match:
            continue
        year, month, day, hour, minute, second, frac, azimuth, altitude = match.groups()
        moment = datetime(
            int(year),
            MONTHS[month],
            int(day),
            int(hour),
            int(minute),
            int(second),
            tzinfo=UTC,
        )
        if frac:
            moment += timedelta(seconds=float(f"0.{frac}"))
        parsed.append((moment, float(azimuth), float(altitude)))
    return parsed


def iso(moment: datetime, seconds: bool = True) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ" if seconds else "%Y-%m-%dT%H:%MZ")


def transit(path: Path) -> datetime:
    """Moment the azimuth crosses 180 degrees, by linear interpolation."""
    data = rows(path)
    for (t0, a0, _), (t1, a1, _) in zip(data, data[1:]):
        if a0 < 180.0 <= a1:
            fraction = (180.0 - a0) / (a1 - a0)
            return t0 + (t1 - t0) * fraction
    raise ValueError(f"no meridian crossing in {path}")


def main() -> None:
    sources: dict[str, dict[str, str]] = {}
    positions = []
    transits = []
    for body, command in COMMANDS.items():
        sid = f"horizons-{body}-altaz"
        sources[sid] = {
            "title": f"JPL Horizons, {body.capitalize()} ({command}), airless apparent azimuth and elevation",
            "url": "https://ssd.jpl.nasa.gov/api/horizons.api?format=json&COMMAND='%s'&EPHEM_TYPE='OBSERVER'"
            "&CENTER='coord@399'&COORD_TYPE='GEODETIC'&SITE_COORD='20.4503,44.8233,0'&TIME_TYPE='UT'"
            "&QUANTITIES='4'&APPARENT='AIRLESS'&ANG_FORMAT='DEG'&CSV_FORMAT='YES'&EXTRA_PREC='YES'&TLIST='<JD list>'"
            % command,
            "retrieved": RETRIEVED,
            "raw": f"raw/horizons_positions_{body}.json",
            "notes": "Azimuth from north through east, elevation above the mathematical horizon, degrees; "
            "airless (no refraction), topocentric, observer at 0 m; time tags are UT (UTC); "
            "requested moments are whole minutes, Horizons tags differ by < 0.1 s.",
        }
        for stamp, (moment, azimuth, altitude) in zip(
            MOMENTS[body], rows(RAW / f"horizons_positions_{body}.json")
        ):
            requested = datetime.fromisoformat(stamp).replace(tzinfo=UTC)
            assert abs((moment - requested).total_seconds()) < 1.0, (body, stamp, moment)
            positions.append(
                {
                    "body": body,
                    "utc": iso(requested),
                    "altitude": round(altitude, 3),
                    "azimuth": round(azimuth, 3),
                    "source": sid,
                }
            )
        tid = f"horizons-{body}-transit"
        sources[tid] = {
            "title": f"JPL Horizons, {body.capitalize()}, upper meridian transit (azimuth 180 deg crossing)",
            "url": "https://ssd.jpl.nasa.gov/api/horizons.api?format=json&COMMAND='%s'&EPHEM_TYPE='OBSERVER'"
            "&CENTER='coord@399'&COORD_TYPE='GEODETIC'&SITE_COORD='20.4503,44.8233,0'&TIME_TYPE='UT'"
            "&QUANTITIES='4'&APPARENT='AIRLESS'&ANG_FORMAT='DEG'&CSV_FORMAT='YES'&EXTRA_PREC='YES'&TLIST='<31 JD, 10 s apart>'"
            % command,
            "retrieved": RETRIEVED,
            "raw": f"raw/horizons_transits_{body}.json",
            "notes": "Azimuth every 10 s for +-150 s around the transit; the transit is the linearly "
            "interpolated moment the airless azimuth crosses 180 deg (planets are south of the zenith at "
            "44.8 N, so this is the meridian crossing). UTC, accurate to about 1 s.",
        }
        start, stop = INTERVALS[body]
        moment = transit(RAW / f"horizons_transits_{body}.json")
        transits.append(
            {
                "body": body,
                "interval": [
                    iso(datetime.fromisoformat(start).replace(tzinfo=UTC), False),
                    iso(datetime.fromisoformat(stop).replace(tzinfo=UTC), False),
                ],
                "utc": iso(
                    moment.replace(microsecond=0)
                    if moment.microsecond < 500000
                    else moment.replace(microsecond=0) + timedelta(seconds=1)
                ),
                "source": tid,
            }
        )
    sources["horizons-venus-rts"] = {
        "title": "JPL Horizons, Venus, rise/transit/set search (cross-check of the Venus transit, 1-minute resolution)",
        "url": "https://ssd.jpl.nasa.gov/api/horizons.api?format=json&COMMAND='299'&EPHEM_TYPE='OBSERVER'"
        "&CENTER='coord@399'&COORD_TYPE='GEODETIC'&SITE_COORD='20.4503,44.8233,0'&TIME_TYPE='UT'"
        "&START_TIME='2026-05-15 12:00'&STOP_TIME='2026-05-16 12:00'&STEP_SIZE='1 minute'&QUANTITIES='4'"
        "&APPARENT='AIRLESS'&R_T_S_ONLY='YES'&TIME_DIGITS='SECONDS'",
        "retrieved": RETRIEVED,
        "raw": "raw/horizons_rts_venus.json",
        "notes": "Not used by tests; shows the minute-level Horizons RTS value (12:47:00 transit) against the "
        "10-second interpolation (12:46:36).",
    }
    sources |= sky_series_refs.sources()
    events = sky_series_refs.sun_events()
    moon_events, absent = sky_series_refs.moon_events()
    events += moon_events
    moon_phases, illumination = sky_series_refs.moon_phases_and_illumination()
    references = {
        "observer": {"latitude": 44.8233, "longitude": 20.4503, "elevation_m": 0},
        "sources": sources,
        "events": events,
        "absent": absent,
        "moon_phases": moon_phases,
        "moon_illumination": illumination,
        "positions": positions,
        "transits": transits,
    }
    (ROOT / "references.json").write_text(
        json.dumps(references, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"{len(positions)} positions, {len(transits)} transits, {len(events)} events, "
        f"{len(absent)} absent, {len(moon_phases)} phases, {len(illumination)} illumination"
    )


if __name__ == "__main__":
    main()
