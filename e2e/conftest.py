"""Shared e2e fixtures: live server, base URL, axe helper, trace/screenshot on failure."""

import os
import secrets

# Must be set before Django objects are touched: Playwright's sync API runs an event loop
# in the same thread, which Django's async-safety guard would otherwise reject.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pages.events_pages import belgrade_window, ics_utc
from pages.forecast_pages import CLEAR_NIGHT, OVERCAST_NIGHT

ARTIFACTS_DIR = Path(os.environ.get("E2E_ARTIFACTS_DIR", "test-results"))
BLOCKING_IMPACTS = ("serious", "critical")
# AC-11: the WCAG success criteria A and AA up to 2.2; best-practice rules are out of scope.
WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]

# Records ``securitypolicyviolation`` events into ``window.__cspViolations``; install it with
# ``page.add_init_script`` before the first navigation. The list restarts per top document; a
# same-origin frame (a related-object modal) reports into the top list, so its events survive
# the frame being closed (``popup_response`` closes it at once).
COLLECTOR = """
window.__cspViolations = [];
const cspSink = () => {
  try { return window.top.__cspViolations || window.__cspViolations; }
  catch (error) { return window.__cspViolations; }
};
document.addEventListener('securitypolicyviolation', (e) => {
  cspSink().push({
    violatedDirective: e.violatedDirective,
    blockedURI: e.blockedURI,
    sourceFile: e.sourceFile,
    lineNumber: e.lineNumber,
    disposition: e.disposition,
  });
});
"""


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


@pytest.fixture(scope="session")
def base_url(live_server) -> str:
    """Makes pytest-playwright resolve relative URLs against the test server."""
    return live_server.url


@pytest.fixture(autouse=True)
def _trace_and_screenshot_on_failure(request, context, page):
    """Record a trace for every test; keep trace + screenshot only if the test failed."""
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    yield
    rep = getattr(request.node, "rep_call", None)
    failed = rep is not None and rep.failed
    name = request.node.nodeid.replace("/", "_").replace("::", "__").replace(" ", "_")
    target = ARTIFACTS_DIR / name
    if failed:
        target.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target / "failure.png"), full_page=True)
        context.tracing.stop(path=str(target / "trace.zip"))
    else:
        context.tracing.stop()


def format_violations(violations: list[dict]) -> str:
    lines = []
    for v in violations:
        lines.append(f"[{v['impact']}] {v['id']}: {v['help']} ({v['helpUrl']})")
        for node in v["nodes"]:
            lines.append(f"    target: {node['target']}")
            lines.append(f"    html:   {node['html'][:160]}")
    return "\n".join(lines)


@pytest.fixture
def assert_no_wcag_violations(page):
    """Returns a callable running axe-core on the current page against WCAG A/AA (2.0-2.2).

    Violations of any impact fail the test (``WCAG_TAGS``). Use
    ``assert_no_serious_a11y_violations`` only where the check is limited on purpose.
    """
    from axe_playwright_python.sync_playwright import Axe

    def check() -> None:
        options = {"runOnly": {"type": "tag", "values": WCAG_TAGS}, "resultTypes": ["violations"]}
        violations = Axe().run(page, options=options).response["violations"]
        assert not violations, (
            f"{len(violations)} WCAG violation(s) on {page.url}:\n" + format_violations(violations)
        )

    return check


@pytest.fixture
def assert_no_serious_a11y_violations(page):
    """Returns a callable running axe-core on the current page."""
    from axe_playwright_python.sync_playwright import Axe

    def check() -> None:
        results = Axe().run(page)
        blocking = [v for v in results.response["violations"] if v["impact"] in BLOCKING_IMPACTS]
        assert not blocking, (
            f"{len(blocking)} serious/critical accessibility violation(s) on {page.url}:\n"
            + format_violations(blocking)
        )

    return check


@pytest.fixture(autouse=True)
def site_settings(live_server, transactional_db):
    """live_server flushes the DB after each test, wiping the migration seed; restore it."""
    import importlib

    from apps.core.models import SiteSettings

    seed = importlib.import_module("apps.core.migrations.0002_initial_site_settings")
    SiteSettings.objects.update_or_create(pk=1, defaults=seed.INITIAL)


