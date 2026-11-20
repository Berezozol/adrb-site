# ADRB website

A new website for the Astronomical Society "Ruđer Bošković" (Belgrade, founded 1934). A Django monolith, edited by volunteers in Django admin.

This is an independent project and not an official site of the society yet.

## Status

Stage 0, the skeleton, is what runs today:

- Three language versions: `/sr/` (Serbian, Cyrillic), `/sr-latn/` (Serbian, Latin; generated from the Cyrillic text by transliteration, not translated separately) and `/en/`.
- Django admin at `/admin/`.
- Health check at `/health`.
- Docker setup for development and for a production-like stack, tests and CI.

Planned, by stage (see [docs/PLAN.md](docs/PLAN.md)):

| Feature | Stage |
|---|---|
| Society pages edited in admin | 2 |
| "Are we observing tonight?" forecast (7Timer, Open-Meteo) | 4 |
| Mars today: rover photos from [Mars Rover API](https://github.com/Berezozol/mars-rover-api), a separate service by the same author | 5 |
| Sky over Belgrade tonight (Skyfield) | 6 |
| Events with `.ics` files and an "Add to Google Calendar" link | 3 |
| Blog | 3 |

## Stack

Python 3.13, Django 6.1, PostgreSQL 17, Django templates + HTMX, plain CSS, `django-modeltranslation`. Background updates are management commands run by `supercronic` in a `scheduler` container. Production-like stack: gunicorn behind Caddy. Tooling: uv, ruff, mypy.

## Quick start (development)

Requires Docker Desktop. Python runs only inside containers.

```bash
docker compose -f docker-compose.dev.yml up -d --build
```

- Site: http://localhost:8100/sr/ (also `/sr-latn/`, `/en/`)
- Admin: http://localhost:8100/admin/
- Health: http://localhost:8100/health

Create an admin user:

```bash
docker compose -f docker-compose.dev.yml exec web python manage.py createsuperuser
```

Port 8000 is intentionally not published: on the author's machine it is taken by the Mars API server. The dev site uses 8100, the database is not exposed to the host.

Stop: `docker compose -f docker-compose.dev.yml down` (add `-v` to also delete the dev database).

## Tests

Tests are a showcase of the project: they check values, texts and order, not only status codes. Ordinary tests never touch the network; external sources are mocked with `respx` on recorded fixtures. The database is real PostgreSQL.

Layers (pytest markers):

| Marker | What it covers |
|---|---|
| `unit` | pure logic, no database, no network |
| `integration` | database or several layers together |
| `views` | HTTP level through the Django test client |
| `contract` | source clients (including Mars API) against recorded fixtures |
| `contract_live` | real external APIs; manual, not run in CI |
| e2e (`e2e/`) | Playwright in a real browser, with axe accessibility checks |

Commands:

```bash
docker compose -f docker-compose.dev.yml exec -T web python -m pytest -q tests
docker compose -f docker-compose.dev.yml exec -T web python -m pytest -q tests -m unit
docker compose -f docker-compose.dev.yml exec -T web python -m pytest -q e2e
```

Replace `unit` with `integration`, `views` or `contract` to run another layer.

On an e2e failure, a trace and a screenshot are saved to `test-results/<test id>/` (`trace.zip`, `failure.png`). Open a trace with `playwright show-trace`. Details: [e2e/README.md](e2e/README.md).

Linters and types:

```bash
docker compose -f docker-compose.dev.yml exec -T web ruff check .
docker compose -f docker-compose.dev.yml exec -T web ruff format --check .
docker compose -f docker-compose.dev.yml exec -T web mypy .
```

## Production-like stack

```bash
cp .env.example .env    # then replace the placeholder values
docker compose up -d --build
```

Open http://127.0.0.1:8180 (change the port with `ADRB_HTTP_PORT` in `.env`). Services: `web` (gunicorn), `db`, `scheduler`, `caddy`. Only Caddy publishes a port. `.env` is never committed.

## Translations

UI strings go through gettext: `locale/sr` (Cyrillic) and `locale/en`. Translatable model fields use `django-modeltranslation`. The Latin script is not stored or translated: it is produced from the Cyrillic text by transliteration ([ADR 0003](docs/adr/0003-latin-by-transliteration.md)). URL slugs are Latin.

## Documentation

- [docs/PLAN.md](docs/PLAN.md): stages and acceptance criteria.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): principles, code structure, data model, languages, tests.
- [docs/adr/](docs/adr/): architecture decisions.
- [docs/MARS-API.md](docs/MARS-API.md): what the site uses from Mars API (the basis of the contract tests).
- [docs/DATA-SOURCES.md](docs/DATA-SOURCES.md): forecast and sky data sources.

## Credits

Mars photos will be shown with their credit (NASA/JPL-Caltech). This project is unofficial and is not affiliated with or endorsed by NASA or JPL; it does not use their logos.
