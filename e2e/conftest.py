"""Shared e2e fixtures: live server, base URL, axe helper, trace/screenshot on failure."""

import os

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