@pytest.fixture
def society_content(site_settings):
    """Representative stage 2 content for every page; all rows are season-independent."""
    from datetime import time

    from apps.society.models import (
        HistorySection,
        Meeting,
        OpeningHours,
        Person,
        PriceItem,
        Telescope,
    )

    HistorySection.objects.create(
        title_sr="Оснивање",
        title_en="Foundation",
        body_sr="Друштво је основано 1934.",
        body_en="The society was founded in 1934.",
    )
    Person.objects.create(
        name_sr="Милутин Миланковић",
        name_en="Milutin Milankovic",
        role="founder",
        year_from=1879,
        year_to=1958,
    )
    Person.objects.create(
        name_sr="Петар Петровић", name_en="Petar Petrovic", role="president", year_from=2020
    )
    Person.objects.create(name_sr="Ана Јовановић", name_en="Ana Jovanovic", role="board")
    Telescope.objects.create(
        name_sr="Рефрактор 102",
        name_en="Refractor 102",
        kind="refractor",
        aperture_mm=102,
        focal_length_mm=1000,
        is_public=True,
    )
    Telescope.objects.create(
        name_sr="Добсон 250", name_en="Dobsonian 250", kind="reflector", aperture_mm=250
    )
    PriceItem.objects.create(
        category="observatory",
        name_sr="Одрасли",
        name_en="Adults",
        price_rsd=100,
        unit_sr="по особи",
        unit_en="per person",
    )
    PriceItem.objects.create(
        category="planetarium", name_sr="Деца", name_en="Children", price_rsd=0
    )
    OpeningHours.objects.create(
        venue="observatory",
        weekdays=[5, 6],
        opens_at=time(20, 0),
        closes_at=time(22, 0),
        season="all",
    )
    OpeningHours.objects.create(
        venue="planetarium",
        weekdays=[1, 2, 3, 4, 5],
        opens_at=time(10, 0),
        closes_at=time(14, 0),
        season="all",
    )
    Meeting.objects.create(
        name_sr="Састанак чланова",
        name_en="Members' meeting",
        recurrence_sr="сваког првог понедељка у месецу",
        recurrence_en="every first Monday of the month",
    )


@pytest.fixture
def admin_language(request, context, base_url) -> str:
    """Pin the admin language before any admin page is opened (``/admin/`` ignores the URL).

    Default ``sr``; a test picks another one with
    ``@pytest.mark.parametrize("admin_language", ["en"], indirect=True)``.
    """
    from pages.admin_pages import DEFAULT_ADMIN_LANGUAGE, set_admin_language

    language = getattr(request, "param", DEFAULT_ADMIN_LANGUAGE)
    set_admin_language(context, base_url, language)
    return language


@pytest.fixture
def volunteer(site_settings, admin_language):
    from django.contrib.auth import get_user_model

    password = secrets.token_urlsafe(16)
    user = get_user_model().objects.create_superuser(
        username="volunteer", email="volunteer@example.test", password=password
    )
    return user.get_username(), password


@dataclass(frozen=True)
class LectureEvent:
    """The reference event of scenarios 2 and 3: 19:00-21:00 Belgrade, seven days from today."""

    slug: str
    title_sr: str
    title_en: str
    start: datetime
    end: datetime

    @property
    def dates_param(self) -> str:
        return f"{ics_utc(self.start)}/{ics_utc(self.end)}"


@pytest.fixture
def lecture_event(site_settings) -> LectureEvent:
    from apps.events.models import Event

    start, end = belgrade_window(7)
    event = Event.objects.create(
        title_sr="Предавање: Марс",
        title_en="Lecture: Mars",
        slug="predavanje-mars-e2e",
        kind="lecture",
        status="published",
        starts_at=start,
        ends_at=end,
        location_sr="Опсерваторија, Калемегдан",
        location_en="Observatory, Kalemegdan",
        summary_sr="Јавно предавање",
        summary_en="Public lecture",
        price_rsd=200,
    )
    return LectureEvent(event.slug, "Предавање: Марс", "Lecture: Mars", start, end)


@dataclass(frozen=True)
class EventsBlogContent:
    event_slug: str
    cancelled_slug: str
    past_slug: str
    post_slug: str
    tag_slug: str


@pytest.fixture
def events_blog_content(lecture_event) -> EventsBlogContent:
    """Upcoming, cancelled and past events, a post with a tag and a draft."""
    from apps.blog.models import Post, Tag
    from apps.events.models import Event

    start, end = belgrade_window(9)
    Event.objects.create(
        title_sr="Посматрање Месеца",
        title_en="Moon observation",
        slug="posmatranje-meseca-e2e",
        kind="observation",
        status="cancelled",
        starts_at=start,
        ends_at=end,
        summary_sr="Отказано због облака",
        summary_en="Cancelled because of clouds",
    )
    start, end = belgrade_window(-10)
    Event.objects.create(
        title_sr="Курс астрономије",
        title_en="Astronomy course",
        slug="kurs-astronomije-e2e",
        kind="course",
        status="published",
        starts_at=start,
        ends_at=end,
        price_rsd=0,
    )
    tag = Tag.objects.create(name_sr="Опсерваторија", name_en="Observatory", slug="observatory-e2e")
    post = Post.objects.create(
        title_sr="Нови телескоп",
        title_en="New telescope",
        slug="novi-teleskop-e2e",
        kind="news",
        status="published",
        # Dated before every frozen moment (T3 is 7 December): a post "from the future" is a 404,
        # and the default would be the real "now", which lies after the frozen clock.
        published_at=datetime(2026, 12, 1, 10, 0, tzinfo=UTC),
        author_name_sr="Ана Јовановић",
        author_name_en="Ana Jovanovic",
        excerpt_sr="Добили смо нови телескоп.",
        excerpt_en="We got a new telescope.",
        body_sr=(
            "<h2>Поклон</h2><p>Друштво је добило <strong>нови</strong> телескоп. "
            '<a href="https://example.org">Више</a>.</p>'
            "<blockquote>Небо је за све.</blockquote><ul><li>Први</li><li>Други</li></ul>"
        ),
        body_en=(
            "<h2>A gift</h2><p>The society received a <strong>new</strong> telescope. "
            '<a href="https://example.org">More</a>.</p>'
            "<blockquote>The sky is for everyone.</blockquote>"
            "<ul><li>First</li><li>Second</li></ul>"
        ),
    )
    post.tags.add(tag)
    Post.objects.create(
        title_sr="Нацрт вести",
        title_en="Draft post",
        slug="nacrt-vesti-e2e",
        status="draft",
        body_sr="<p>Није објављено.</p>",
    )
    return EventsBlogContent(
        event_slug=lecture_event.slug,
        cancelled_slug="posmatranje-meseca-e2e",
        past_slug="kurs-astronomije-e2e",
        post_slug=post.slug,
        tag_slug=tag.slug,
    )


