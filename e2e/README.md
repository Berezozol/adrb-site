# E2E tests (Playwright + pytest)

Browser tests against a live Django server (`live_server` from pytest-django, test PostgreSQL,
`config.settings.test`). No external services are called.

## Run
```
docker compose -f docker-compose.dev.yml exec web python -m pytest e2e -q
```
Debug: add `--headed`; single file: `... pytest e2e/test_theme.py`.

## Structure
- `conftest.py` - `base_url` (live server), axe helpers `assert_no_wcag_violations` (WCAG A/AA 2.0-2.2 by
  `WCAG_TAGS`, any impact fails), `assert_no_serious_a11y_violations` (serious/critical only, for
  deliberately limited checks) and `run_axe`; `COLLECTOR`, an init script that records
  `securitypolicyviolation` events into `window.__cspViolations` (a same-origin frame, such as a
  related-object modal, reports into the top list); failure artifacts; admin fixtures
  `admin_language`, `admin_content`, `new_user_password`.
- `scenario_data/` - data sets for scenarios (`mars_set.py`: the Mars photo set M1; `sky.py`: sky nights N1 shifted to any date, label helpers computed with `zoneinfo`).
- `pages/` - Page Objects (selectors: public pages - `data-testid` and roles; admin - the selectors of the Admin conventions section):
  `forecast_pages.py` (forecast page, home widget, `ForecastDay`),
  `sky_pages.py` ("Sky over Belgrade tonight", home `sky-tonight` block, `SKY_NAV_TESTIDS` - the 11-item menu),
  `mars_pages.py` ("Mars today" page, home `mars-strip`, `MarsPhotoCard`),
  `society_pages.py` (stage 2 pages), `events_pages.py` (events, home feeds, `PublicPage` base,
  `belgrade_window`/`ics_utc` helpers), `blog_pages.py` (list, tag, post),
  `admin_pages.py` (Unfold admin: login, change forms, `fill_rich_text` for the prose editor,
  select2 helper, `use_admin_theme`, `admin_success_text`, computed-style probe).
- `design_checks.py` - the design tables of `design/README.md` (colour tokens, contrast pairs) and the
  browser-side helpers (computed token colours, WCAG ratios, font faces, small touch targets).
- `test_*.py` - scenarios.

## Scenarios
- Menu (stage D3): `nav-desktop` (>= 1000 px, links `nav-<x>`) and `details.nav-mobile` (below, links
  `nav-mobile-<x>`, no JS). Page objects expose `open_menu()` (a no-op at >= 1000 px) and
  `nav_link("nav-<x>")`, which picks the visible menu by the viewport width.
- `test_design_system.py` (D3 "Club"): AC-1 token values on `:root` for both themes (system scheme and
  the manual switch); AC-2 contrast of every text pair of the design table plus real elements (answer
  card, verdict badges, footer on `--hero`, `.btn`); AC-3 fonts (loaded faces, computed `font-family`,
  same-host files, no foreign request on any public page x 3 languages); AC-5 the answer card above the
  fold at 360 x 780; AC-10 verdict = SVG + text; AC-11 a held event; AC-12 menu breakpoints, menu without
  JS, 44 px theme button; AC-14 touch targets of every public page at 360 px; AC-15 one "no forecast" line.
  AC-13 (no date in the sky `h1`, one `sky-date-label`) is in `test_sky.py`.
- Home critique of 2026-12-14 (`docs/proposals/2026-12-14-home-critique-fixes.md`):
  `test_home_motion.py` (the motion switch: AC-16...AC-21, `html[data-motion]`,
  `localStorage['adrb-motion']`, reduced motion wins), `test_home_critique.py` (AC-22 small text,
  AC-27/AC-39 first screen 360 x 800, AC-35 grouped menu and Tab order, AC-36 the ISS path, AC-38 type
  scale, AC-40 axe + CSP + no foreign host with and without motion), `test_home_sections.py` (AC-6,
  AC-7, AC-9, AC-13, AC-14, AC-28). The home forecast block shows the observatory evenings only
  (2 cards and `forecast-other-nights`); the forecast page keeps three nights. Fixtures: `home_full`
  (every block, frozen Thursday 10 December 2026), `planetarium_address`.
