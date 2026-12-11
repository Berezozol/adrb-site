# ADRB website

A new website for the Astronomical Society "Ruđer Bošković" (Belgrade, founded 1934). A Django monolith, edited by volunteers in Django admin.

This is an independent project and not an official site of the society yet.

## Status

Stages 0 to 5 are done (skeleton, Mars API client, society pages, events and blog, observing forecast, Mars today):

- Mars today page (`/<lang>/mars/`) and a block on the home page: the newest frame from each camera of the Perseverance and Curiosity rovers, with sol, date, camera, credit and a link to the frame in [Mars Rover API](https://github.com/Berezozol/mars-rover-api). Data comes from the database, filled by `refresh_mars` (see "Mars data" below); the pages never call Mars API. Previews are downloaded and stored locally in the media folder, so a visitor's browser never contacts NASA. A volunteer can hide a frame in admin ("Mars photos", field "Hidden").

- Observing forecast page (`/<lang>/prognoza/`) and a widget on the home page: a verdict ("observe or not") for the next three nights (the observatory's Friday and Saturday evenings are marked; every night is judged in its evening hours), cloud cover by layer (low, mid, high) from Open-Meteo, and seeing and transparency from 7Timer. Seeing is shown only; it does not affect the verdict. Links to both sources and the Open-Meteo license are always visible. Data comes from the database, filled by background commands (see "Forecast data" below); the pages never call the sources.

- Three language versions: `/sr/` (Serbian, Cyrillic), `/sr-latn/` (Serbian, Latin; generated from the Cyrillic text by transliteration, not translated separately) and `/en/`.
- Society pages in all three languages: About (`o-drustvu/`), Telescopes (`teleskopi/`), Prices (`cene/`), Schedule (`raspored/`) and Contact (`kontakt/`). Opening hours and prices are edited by volunteers in Django admin; the Schedule, Prices and home pages are built from the same records.
- Events (`dogadjaji/`): upcoming list with a filter by type (`?type=`: course, lecture, observation, astronomy weekend, general assembly, other), archive (`dogadjaji/arhiva/`) and an event page. Each event has a downloadable `.ics` file (`dogadjaji/<slug>.ics`) and an "Add to Google Calendar" link. The whole calendar can be subscribed to at `/<lang>/dogadjaji.ics`.
- Blog (`blog/`): post list, tag pages (`blog/tag/<slug>/`), post page, and an RSS feed at `/<lang>/blog/rss.xml`.
- `sitemap.xml` (static pages, events, posts) and `robots.txt`. By default `robots.txt` forbids all crawlers; see `SITE_ALLOW_INDEXING` below.
- Rich-text editor in admin for event and post bodies (`django-prose-editor`); the HTML is sanitized with `nh3` before it is shown ([ADR 0007](docs/adr/0007-rich-text-prose-editor-nh3.md)). Not implemented: recurring events, preview.
- Mars API client with contract tests (stage 1).
- Django admin at `/admin/` in the [Unfold](https://github.com/unfoldadmin/django-unfold) theme ([ADR 0008](docs/adr/0008-admin-theme-unfold.md)): light or dark theme that follows the system, with a switcher; usable on a phone; `sr` and `en` language tabs on translated fields; rich-text editor for event and post bodies.
- Health check at `/health`.
- Docker setup for development and for a production-like stack, tests and CI.

Planned, by stage (see [docs/PLAN.md](docs/PLAN.md)):

| Feature | Stage |
|---|---|
| Sky over Belgrade tonight (Skyfield) | 6 |

## Stack

Python 3.13, Django 6.1, PostgreSQL 17, Django templates + HTMX, plain CSS, `django-modeltranslation`, `django-unfold` (0.110.x, admin theme). Background updates are management commands run by `supercronic` in a `scheduler` container. Production-like stack: gunicorn behind Caddy. Tooling: uv, ruff, mypy.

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

## Forecast data

The forecast comes from two sources: [Open-Meteo](https://open-meteo.com/) (cloud cover by layer; data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) and [7Timer](https://www.7timer.info/) (seeing, transparency). They are fetched by management commands and stored in the database:

```bash
docker compose -f docker-compose.dev.yml exec web python manage.py refresh_openmeteo
docker compose -f docker-compose.dev.yml exec web python manage.py refresh_7timer
```

Run by hand, these commands make live requests to the external APIs. Use them sparingly.

In production the `scheduler` container runs them by `infra/crontab`: Open-Meteo hourly, 7Timer every 3 hours. In dev the `scheduler` does not start with a plain `up`, because it would query the sources on every start. To enable it:

```bash
docker compose -f docker-compose.dev.yml --profile scheduler up -d
```

Optional environment variables (defaults in `config/settings/base.py`, examples in `.env.example`):

- `SEVENTIMER_BASE_URL`: default `https://www.7timer.info`.
- `OPEN_METEO_BASE_URL`: default `https://api.open-meteo.com`.

A failed update does not erase the previous data; success and error are recorded per source.

## Mars data

Rover photos come from [Mars Rover API](https://github.com/Berezozol/mars-rover-api), a separate service by the same author; the site is its client. A management command stores the frames in the database and downloads a small preview of the chosen ones into the media folder:

```bash
docker compose -f docker-compose.dev.yml exec web python manage.py refresh_mars
```

Run by hand, this command makes live requests to Mars API and to `mars.nasa.gov` (preview downloads). Use it sparingly.

In production the `scheduler` container runs it by `infra/crontab` at minute 41 every 3 hours (`41 */3 * * *`). The `scheduler` is off in dev unless you use `--profile scheduler` (see "Forecast data").

Environment variables (defaults in `config/settings/base.py`, examples in `.env.example`):

- `MARS_API_BASE_URL`: address of Mars API used by `refresh_mars`.
- `MARS_API_PUBLIC_URL`: optional. Address of Mars API for links shown to visitors. Empty by default: `MARS_API_BASE_URL` is used. Set it when `MARS_API_BASE_URL` is an internal address.
- `MARS_IMAGE_HOSTS`: hosts that previews may be downloaded from, comma-separated, exact match, https only. Default `mars.nasa.gov`.

A failed update does not erase the previous frames; success and error are recorded in the source status (`mars` for Mars API, `mars-images` for preview downloads). Design: [ADR 0010](docs/adr/0010-mars-photo-cache.md).

## Initial content

The text content moved from the old adrb.org lives in `content/*.json` (sources and open questions: [content/README.md](content/README.md)). Load it once into a fresh database:

```bash
docker compose -f docker-compose.dev.yml exec web python manage.py load_content
```

By default the command loads `founders`, `telescopes`, `prices`, `schedule`, `events` and `blog`. If the stage 2 content is already loaded, load only the new parts (a plain `load_content` would stop on the non-empty society tables):

```bash
docker compose -f docker-compose.dev.yml exec web python manage.py load_content events blog
```

It works only on empty tables: if any target table already has records, it stops with an error and loads nothing, so edits made in admin are never overwritten. Everything is loaded in one transaction or not at all. It accepts only society, event and blog models (a whitelist) and refuses a fixture with a non-empty `photo` or `cover`. Pass fixture names to load only some, and `--path <dir>` to read from another folder.

Uploaded photos (people, telescopes) are served by Django at `/media/` only when `DEBUG` is on, which is the dev setup. EXIF metadata (GPS, camera model) is removed from photos on upload. In production Caddy serves `/media/`; checking this on the demo and backing up the media volume are planned for stage 7 ([ADR 0006](docs/adr/0006-photos-imagefield-media.md)).

Photo upload accepts only JPEG, PNG and WebP; the real format must match the file extension; limits are 50 megapixels and 5 MB.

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

pytest always runs with `config.settings.test` (set in `pyproject.toml`).

`TEST_DB_NAME` sets the name of the test database (read in `config/settings/test.py`), so two pytest runs at the same time do not clash. Without it a default name is used. Example:

```bash
docker compose -f docker-compose.dev.yml exec -T -e TEST_DB_NAME=test_adrb_e2e web python -m pytest -q e2e
```

Replace `unit` with `integration`, `views` or `contract` to run another layer.

`contract_live` tests call a real Mars API and are skipped unless `MARS_API_LIVE_BASE_URL` is set. Run them by hand:

```bash
docker compose -f docker-compose.dev.yml exec -T -e MARS_API_LIVE_BASE_URL=<base url> web python -m pytest -q tests -m contract_live
```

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

## Public address and indexing

Two optional environment variables (see `.env.example`):

- `SITE_URL`: origin of the public site, for example `https://adrb.example`, with no path and no trailing `/`. It is used for absolute addresses in canonical links, Open Graph, the sitemap and RSS. If empty, they are built from the request. A malformed value stops the site at start with `ImproperlyConfigured`.
- `SITE_ALLOW_INDEXING`: `false` by default. While it is false, `robots.txt` says `Disallow: /` for everyone. When true, it allows crawling (except `/admin/`) and points to the sitemap. The demo holds texts copied from adrb.org, so leave it off there.

## Translations

UI strings go through gettext: `locale/sr` (Cyrillic) and `locale/en`. Translatable model fields use `django-modeltranslation`. The Latin script is not stored or translated: it is produced from the Cyrillic text by transliteration ([ADR 0003](docs/adr/0003-latin-by-transliteration.md)). URL slugs are Latin.

## Documentation

- [docs/PLAN.md](docs/PLAN.md): stages and acceptance criteria.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): principles, code structure, data model, languages, tests.
- [docs/adr/](docs/adr/): architecture decisions.
- [docs/MARS-API.md](docs/MARS-API.md): what the site uses from Mars API (the basis of the contract tests).
- [docs/DATA-SOURCES.md](docs/DATA-SOURCES.md): forecast and sky data sources.

## Credits

Mars photos are shown with the credit given by Mars API (for example NASA/JPL-Caltech). This project is unofficial and is not affiliated with or endorsed by NASA or JPL; it does not use their logos.