@pytest.fixture
def new_user_password() -> str:
    """A throwaway password for users created through the admin UI (never reused)."""
    return secrets.token_urlsafe(18)


def png_bytes(size: tuple[int, int] = (64, 48)) -> bytes:
    """A small real PNG generated in memory."""
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", size, (30, 90, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


@dataclass(frozen=True)
class AdminContent:
    """Rows the admin screens are opened on (spec 6.2): two per list, a person with a photo."""

    person_with_photo_pk: int
    event_pk: int
    post_pk: int


@pytest.fixture
def admin_content(events_blog_content, society_content) -> AdminContent:
    """Two people (one with a photo), prices and events, plus a post; all through the ORM."""
    from django.core.files.base import ContentFile

    from apps.blog.models import Post
    from apps.events.models import Event
    from apps.society.models import Person

    person = Person.objects.get(name_sr="Милутин Миланковић")
    person.photo.save("portrait.png", ContentFile(png_bytes()), save=True)
    return AdminContent(
        person_with_photo_pk=person.pk,
        event_pk=Event.objects.get(slug=events_blog_content.event_slug).pk,
        post_pk=Post.objects.get(slug=events_blog_content.post_slug).pk,
    )


@pytest.fixture
def run_axe(page):
    """Returns ``run(context=None, rules=None)`` -> list of axe violations (any impact).

    ``context`` limits axe to selectors (axe context); ``rules`` runs only the listed rule ids.
    """
    from axe_playwright_python.sync_playwright import Axe

    def run(context=None, rules: list[str] | None = None) -> list[dict]:
        options: dict = {"resultTypes": ["violations"]}
        if rules:
            options["runOnly"] = {"type": "rule", "values": rules}
        return Axe().run(page, context=context, options=options).response["violations"]

    return run


# --- stage 4: forecast data (spec 6.8; frozen clock, tests never compute which days show) -----

# Spec 6.4.1: 7Timer cloud code -> percent.
SEVENTIMER_CLOUD_PERCENT = {2: 13, 5: 50, 7: 75}


def _seed_forecast(
    *,
    seventimer_age_hours: float = 0.5,
    seventimer_failed: bool = False,
    nights: frozenset[int] | None = None,
) -> None:
    """Two snapshots covering nine days from the start of today (UTC).

    The nights are those the site shows at the current (frozen) "now" (``forecast_nights``),
    by position:
    the first night: clear (10 % / code 2, seeing 3, transparency 3, wind 3.0 / code 2, dry);
    the second: overcast (85 % / code 7); other days: 50 % / code 5.
    ``nights`` (positions) limits the points to those nights: the snapshots exist, but the
    other days have no data (an empty set: no points at all).
    """
    import hashlib
    from datetime import UTC, time, timedelta
    from decimal import Decimal
    from zoneinfo import ZoneInfo

    from apps.core.models import SourceStatus
    from apps.sky.models import ForecastPoint, ForecastSnapshot
    from apps.sky.services import forecast_nights
    from apps.society.models import OpeningHours

    belgrade = ZoneInfo("Europe/Belgrade")
    now = datetime.now(UTC)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=9)

    if not OpeningHours.objects.filter(venue="observatory").exists():
        OpeningHours.objects.create(
            venue="observatory", weekdays=[5, 6], opens_at=time(20, 0), closes_at=None, season="all"
        )

    position = {night: index for index, night in enumerate(forecast_nights(now))}

    def snapshot(source: str, fetched_at: datetime, issued_at: datetime | None):
        digest = hashlib.sha256(f"{source}{fetched_at.isoformat()}".encode()).hexdigest()
        return ForecastSnapshot.objects.create(
            source=source, fetched_at=fetched_at, issued_at=issued_at, content_hash=digest, raw={}
        )

    open_meteo = snapshot("open-meteo", now - timedelta(minutes=30), None)
    points = []
    moment = start
    while moment < end:
        night = position.get(moment.astimezone(belgrade).date())
        cloud = {CLEAR_NIGHT: 10, OVERCAST_NIGHT: 85}.get(night, 50)
        if nights is not None and night not in nights:
            moment += timedelta(hours=1)
            continue
        points.append(
            ForecastPoint(
                snapshot=open_meteo,
                time=moment,
                cloud_cover=cloud,
                cloud_low=cloud,
                cloud_mid=0,
                cloud_high=0,
                precipitation_mm=Decimal("0.0"),
                precipitation_type="",
                wind_speed=Decimal("3.0"),
            )
        )
        moment += timedelta(hours=1)
    ForecastPoint.objects.bulk_create(points)

    seventimer_fetched = now - timedelta(hours=seventimer_age_hours)
    seventimer = snapshot("7timer", seventimer_fetched, start)
    points = []
    moment = start
    while moment < end:
        night = position.get(moment.astimezone(belgrade).date())
        code = {CLEAR_NIGHT: 2, OVERCAST_NIGHT: 7}.get(night, 5)
        friday = night == CLEAR_NIGHT
        if nights is not None and night not in nights:
            moment += timedelta(hours=3)
            continue
        points.append(
            ForecastPoint(
                snapshot=seventimer,
                time=moment,
                cloud_cover=SEVENTIMER_CLOUD_PERCENT[code],
                precipitation_type="none",
                wind_speed=Decimal("0.3"),
                seeing=3 if friday else 4,
                transparency=3 if friday else 4,
            )
        )
        moment += timedelta(hours=3)
    ForecastPoint.objects.bulk_create(points)

    if seventimer_failed:
        SourceStatus.objects.create(
            source="7timer",
            expected_interval=timedelta(hours=3),
            last_attempt_at=now - timedelta(minutes=5),
            last_success_at=seventimer_fetched,
            last_error_at=now - timedelta(minutes=5),
            last_error="SourceUnavailable: 7Timer returned HTTP 503",
            consecutive_failures=3,
        )


