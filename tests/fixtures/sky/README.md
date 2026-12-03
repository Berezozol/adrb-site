# Sky references (stage 6)

Reference values for the unit tests of `apps/sky/astronomy.py` (AC-4 ... AC-11). Written by
`data-engineer` (exception to the zones, stage 6 spec, question 10); `qa-engineer` only reads them.
Format: `references.json`, keys exactly as in `docs/proposals/stage-6.md` 6.4.3. Raw responses: `raw/`
(about 4.7 MB). Built offline and deterministically by `scripts/build_sky_references.py` (with
`scripts/sky_series_refs.py`) from `raw/`; recorded by `scripts/sky_horizons.py`.

Observer: 44.8233 N, 20.4503 E, 0 m (sea level, no elevation field, decision 4). All times UTC.

## What the references are, and what they are not

**Every reference is from JPL Horizons, not from USNO.** The stage 6 spec planned the published
USNO tables (section 9, items 5-8); USNO (`aa.usno.navy.mil`, `www.usno.navy.mil`) is unreachable
from this network (every request: TLS connection reset, `curl: (35)`; plain HTTP times out; from the
host and from the container, 2026-11-30, seven attempts). The owner chose Horizons instead.

Limits of this choice, stated plainly:
- Horizons and Skyfield (DE440s) both rest on JPL ephemerides (the raw headers say `{source: DE441}`; DE441 and
  DE440 agree for planets to a metre and differ for the Moon only in the tidal-damping term). The comparison therefore checks the **definitions** (horizon angles, limb,
  refraction constant, twilight thresholds), the **time scales** (UT/UTC/TDB), the **geometry**
  (topocentric, azimuth, hour angle) and the **implementation** of `astronomy.py` - it does not
  check the ephemerides themselves.
- There is **no independent comparison with published USNO or almanac tables**. The 34' refraction
  and 16' Solar radius are conventions; Horizons does not apply them, the build script does
  (below). Agreement with USNO's numbers is therefore expected by the definitions, not verified.
- Horizons gives positions, not events: events are found by interpolation in minute tables, with
  error under 1 s, far below the 60 s tolerance.

## Definitions (spec decision 5) and how they are obtained from Horizons

All tables use `APPARENT='AIRLESS'` (airless apparent: light-time, deflection, aberration,
precession and nutation applied, **no atmospheric refraction**), `TIME_TYPE='UT'`, `ANG_FORMAT='DEG'`,
`CSV_FORMAT='YES'`, observer `SITE_COORD='20.4503,44.8233,0'`, `CENTER='coord@399'` (topocentric) or
`'500@399'` (geocentric, ecliptic longitudes and illumination).

| Quantity | Definition | Horizons flags and table | Exactness |
|---|---|---|---|
| Sunrise, sunset | centre of the Sun at -0.8333 deg (50' = 34' refraction + 16' radius) | `COMMAND='10'`, `QUANTITIES='4'`, step `1 min`; crossing of `Elev_(a-app)` = -0.8333 | exact by construction; the 34' and 16' are inputs of the script, not Horizons values |
| Civil, nautical, astronomical twilight | centre of the Sun at -6, -12, -18 deg, no refraction | same table; crossings of -6, -12, -18 | exact (airless altitude is the definition) |
| Moonrise, moonset | **upper limb** on the horizon with 34' refraction, topocentric: centre airless altitude = -(34' + semi-diameter) | `COMMAND='301'`, `QUANTITIES='4,13'` (azimuth, elevation, `Ang-diam` in arcsec), step `1 min`; semi-diameter = `Ang-diam`/2 of the same row | exact by construction; the semi-diameter is Horizons' own, Skyfield uses radius 1737.4 km over the topocentric distance (difference below 1 s) |
| Moon transit | upper culmination | same table; `Azi_(a-app)` crosses 180 deg upward (the Moon is south of the zenith at 44.8 N) | exact within interpolation |
| Principal phases | difference of apparent geocentric ecliptic longitudes Moon minus Sun crosses 0, 90, 180, 270 deg | `CENTER='500@399'`, `QUANTITIES='31'` (`ObsEcLon`) for `10` and `301`, step `1 h`, 2025-12-31 .. 2027-01-02; cubic through four rows | error under 1 s |
| Moon illumination | percent of the lit disc, geocentric | `COMMAND='301'`, `CENTER='500@399'`, `QUANTITIES='10'` (`Illu%`), whole hours | exact |
| Planet altitude, azimuth | airless apparent, topocentric | `QUANTITIES='4'`, `TLIST` | exact |
| Planet transit | azimuth crosses 180 deg | `TLIST` 31 moments 10 s apart, linear interpolation | about 1 s |