- `test_accessibility.py` / `test_mobile_layout.py` run every public page in `sr`, `sr-latn` and `en`
  (axe in both themes at 360 and 1280 px; no horizontal scroll at 360 px).
- 2 `test_event_calendar.py`: event from the home page, Google Calendar link (`href` only, no click),
  `.ics` download (`sr`, `en`) with UTC `DTSTART` computed via `zoneinfo`.
- 3 `test_language_switch.py`: `sr` -> `sr-latn` -> `en` on home, telescopes, an event and a post.
- 1 and 6 `test_forecast.py`: home widget and `/prognoza/` (verdicts Friday go / Saturday no_go with
  reasons, hour tables, source links), a stale 7Timer (note, no error text), an empty cache,
  and no browser requests outside the live server. Data: ORM fixtures `forecast_fresh`,
  `forecast_stale`, `forecast_state` (indirect: `fresh`/`stale`/`empty`) with points for nine days
  from today; the clock is frozen at `DEFAULT_MOMENT` (Thursday 10 December 2026, 16:00 Belgrade),
  and the tests still read days from `data-date` and match them by weekday.
- 7 and 8 `test_mars.py`: the home strip (4 photos, credit, sol, decoded previews) -> `mars-link` ->
  `/mars/` (3 + 5 photos, caption, date with the Belgrade offset, Mars API link `.../photos/101`,
  `en` title and `alt`); Mars API down: an old cache keeps the photos with a "stale" note and no
  "503"/"MarsApi" text (variant A), an empty cache shows `mars-empty` (variant B); the browser
  never leaves the live server (no exception for `mars.nasa.gov`: previews are our own `/media/`).
  Data: ORM fixtures `mars_fresh`, `mars_stale`, `mars_state` (indirect: `fresh`/`stale`/`empty`) with
  the set M1 of the spec (`scenario_data/mars_set.py`, no frame 106); `fetched_at` counts back from the
  frozen `DEFAULT_MOMENT`. `live_server` does not serve media (and tests use an in-memory storage), so the fixtures
  answer `**/media/mars/**` with a generated 800x600 JPEG through `page.route`.
- `test_accessibility.py` / `test_mobile_layout.py` also cover `/mars/` and the home strip (fresh, stale, empty x `sr`/`en` x 360/1280 px x light/dark; 360 px without horizontal scroll); the menu has eleven items (`nav-sky` third, `nav-mars` fourth).
- 9 and 10 `test_sky.py`: home `sky-tonight` -> `sky-link` -> `/nebo/` (8 `sky-event`, 3 `sky-moon-event`,
  Moon phase and illumination, planets in order, Venus `југозапад` and `18°`), date form, `sky-next`
  to an empty night, a past night (D0-30) and `sky-prev` to an empty one, the 2025-01-01 and
  D0+60 bounds, invalid `datum` (no echo of the raw value), `en`/`sr-latn`, the 11-item menu, no
  foreign requests; scenario 10: `verdict-moon` (`moon_bright`, 80 %) and `forecast-darkness` on
  Friday of the home widget and `/prognoza/`, verdict stays `go`, Saturday `no_go` has no note.
  Data: ORM fixtures `sky_nights` (D0, D0+1, D0+2, D0-30), `sky_state` (indirect: `night`/`empty`),
  `forecast_with_moon` (scenario 1 + a night with the Moon up all night for every day around
  today). D0 is the tonight of the frozen clock (`DEFAULT_MOMENT`; 06:00 Belgrade rollover); expected times come from `zoneinfo`.
  `data-time` of `sky-event` is the minute-rounded moment, like the shown label.
- `test_accessibility.py` / `test_mobile_layout.py` also cover `/nebo/` (tonight, past, empty, invalid date;
  `sr`/`en` x 360/1280 px x light/dark), the home sky block (with data and empty), the forecast
  with the Moon note; at 360 px no horizontal scroll and 44 px touch targets of the date form and links.
- 4 `test_events_blog_admin_to_site.py`: volunteer creates an event (1280 and 360 px) and a news post
  with bold text and a tag; draft stays hidden.