@pytest.fixture
def forecast_fresh(request, site_settings) -> None:
    """Scenario 1: both sources fetched 30 minutes ago (clock: ``DEFAULT_MOMENT``)."""
    _freeze_default_clock(request)
    _seed_forecast()


@pytest.fixture
def forecast_stale(request, site_settings) -> None:
    """Scenario 6, variant A: 7Timer fetched 10 hours ago, its latest attempt failed (503).

    The clock is frozen at ``DEFAULT_MOMENT``.
    """
    _freeze_default_clock(request)
    _seed_forecast(seventimer_age_hours=10, seventimer_failed=True)


@pytest.fixture
def forecast_no_days(request, site_settings) -> None:
    """Both sources fetched, but no point covers any day: every day is ``no_data`` (AC-15).

    The clock is frozen (``NO_DAYS_MOMENT``): whether the no-data nights collapse into one line
    depends on the time of day and the weekday, so the real clock made the tests flaky.
    """
    from scenario_data.forecast_moments import T3 as NO_DAYS_MOMENT  # Monday: nights 7-9 Dec

    _freeze_clock(request, NO_DAYS_MOMENT)
    _ensure_observatory_hours()
    _seed_forecast(nights=frozenset())


@pytest.fixture
def forecast_friday_only(request, site_settings) -> None:
    """Both sources fetched; only the first night shown has points, the others are ``no_data``."""
    from scenario_data.forecast_moments import T3 as NO_DAYS_MOMENT

    _freeze_clock(request, NO_DAYS_MOMENT)
    _ensure_observatory_hours()
    _seed_forecast(nights=frozenset({CLEAR_NIGHT}))


def _freeze_clock(request, moment: datetime) -> None:
    """Freeze "now" at ``moment`` (it keeps ticking) for the test; the live server shares the clock.

    ``time-machine`` patches the clock of the whole process, so the Django thread of
    ``live_server`` sees it too. Called before the data is seeded: the seeding reads "now".
    """
    import time_machine

    traveller = time_machine.travel(moment, tick=True)
    traveller.start()
    request.addfinalizer(traveller.stop)
    request.node.e2e_clock_frozen = True


def _freeze_default_clock(request) -> None:
    """Freeze "now" at ``DEFAULT_MOMENT`` unless the test already froze it at another moment.

    For fixtures that do not care which day it is, but must not depend on the real clock: the
    nights, "tonight" and the observatory evenings are then the same on every run. A fixture that
    needs a specific moment (``_freeze_clock``) wins whichever fixture runs first: it travels
    again, and the default is skipped when the clock is already frozen.
    """
    from scenario_data.forecast_moments import DEFAULT_MOMENT

    if not getattr(request.node, "e2e_clock_frozen", False):
        _freeze_clock(request, DEFAULT_MOMENT)


def _ensure_observatory_hours() -> None:
    """The hours H of the spec: Friday and Saturday (ISO 5, 6) from 20:00, no closing time."""
    from datetime import time

    from apps.society.models import OpeningHours

    if not OpeningHours.objects.filter(venue="observatory").exists():
        OpeningHours.objects.create(
            venue="observatory", weekdays=[5, 6], opens_at=time(20, 0), closes_at=None, season="all"
        )


@pytest.fixture
def frozen_forecast(request, site_settings):
    """Factory ``scene(moment, *, nights=None, snapshots=True, ...)``: freeze the clock, seed.

    ``nights`` limits the points to the nights at those positions (see ``_seed_forecast``);
    ``snapshots=False`` leaves the forecast tables empty (only the hours H exist).
    """

    def scene(moment: datetime, *, snapshots: bool = True, **seed) -> None:
        _freeze_clock(request, moment)
        _ensure_observatory_hours()
        if snapshots:
            _seed_forecast(**seed)

    return scene


