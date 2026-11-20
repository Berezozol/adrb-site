# ADRB website

A new website for the Astronomical Society "Ruđer Bošković" (Belgrade, founded 1934) — with a live sky and Mars inside.

- **Society:** founders, telescopes, prices, opening hours and meetings, events, blog — edited by volunteers in Django admin, in Serbian (Cyrillic and Latin) and English.
- **"Are we observing tonight?"** — a Friday/Saturday forecast for observing: cloud layers, seeing and transparency (7Timer ASTRO, Open-Meteo).
- **Sky over Belgrade tonight** — Moon, planets and twilight computed with Skyfield.
- **Mars today** — fresh rover photos from [Mars Rover API](https://github.com/Berezozol/mars-rover-api), a separate service; this site is its first real client.
- **Calendar** — every event as `.ics` and an "Add to Google Calendar" link.

## Stack
Django 6.1 monolith, PostgreSQL 17, Django templates + HTMX, Django admin. Tests: pytest (unit, integration, views, Mars API contract tests) and Playwright end-to-end tests with axe accessibility checks.

## Status
Planning is done; the codebase is moving from an earlier Wagtail + Next.js skeleton to the monolith (stage 0). See [docs/PLAN.md](docs/PLAN.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Development
Requires Docker Desktop. Python runs only inside containers.

```bash
docker compose -f docker-compose.dev.yml up -d --build
```

Run instructions will be finalised in stage 0.