- `test_admin_offline.py`: no external hosts in either theme (requests, `<script src>`, `<link href>`);
  the rich text editor works in the `sr`/`en` tabs.
- `test_admin_login.py`: sign-in, `next` on the login page, user creation and password change
  through the admin forms.
- `test_admin_theme.py`: tabs and editor in light/dark by computed styles (background luminance,
  text contrast, WCAG 2.x) plus axe `color-contrast` limited to those containers; typing in both
  language tabs in the dark theme.
- `test_admin_mobile.py`: 17 admin pages x 2 themes at 360 px have no horizontal scroll (the
  `Person` form with a photo included); an event is created on a phone in the dark theme.
- `test_admin_screens.py`: screenshots for review, skipped unless `E2E_SCREENSHOTS_DIR` is set:
  `E2E_SCREENSHOTS_DIR=/tmp/adrb-shots python -m pytest e2e/test_admin_screens.py` writes 24 PNG
  (6 pages x 2 themes x 360/1280 px, `sr`).
- `test_admin_csp.py` (ADR 0015, AC-25/AC-27): `COLLECTOR` must stay empty on every admin page: lists,
  add/change forms, editors, the command panel (Ctrl+K), photo upload, the related-object modal
  (open, and save with `popup_response`), `delete_confirmation`, plus the admins outside
  `TranslatedModelAdmin` (`SourceStatus`, `MarsPhoto`, `ForecastSnapshot`, `SkyTonight`,
  `ForecastRecord`, `Group`, `SiteSettings`; read-only models only as list/view pages). Light/dark x
  `sr`/`en`. `test_collector_sees_a_violation` is the canary; `test_policy_is_enforced` demands the
  blocking `Content-Security-Policy` header (no skip: a fallback to Report-Only fails).
- `test_csp_site.py`: the public pages are served under a blocking Content-Security-Policy: no violations in 18 pages x 2 themes; the theme button, the hero sky and the Moon month still work.
- `test_admin_a11y_known.py`: full axe (all rules, any impact) on the admin login and signed-in
  pages. It blocks: any rule outside `KNOWN_ADMIN_AXE_RULES` fails the test, so a new finding of
  the theme or of our code shows up at once; the known rules are listed there with the reason.
- Event/post data comes from the ORM fixtures `lecture_event` and `events_blog_content`
  (real "today" + 7 days, 19:00-21:00 Belgrade; time is not frozen in e2e).

## Admin conventions (Unfold)
- No own `data-testid` in the admin (own admin templates are forbidden, ADR 0008). Selectors:
  Django ids (`#id_<field>`), `[name='_save']`, `form#login-form [type=submit]`,
  `li[role=tab][aria-selected]`, `div[role=tabpanel]`, `.prose-editor .ProseMirror`,
  `.prose-menubar`; never Tailwind utility classes. Chained locators match relative to their
  scope, so the editor widget is located first and its parts inside it.
- Success of a save = redirect URL + Django's message from the catalog under the language of the
  test (`admin_success_text`), not theme classes.
- Language: the `admin_language` fixture (cookie `django_language`, default `sr`) is requested by
  `volunteer`; another language: `@pytest.mark.parametrize("admin_language", ["en"], indirect=True)`.
- Theme: `use_admin_theme(page, "light"|"dark")` before the first admin page
  (`emulate_media`; `html.dark` marks the dark theme, `expect_admin_theme` waits for it).
  Fallback: `via="storage"` sets Unfold's `localStorage['adminTheme']`.
- Full axe on the admin blocks only for a rule outside `KNOWN_ADMIN_AXE_RULES`
  (`test_admin_a11y_known.py`: the theme's markup cannot be changed without own templates, so the
  known rules are tolerated); `color-contrast` on tabs and editor is asserted separately.

## Reports
On failure, `test-results/<test id>/` holds `trace.zip` and `failure.png`
(override the directory with `E2E_ARTIFACTS_DIR`). Open a trace with
`playwright show-trace test-results/<test id>/trace.zip`. CI uploads `test-results/` as artifacts.
Do not pass `--tracing`/`--screenshot`: tracing is managed by `conftest.py`.

Accessibility failures list each serious/critical axe rule, its help URL and offending nodes.