# State -> (moment, seed arguments); ``fresh`` / ``stale`` / ``empty`` use ``DEFAULT_MOMENT``.
FROZEN_FORECAST_STATES = {
    # AC-1/AC-3: Thursday 10th closed, Friday and Saturday observatory evenings.
    "session": ("T1", {}),
    # AC-5: both sources fetched, no night covered: every night is "unavailable".
    "no_days": ("T1", {"nights": frozenset()}),
    # AC-7: only the first night is covered.
    "first_only": ("T1", {"nights": frozenset({0})}),
    # AC-6: Thursday 23:30; the 11th and 12th are covered, the 13th is "not yet".
    "not_yet": ("T2", {"nights": frozenset({0, 1})}),
    # AC-15: 7Timer is 10 hours old and failed; the nights are the frozen ones (10-12 December).
    "session_stale": ("T1", {"seventimer_age_hours": 10, "seventimer_failed": True}),
}


@pytest.fixture
def forecast_state(request, site_settings) -> str:
    """The state of the forecast cache; use indirectly.

    ``fresh`` | ``stale`` | ``empty`` (no snapshots, scenario 6 variant B) run at
    ``DEFAULT_MOMENT``; the states of ``FROZEN_FORECAST_STATES`` run at the moment they name.
    """
    from scenario_data import forecast_moments

    state = request.param
    if state in ("fresh", "stale", "empty"):
        _freeze_default_clock(request)
    if state == "fresh":
        _seed_forecast()
    elif state == "stale":
        _seed_forecast(seventimer_age_hours=10, seventimer_failed=True)
    elif state in FROZEN_FORECAST_STATES:
        moment_name, seed = FROZEN_FORECAST_STATES[state]
        _freeze_clock(request, getattr(forecast_moments, moment_name))
        _ensure_observatory_hours()
        _seed_forecast(**seed)
    else:
        assert state == "empty", state
    return state


# --- stage 5: Mars photos (spec 6.8; rows by ORM, preview files served by page.route) ---------


def jpeg_bytes(size: tuple[int, int] = (800, 600)) -> bytes:
    """A small flat-colour JPEG generated in memory (about 5 KB at 800x600)."""
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", size, (170, 90, 60)).save(buffer, format="JPEG", quality=60)
    return buffer.getvalue()


def _serve_mars_previews(page) -> None:
    """``live_server`` does not serve media (and tests use an in-memory storage): answer here."""
    body = jpeg_bytes()
    page.route(
        "**/media/mars/**",
        lambda route: route.fulfill(status=200, content_type="image/jpeg", body=body),
    )


def _seed_mars(*, age_hours: float, failed: bool = False) -> None:
    """The set M1 without frame 106; ``fetched_at`` of every row is ``now - age_hours``.

    "Now" is the frozen clock: the callers freeze it first (``_freeze_default_clock``).
    """
    from datetime import UTC, timedelta

    from scenario_data.mars_set import M1_ROWS

    from apps.core.models import SourceStatus
    from apps.mars.models import MarsPhoto

    now = datetime.now(UTC)
    fetched_at = now - timedelta(hours=age_hours)
    for api_id, rover, sol, taken_at, code, name, credit, hidden, has_preview in M1_ROWS:
        MarsPhoto.objects.create(
            api_id=api_id,
            rover=rover,
            sol=sol,
            earth_date=taken_at.date(),
            taken_at=taken_at,
            camera_code=code,
            camera_name=name,
            credit=credit,
            image_url=f"https://mars.nasa.gov/img/{api_id}_800.jpg",
            full_image_url=f"https://mars.nasa.gov/img/{api_id}.png",
            source_link=f"https://mars.nasa.gov/raw/{api_id}" if api_id != 103 else "",
            preview=f"mars/{rover}/{api_id}.jpg" if has_preview else "",
            preview_width=800 if has_preview else None,
            preview_height=600 if has_preview else None,
            is_hidden=hidden,
            fetched_at=fetched_at,
        )
    if failed:
        SourceStatus.objects.create(
            source="mars",
            expected_interval=timedelta(hours=3),
            last_attempt_at=now - timedelta(minutes=5),
            last_success_at=fetched_at,
            last_error_at=now - timedelta(minutes=5),
            last_error=(
                "MarsApiUnavailable: perseverance: Mars API returned HTTP 503 (db_unavailable)"
            ),
            consecutive_failures=4,
        )


@pytest.fixture
def mars_fresh(request, site_settings, page) -> None:
    """Scenario 7: M1, fetched 30 minutes ago (clock: ``DEFAULT_MOMENT``)."""
    _freeze_default_clock(request)
    _serve_mars_previews(page)
    _seed_mars(age_hours=0.5)


@pytest.fixture
def mars_stale(request, site_settings, page) -> None:
    """Scenario 8, variant A: M1 fetched 12 hours ago; the latest refresh failed with a 503.

    The clock is frozen at ``DEFAULT_MOMENT``.
    """
    _freeze_default_clock(request)
    _serve_mars_previews(page)
    _seed_mars(age_hours=12, failed=True)


