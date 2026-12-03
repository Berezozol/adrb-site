"""Pick reference moments for planet positions (selection only, not a reference).

Uses the local Skyfield excerpt to find, for each 2026 night in a coarse grid,
the interval where a planet is >= 10 deg high with the Sun below -6 deg.
The reference values themselves come from JPL Horizons (scripts/sky_horizons.py).

Run: docker compose -f docker-compose.dev.yml exec web python scripts/sky_pick_planets.py
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import numpy as np
from skyfield.api import load, load_file, wgs84

eph = load_file("apps/sky/data/de440s-excerpt.bsp")
ts = load.timescale(builtin=True)
earth = eph["earth"]
obs = earth + wgs84.latlon(44.8233, 20.4503, elevation_m=0)
BODIES = {
    "mercury": eph["mercury"],
    "venus": eph["venus"],
    "mars": eph["mars barycenter"],
    "jupiter": eph["jupiter barycenter"],
    "saturn": eph["saturn barycenter"],
}
sun = eph["sun"]


def night_minutes(day: date) -> tuple[list[datetime], Any]:
    start = datetime(day.year, day.month, day.day, 9, 0, tzinfo=UTC)
    minutes = [start + timedelta(minutes=i) for i in range(0, 24 * 60, 5)]
    return minutes, ts.from_datetimes(minutes)


for month in range(1, 13):
    for dd in (1, 15):
        day = date(2026, month, dd)
        minutes, t = night_minutes(day)
        sun_alt = obs.at(t).observe(sun).apparent().altaz()[0].degrees
        dark = sun_alt < -6
        parts = []
        for name, body in BODIES.items():
            alt, az, _ = obs.at(t).observe(body).apparent().altaz()
            ok = dark & (alt.degrees >= 10)
            if ok.any():
                idx = np.nonzero(ok)[0]
                best = idx[np.argmax(alt.degrees[idx])]
                parts.append(
                    f"{name}:{minutes[idx[0]]:%H:%M}-{minutes[idx[-1]]:%H:%M}Z "
                    f"best {minutes[best]:%H:%M} {alt.degrees[best]:.0f}deg"
                )
        print(day, " | ".join(parts))
