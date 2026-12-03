# Ephemeris excerpt (JPL DE440s)

`de440s-excerpt.bsp` is an excerpt of the JPL planetary ephemeris DE440s (SPK, type 2), used by
`apps/sky/astronomy.py` through Skyfield. The site never downloads ephemerides at build time or at
runtime (ADR 0011).

| | |
|---|---|
| Source | `https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp` (JPL Solar System Dynamics) |
| Coverage | 2025-01-01 .. 2051-01-01 (TDB), 14 segments (barycenters 1-9, Sun 10, Moon 301, Earth 399, Mercury 199, Venus 299) |
| Size | 2897776 bytes (2.8 MB) |
| sha256 | `c9dfa7878c37945f9b61440a9ca3cd0a514ed598baf21756cd2467f007360324` |
| Retrieved | 2026-11-30 |
| Provenance | Modified kernel (excerpt 2025-2050) prepared by the ADRB project with `jplephem excerpt`; original DE440s by JPL; redistribution per NAIF rules https://naif.jpl.nasa.gov/naif/rules.html |
| Terms of use | see the data-engineer report `docs/reports/stage-6-sky.md` |

The first and last supported nights are `SKY_FIRST_NIGHT = 2025-01-01` and
`SKY_LAST_NIGHT = 2050-12-30` (`apps/sky/night.py`). A moment outside the coverage raises
`EphemerisUnavailable`.

## How it was made

```
python -m jplephem excerpt 2025/1/1 2051/1/1 \
    https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de440s.bsp \
    apps/sky/data/de440s-excerpt.bsp
```

`jplephem` reads only the needed byte ranges, so the full 32 MB file is not downloaded. To extend
the coverage after 2050, repeat the command with a new end date (DE440s covers 1849-2150), update
the table above (size, sha256) and the constants `SKY_FIRST_NIGHT` / `SKY_LAST_NIGHT`.

To use a full ephemeris file instead, set `SKYFIELD_EPHEMERIS_PATH`.

## Terms (NAIF rules)

NAIF allows redistributing a modified kernel if the modification is annotated, the file name is
changed and the author is replaced by the one who modified it. Here the change is noted by the
`jplephem` comment inside the kernel and in this README, and the file name is changed
(`de440s-excerpt.bsp`). The comment inside the kernel was not edited, to keep the sha256 above.