@pytest.fixture
def mars_state(request, site_settings, page) -> str:
    """``fresh`` | ``stale`` | ``empty`` (no rows, scenario 8 variant B); use indirectly."""
    state = request.param
    _freeze_default_clock(request)
    _serve_mars_previews(page)
    if state == "fresh":
        _seed_mars(age_hours=0.5)
    elif state == "stale":
        _seed_mars(age_hours=12, failed=True)
    else:
        assert state == "empty", state
    return state


# --- stage 6: sky nights (spec 6.8; rows by ORM, frozen clock, labels computed with zoneinfo) --


@pytest.fixture
def sky_nights(request, site_settings):
    """Scenario 9: nights D0, D0+1, D0+2 and D0-30 (set N1 shifted); D0+3 and D0-31 have none.

    The clock is frozen at ``DEFAULT_MOMENT``, so D0 is Thursday 10 December 2026.
    """
    _freeze_default_clock(request)
    from scenario_data.sky import make_night, sky_dates

    dates = sky_dates()
    for night in (dates.tonight, dates.next_night, dates.after_next, dates.past):
        make_night(night)
    return dates


@pytest.fixture
def sky_state(request, site_settings):
    """``night`` (rows of ``sky_nights``) | ``empty`` (no rows at all); use indirectly."""
    from scenario_data.sky import make_night, sky_dates

    state = request.param
    _freeze_default_clock(request)
    dates = sky_dates()
    if state == "night":
        for night in (dates.tonight, dates.next_night, dates.after_next, dates.past):
            make_night(night)
    else:
        assert state == "empty", state
    return state


@pytest.fixture
def forecast_with_moon(forecast_fresh) -> None:
    """Scenario 10: the data of scenario 1 plus a sky night for every day around today.

    The Moon is up the whole night and 80 % lit, so whichever nights the site shows
    get the note ``moon_bright``; the test never computes which days those are.
    The clock is frozen at ``DEFAULT_MOMENT`` by ``forecast_fresh``.
    """
    from datetime import timedelta

    from scenario_data.sky import MOON_UP_ALL_NIGHT, make_night, tonight_date

    first = tonight_date() - timedelta(days=1)
    for offset in range(12):
        make_night(first + timedelta(days=offset), **MOON_UP_ALL_NIGHT)


@pytest.fixture
def session_with_moon(request, site_settings) -> None:
    """The ``session`` state (Thursday, nights 10-12 December) plus a sky night around each day.

    The Moon is up all night, so the cards get ``forecast-sky`` (darkness line and Moon note).
    """
    from datetime import timedelta

    from scenario_data.forecast_moments import T1
    from scenario_data.sky import MOON_UP_ALL_NIGHT, make_night, tonight_date

    _freeze_clock(request, T1)
    _ensure_observatory_hours()
    _seed_forecast()
    first = tonight_date() - timedelta(days=1)
    for offset in range(12):
        make_night(first + timedelta(days=offset), **MOON_UP_ALL_NIGHT)


# --- stage D3.2: the home sections built from society data -----------------------------------


@pytest.fixture
def home_sections(society_content):
    """``society_content`` plus the notes and the membership price the new home sections read."""
    from apps.society.models import OpeningHours, PriceItem

    OpeningHours.objects.filter(venue="observatory").update(
        note_sr="Долазите на време.", note_en="Please come on time."
    )
    OpeningHours.objects.filter(venue="planetarium").update(
        note_sr="Груписане посете су по договору.", note_en="Group visits by arrangement."
    )
    PriceItem.objects.create(
        category="planetarium",
        name_sr="Одрасли",
        name_en="Adults",
        price_rsd=300,
        note_sr="Карте се купују на благајни.",
        note_en="Tickets are sold at the desk.",
        order=5,
    )
    PriceItem.objects.create(
        category="membership",
        name_sr="Чланарина",
        name_en="Membership",
        price_rsd=1400,
        unit_sr="годишње",
        unit_en="per year",
        note_sr="Укључује предавања.",
        note_en="Includes the lectures.",
    )


PLANETARIUM_ADDRESS = {
    "sr": "Булевар војводе Бојовића 5, Доњи град Београдске тврђаве",
    "en": "Bulevar vojvode Bojovića 5, Lower Town of the Belgrade Fortress",
}


@pytest.fixture
def planetarium_address(site_settings) -> dict[str, str]:
    """``SiteSettings.planetarium_address`` (the live server flush wipes the migration's value)."""
    from apps.core.models import SiteSettings

    SiteSettings.objects.filter(pk=1).update(
        planetarium_address_sr=PLANETARIUM_ADDRESS["sr"],
        planetarium_address_en=PLANETARIUM_ADDRESS["en"],
    )
    return PLANETARIUM_ADDRESS


@pytest.fixture
def home_full(
    home_sections, events_blog_content, forecast_fresh, sky_nights, mars_fresh, planetarium_address
):
    """The home page with every block: first visit, forecast, events, sky, Mars, posts, price.

    The clock is frozen (``forecast_fresh``): Thursday 10 December 2026, 16:00 Belgrade, so the
    nearest opening of the observatory is Friday 11 December 20:00.
    """
    return events_blog_content


# --- stage R2: volunteer accounts of the permission groups (not superusers) ---------------------


