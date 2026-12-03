"""Compare Skyfield (local excerpt) with the recorded Horizons references (informational).

Prints the differences per kind of reference and the worst case for each kind. This is the
check that the references and the planned astronomy.py definitions agree; the real tests
(AC-4 ... AC-11) are written by qa-engineer against references.json.

Run: docker compose -f docker-compose.dev.yml exec web python scripts/sky_crosscheck.py
"""

import json
from collections import defaultdict
from datetime import UTC, datetime

from skyfield import almanac
from skyfield.api import load, load_file, wgs84

with open("tests/fixtures/sky/references.json", encoding="utf-8") as handle:
    ref = json.load(handle)
eph = load_file("apps/sky/data/de440s-excerpt.bsp")
ts = load.timescale(builtin=True)
names = {
    "mercury": "mercury",
    "venus": "venus",
    "mars": "mars barycenter",
    "jupiter": "jupiter barycenter",
    "saturn": "saturn barycenter",
}
obs = eph["earth"] + wgs84.latlon(44.8233, 20.4503, elevation_m=0)
sun, moon = eph["sun"], eph["moon"]
SUN_HORIZONS = {
    "sunset": -0.8333,
    "sunrise": -0.8333,
    "civil_dusk": -6.0,
    "civil_dawn": -6.0,
    "nautical_dusk": -12.0,
    "nautical_dawn": -12.0,
    "astronomical_dusk": -18.0,
    "astronomical_dawn": -18.0,
}
RISING = {"sunrise", "civil_dawn", "nautical_dawn", "astronomical_dawn", "moonrise"}

worst: dict[str, float] = defaultdict(float)
count: dict[str, int] = defaultdict(int)


def utc(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def record(kind: str, delta: float) -> None:
    worst[kind] = max(worst[kind], abs(delta))
    count[kind] += 1


for p in ref["positions"]:
    t = ts.from_datetime(utc(p["utc"]))
    alt, az, _ = obs.at(t).observe(eph[names[p["body"]]]).apparent().altaz()
    record("planet altitude, deg", alt.degrees - p["altitude"])
    record("planet azimuth, deg", (az.degrees - p["azimuth"] + 180) % 360 - 180)
for tr in ref["transits"]:
    t0, t1 = (ts.from_datetime(utc(x)) for x in tr["interval"])
    found = almanac.find_transits(obs, eph[names[tr["body"]]], t0, t1)
    record("planet transit, s", (found[0].utc_datetime() - utc(tr["utc"])).total_seconds())

for ev in ref["events"]:
    t0, t1 = (ts.from_datetime(utc(x)) for x in ev["interval"])
    kind = ev["kind"]
    if kind == "moon_transit":
        found = almanac.find_transits(obs, moon, t0, t1)
    else:
        body = moon if kind.startswith("moon") else sun
        finder = almanac.find_risings if kind in RISING else almanac.find_settings
        horizon = SUN_HORIZONS.get(kind)
        found = finder(obs, body, t0, t1, horizon_degrees=horizon)[0]
    if len(found) != 1:
        print(f"MISMATCH {ev['night']} {kind}: {len(found)} events, expected 1")
        continue
    record(f"event {kind}, s", (found[0].utc_datetime() - utc(ev["utc"])).total_seconds())

for ab in ref["absent"]:
    t0, t1 = (ts.from_datetime(utc(x)) for x in ab["interval"])
    finder = almanac.find_risings if ab["kind"] == "moonrise" else almanac.find_settings
    if ab["kind"] == "moon_transit":
        found = almanac.find_transits(obs, moon, t0, t1)
    else:
        found = finder(obs, moon, t0, t1)[0]
    status = "ok" if len(found) == 0 else f"MISMATCH ({len(found)} found)"
    print(f"absent {ab['night']} {ab['kind']} {ab['interval'][0]}: {status}")

t, y = almanac.find_discrete(ts.utc(2026, 1, 1), ts.utc(2027, 1, 1), almanac.moon_phases(eph))
kinds = ["new_moon", "first_quarter", "full_moon", "last_quarter"]
mine = [(x.utc_datetime(), kinds[i]) for x, i in zip(t, y, strict=True)]
print(f"moon phases: Skyfield {len(mine)}, reference {len(ref['moon_phases'])}")
for (a, ka), b in zip(mine, ref["moon_phases"], strict=False):
    if ka != b["kind"]:
        print("PHASE KIND MISMATCH", a, ka, b)
        break
    record("moon phase, s", (a - utc(b["utc"])).total_seconds())

for item in ref["moon_illumination"]:
    t = ts.from_datetime(utc(item["utc"]))
    record(
        "moon illumination, pp",
        100 * almanac.fraction_illuminated(eph, "moon", t) - item["percent"],
    )

for kind in sorted(worst):
    print(f"{kind:32} n={count[kind]:3}  worst |delta| = {worst[kind]:.4f}")
