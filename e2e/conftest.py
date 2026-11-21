"""Shared e2e fixtures: live server, base URL, axe helper, trace/screenshot on failure."""

import os
import secrets

# Must be set before Django objects are touched: Playwright's sync API runs an event loop
# in the same thread, which Django's async-safety guard would otherwise reject.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

from pathlib import Path

import pytest

ARTIFACTS_DIR = Path(os.environ.get("E2E_ARTIFACTS_DIR", "test-results"))
BLOCKING_IMPACTS = ("serious", "critical")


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
def volunteer(site_settings):
    from django.contrib.auth import get_user_model

    password = secrets.token_urlsafe(16)
    user = get_user_model().objects.create_superuser(
        username="volunteer", email="volunteer@example.test", password=password
    )
    return user.get_username(), password