def _group_staff_user(group_name: str, username: str):
    """A staff member (not a superuser) in ``group_name``; the group comes from ``post_migrate``.

    The test never creates the group or its permissions itself: they are owned by
    ``apps.core.groups`` and must already exist after migrate/flush.
    """
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group

    group = Group.objects.filter(name=group_name).first()
    if group is None:
        pytest.fail(
            f"Group {group_name!r} does not exist: apps.core.groups.sync_volunteer_groups() "
            "must run on post_migrate (also after the flush that follows each live_server test)."
        )
    password = secrets.token_urlsafe(16)
    user = get_user_model().objects.create_user(
        username=username,
        email=f"{username}@example.test",
        password=password,
        is_staff=True,
        is_superuser=False,
    )
    user.groups.add(group)
    return user.get_username(), password


@pytest.fixture
def editor_volunteer(site_settings, admin_language):
    """Credentials ``(username, password)`` of a staff member of the editor group."""
    from apps.core.groups import EDITOR_GROUP

    return _group_staff_user(EDITOR_GROUP, "editor-volunteer")


@pytest.fixture
def board_volunteer(site_settings, admin_language):
    """Credentials ``(username, password)`` of a staff member of the board group."""
    from apps.core.groups import BOARD_GROUP

    return _group_staff_user(BOARD_GROUP, "board-volunteer")


# --- stage R4: observing posts (spec 6.4, 6.8; rows by ORM, photos served by page.route) --------

OBSERVATION_EDITOR_USERNAME = "urednik-test"
OBSERVATION_EDITOR_FIRST_NAME = "Милица"
OBSERVATION_EDITOR_LAST_NAME = "Јовановић"
OBSERVATION_EDITOR_ROLE_SR = "уредница"
OBSERVATION_EDITOR_ROLE_EN = "editor"


def serve_observation_photos(page) -> None:
    """Tests use an in-memory storage and ``live_server`` serves no media: answer here."""
    body = png_bytes((640, 480))
    page.route(
        "**/media/blog/observations/**",
        lambda route: route.fulfill(status=200, content_type="image/png", body=body),
    )


@pytest.fixture
def observation_media(page) -> None:
    serve_observation_photos(page)


@pytest.fixture
def urednik(site_settings, admin_language):
    """``(username, password)`` of the editor group member who writes observing posts."""
    from django.contrib.auth import get_user_model

    from apps.core.groups import EDITOR_GROUP
    from apps.core.models import UserProfile

    credentials = _group_staff_user(EDITOR_GROUP, OBSERVATION_EDITOR_USERNAME)
    user = get_user_model().objects.get(username=OBSERVATION_EDITOR_USERNAME)
    user.first_name = OBSERVATION_EDITOR_FIRST_NAME
    user.last_name = OBSERVATION_EDITOR_LAST_NAME
    user.save(update_fields=["first_name", "last_name"])
    UserProfile.objects.create(
        user=user, role_sr=OBSERVATION_EDITOR_ROLE_SR, role_en=OBSERVATION_EDITOR_ROLE_EN
    )
    return credentials


def make_observation_post(slug: str, night, *, photos: int = 0, author=None, title: str = ""):
    """A published post about the night ``night`` with ``photos`` generated photos."""
    from django.core.files.base import ContentFile
    from django.utils import timezone

    from apps.blog.models import ObservationPhoto, Post

    label = night.isoformat() if night else "none"
    title = title or f"Посматрање {label}"
    post = Post.objects.create(
        title_sr=title,
        title_en=f"Observing {label}",
        slug=slug,
        kind="blog",
        status="published",
        published_at=timezone.now(),
        author=author,
        excerpt_sr="Кратак извештај.",
        excerpt_en="A short report.",
        body_sr="<p>Било је занимљиво вече.</p>",
        body_en="<p>It was an interesting evening.</p>",
        observed_night=night,
    )
    for order in range(photos):
        photo = ObservationPhoto(
            post=post,
            sort_order=order,
            alt_sr=f"Снимак {order + 1}",
            alt_en=f"Shot {order + 1}",
            caption_sr=f"Опис {order + 1}" if order == 0 else "",
            caption_en=f"Caption {order + 1}" if order == 0 else "",
            credit_sr=f"Ана Петровић {order + 1}",
            credit_en=f"Ana Petrovic {order + 1}",
        )
        photo.image.save(f"shot{order}.png", ContentFile(png_bytes((640, 480))), save=False)
        photo.save()
    return post