Horizons has its own rise/transit/set mode (`R_T_S_ONLY='YES'`, its legend says "refracted upper
limb ... on or above apparent horizon" for both Sun and Moon). It was **not** used: its resolution
is one minute and its refraction model is not the 34' convention. It was recorded once for Venus as
a cross-check (`raw/horizons_rts_venus.json`: transit 12:47:00 against 12:46:37 from the 10 s table);
tests do not use it. No correction term is needed in the definitions above; the only error sources
are the interpolation (< 1 s) and the rounding of the stored value to a second.

## Content of `references.json`

| Key | Content |
|---|---|
| `events` (65) | R1-R5: all 8 Sun events each (40; `interval` = the night window noon to noon Belgrade, in UTC); moonrise, moonset, moon transit for the nine UTC days below (25; `interval` = the UTC day, midnight to midnight) |
| `absent` (2) | R8: no moonrise on 2026-11-04 (UTC day), no moonset on 2026-11-19 |
| `moon_phases` (50) | all principal phases of 2026 (first: full Moon 2026-01-03 10:02:55Z; last: last quarter 2026-12-30 18:59:30Z); the count in 2026 is exactly 50 |
| `moon_illumination` (11) | 00:00 local of D+1 for each night (UTC 23:00 or 22:00 in summer), plus the full Moon 2026-12-24 01:00Z and the new Moon 2026-11-09 07:00Z |
| `positions` (15), `transits` (5) | planets, below |

Nights (R labels as in spec 6.4.4):

| Night | Date | Why |
|---|---|---|
| R1 | 2026-03-20 | equinox |
| R2 | 2026-03-28 | change to summer time (night of 23 h) |
| R3 | 2026-06-21 | solstice, shortest night |
| R4 | 2026-10-24 | change to winter time (night of 25 h) |
| R5 | 2026-12-21 | solstice |
| R6 | 2026-12-23 | full Moon 2026-12-24 01:28Z (02:28 local) inside the night window |
| R7 | 2026-11-08 | new Moon 2026-11-09 07:02Z (08:02 local) |
| R8 | UTC days 2026-11-04 and 2026-11-19 | the first has no moonrise, the second no moonset |

Moon events exist for the UTC days of R1-R8 (R6, R7 and both R8 days included). Sun events only for
R1-R5, as in the spec. On R8 days the Moon's two other events are present; `absent` lists only the
missing one. The `interval` of a Moon event is the whole UTC day, so a test calls
`moon_events(observer, start, end)` on exactly that interval.

## Planet positions and transits

Request (one per planet and kind, `https://ssd.jpl.nasa.gov/api/horizons.api`, retrieved 2026-11-30,
`User-Agent: adrb-site/fixtures`): `COMMAND='<299|499|599|699|199>'`, `CENTER='coord@399'`,
`SITE_COORD='20.4503,44.8233,0'`, `TIME_TYPE='UT'`, `QUANTITIES='4'`, `APPARENT='AIRLESS'`,
`TLIST='<Julian days UT>'` (exact URLs in `references.json`, `sources`).

- Targets are planet centres (199, 299, 499, 599, 699). Skyfield uses the Mars, Jupiter and Saturn
  system barycentres (DE440s has no 499/599/699 segments); the difference is below 0.001 degree.
- Moments are whole minutes UTC; Horizons time tags differ from them by under 0.1 s.

| Planet | Night | Moments (UTC) | Why |
|---|---|---|---|
| Venus | 2026-05-15 (evening) | 18:40, 19:00, 19:20 | visible by rule 6.3.4 (18 -> 12 deg, Sun below -6 deg) |
| Mars | 2026-10-15/16 (morning) | 23:40, 02:00, 04:20 | rising, 11 -> 58 deg |
| Jupiter | 2026-12-01/02 | 22:30, 01:00, 03:50 | 16 -> 59 deg, last moment near the meridian |
| Saturn | 2026-10-15/16 | 17:00, 21:45, 02:30 | 15 -> 47 -> 14 deg, azimuth 103 -> 181 -> 258 |
| Mercury | 2026-11-22 (morning) | 04:30, 04:50, 05:05 | near the greatest western elongation; **only the last moment is above 10 deg** (10.4 deg) |

Mercury is almost never "visible" by rule 6.3.4 from Belgrade in 2026: a scan (every 3 days) shows at
most 11.2 deg with the Sun below -6 deg (2026-02-21 evening, 2026-11-21 morning).

Transits: the same request with 31 moments 10 s apart (+-150 s) around the transit found locally
with Skyfield (selection only); the reference is the moment the airless azimuth crosses 180 degrees,
interpolated linearly (error about 1 s). `interval` is noon to noon UTC around the night.

## Check against Skyfield

`scripts/sky_crosscheck.py` compares Skyfield with every reference (2026-11-30, Skyfield 1.55,
excerpt of DE440s). Worst absolute difference per kind:

| Kind | n | worst |
|---|---|---|
| sunset / sunrise | 5 / 5 | 0.30 s / 0.44 s |
| civil dusk / dawn | 5 / 5 | 0.42 s / 0.48 s |
| nautical dusk / dawn | 5 / 5 | 0.49 s / 0.42 s |
| astronomical dusk / dawn | 5 / 5 | 0.49 s / 0.50 s |
| moonrise / moonset | 8 / 8 | 0.45 s / 0.68 s |
| moon transit | 9 | 0.63 s |
| moon phases (50) | 50 | 0.49 s |
| moon illumination | 11 | 0.005 percentage points |
| planet altitude / azimuth | 15 | 0.0008 deg / 0.0011 deg |
| planet transit | 5 | 0.45 s |

Skyfield finds the same number of events (one) in every interval, no moonrise on 2026-11-04 and no
moonset on 2026-11-19, and 50 phases in 2026 of the same kinds in the same order. The differences
are of the order of the one-second rounding of the stored values: the tolerances of the tests
(60 s, 1 deg, 1 percentage point) leave a very large margin; a failing test points to the code, not
to the reference. Skyfield's default horizons (`find_risings` for the Sun and the Moon) reproduce
the definitions without an explicit `horizon_degrees`; for the twilights `horizon_degrees=-6/-12/-18`
was used.
