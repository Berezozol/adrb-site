# E2E tests (Playwright + pytest)

Browser tests against a live Django server (`live_server` from pytest-django, test PostgreSQL,
`config.settings.test`). No external services are called.

## Run
```
docker compose -f docker-compose.dev.yml exec web python -m pytest e2e -q
```
Debug: add `--headed`; single file: `... pytest e2e/test_theme.py`.

## Structure
- `conftest.py` - `base_url` (live server), axe helper `assert_no_serious_a11y_violations`, failure artifacts.
- `pages/` - Page Objects (selectors: `get_by_test_id` and roles only).
- `test_*.py` - scenarios.

## Reports
On failure, `test-results/<test id>/` holds `trace.zip` and `failure.png`
(override the directory with `E2E_ARTIFACTS_DIR`). Open a trace with
`playwright show-trace test-results/<test id>/trace.zip`. CI uploads `test-results/` as artifacts.
Do not pass `--tracing`/`--screenshot`: tracing is managed by `conftest.py`.

Accessibility failures list each serious/critical axe rule, its help URL and offending nodes.