@pytest.fixture
def observation_posts(site_settings, observation_media, urednik) -> dict[str, str]:
    """One post per state of the night card (``scenario_data.observations.SLUGS``).

    The author is the editor of ``urednik``; every night but ``no_go`` has no sky row, and the
    ``no_go`` night has the sky (set N1), a final forecast and a Moon note.
    """
    from datetime import UTC, timedelta
    from decimal import Decimal

    from scenario_data import observations as obs
    from scenario_data.sky import make_night

    from apps.sky.models import ForecastRecord

    author = _user_by_name(OBSERVATION_EDITOR_USERNAME)
    make_night(obs.NIGHT_NO_GO)
    common = {
        "wind_max": Decimal("3.0"),
        "precipitation": False,
        "open_meteo_fetched_at": obs.NO_GO_COMPUTED_AT - timedelta(minutes=20),
        "seventimer_fetched_at": obs.NO_GO_COMPUTED_AT - timedelta(minutes=50),
    }
    start, end = obs.NO_GO_WINDOW
    ForecastRecord.objects.create(
        night=obs.NIGHT_NO_GO,
        window_start=start,
        window_end=end,
        verdict="no_go",
        reasons=[{"code": "cloudy", "cloud": 85, "source": "Open-Meteo"}],
        cloud_open_meteo=85,
        cloud_seventimer=75,
        moon_note="moon_bright",
        computed_at=obs.NO_GO_COMPUTED_AT,
        **common,
    )
    for night, verdict, reason in (
        (obs.NIGHT_GO, "go", {"code": "clear", "cloud": 10, "source": "Open-Meteo"}),
        (obs.NIGHT_MAYBE, "maybe", {"code": "partly_cloudy", "cloud": 50, "source": "Open-Meteo"}),
    ):
        window_start = _utc_evening(night)
        ForecastRecord.objects.create(
            night=night,
            window_start=window_start,
            window_end=window_start + timedelta(hours=3),
            verdict=verdict,
            reasons=[reason],
            cloud_open_meteo=reason["cloud"],
            computed_at=window_start - timedelta(hours=1),
            **common,
        )
    ahead = obs.not_final_window()
    ForecastRecord.objects.create(
        night=ahead.night,
        window_start=ahead.start,
        window_end=ahead.end,
        verdict="go",
        reasons=[{"code": "clear", "cloud": 10, "source": "Open-Meteo"}],
        cloud_open_meteo=10,
        computed_at=datetime.now(UTC),
        **common,
    )
    nights = {
        "no_go": (obs.NIGHT_NO_GO, 2),
        "go": (obs.NIGHT_GO, 1),
        "maybe": (obs.NIGHT_MAYBE, 0),
        "not_final": (ahead.night, 1),
        "thursday": (obs.NIGHT_THURSDAY, 0),
        "unsaved": (obs.NIGHT_UNSAVED, 0),
        "out_of_range": (obs.NIGHT_OUT_OF_RANGE, 0),
    }
    for state, (night, photos) in nights.items():
        make_observation_post(obs.SLUGS[state], night, photos=photos, author=author)
    return dict(obs.SLUGS)


def _user_by_name(username: str):
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(username=username)


def _utc_evening(night):
    """18:00 Belgrade (CET, November) of ``night`` in UTC."""
    from datetime import UTC, time

    return datetime.combine(night, time(17, 0), tzinfo=UTC)


# --- design pass after the critique: shared world and the Mars-rover factory ---------------------

SHARED_NOTE_SR = "Цена није потврђена. Проверите телефоном."
SHARED_NOTE_EN = "The price is not confirmed. Check by phone."


@pytest.fixture
def thursday(frozen_forecast) -> None:
    """Thursday 10 December 2026, 16:00 Belgrade, hours H, the forecast of the three nights."""
    from scenario_data.forecast_moments import T1

    frozen_forecast(T1)


@pytest.fixture
def polish_world(thursday, home_sections, events_blog_content, mars_fresh, sky_nights) -> None:
    """Every page of the design passes has something to show; plain data, no em dash in it.

    The price notes repeat (the shared plaque), the president has a biography (``details``).
    """
    from apps.society.models import Person, PriceItem

    for name_sr, name_en in (("Деца", "Children"), ("Ученици", "Pupils")):
        PriceItem.objects.create(
            category="observatory",
            name_sr=name_sr,
            name_en=name_en,
            price_rsd=50,
            note_sr=SHARED_NOTE_SR,
            note_en=SHARED_NOTE_EN,
        )
    Person.objects.filter(role="president").update(
        bio_sr="Председник друштва од 2020.", bio_en="President of the society since 2020."
    )
    Person.objects.filter(role="founder").update(
        bio_sr="Један од оснивача.", bio_en="One of the founders."
    )


@pytest.fixture
def seed_rover(page, site_settings):
    """Factory ``seed(rover, count)``: ``count`` displayable frames, one camera each."""
    from datetime import UTC, timedelta

    from apps.mars.models import MarsPhoto

    body = jpeg_bytes()
    page.route(
        "**/media/mars/**",
        lambda route: route.fulfill(status=200, content_type="image/jpeg", body=body),
    )
    first_id = {"perseverance": 7000, "curiosity": 8000}

    def seed(rover: str, count: int) -> None:
        now = datetime.now(UTC)
        for index in range(count):
            api_id = first_id[rover] + index
            taken_at = now - timedelta(hours=index + 1)
            MarsPhoto.objects.create(
                api_id=api_id,
                rover=rover,
                sol=2000 - index,
                earth_date=taken_at.date(),
                taken_at=taken_at,
                camera_code=f"CAM_{index}",
                camera_name=f"Camera {index}",
                credit="NASA/JPL-Caltech",
                image_url=f"https://mars.nasa.gov/img/{api_id}_800.jpg",
                full_image_url=f"https://mars.nasa.gov/img/{api_id}.png",
                source_link=f"https://mars.nasa.gov/raw/{api_id}",
                preview=f"mars/{rover}/{api_id}.jpg",
                preview_width=800,
                preview_height=600,
                fetched_at=now - timedelta(minutes=30),
            )

    return seed
