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
- `pages/` - Page Objects (selectors: `get_by_test_id` and roles only):
  `society_pages.py` (stage 2 pages), `events_pages.py` (events, home feeds, `PublicPage` base,
  `belgrade_window`/`ics_utc` helpers), `blog_pages.py` (list, tag, post),
  `admin_pages.py` (login, change forms, `fill_rich_text` for the prose editor, select2 helper).
- `test_*.py` - scenarios.

## Scenarios
- 2 `test_event_calendar.py`: event from the home page, Google Calendar link (`href` only, no click),
  `.ics` download (`sr`, `en`) with UTC `DTSTART` computed via `zoneinfo`.
- 3 `test_language_switch.py`: `sr` -> `sr-latn` -> `en` on home, telescopes, an event and a post.
- 4 `test_events_blog_admin_to_site.py`: volunteer creates an event (1280 and 360 px) and a news post
  with bold text and a tag; draft stays hidden.
- `test_admin_offline.py`: no external hosts; the rich text editor works in the `sr`/`en` tabs.
- Event/post data comes from the ORM fixtures `lecture_event` and `events_blog_content`
  (real "today" + 7 days, 19:00-21:00 Belgrade; time is not frozen in e2e).

## Reports
On failure, `test-results/<test id>/` holds `trace.zip` and `failure.png`
(override the directory with `E2E_ARTIFACTS_DIR`). Open a trace with
`playwright show-trace test-results/<test id>/trace.zip`. CI uploads `test-results/` as artifacts.
Do not pass `--tracing`/`--screenshot`: tracing is managed by `conftest.py`.

Accessibility failures list each serious/critical axe rule, its help URL and offending nodes.
