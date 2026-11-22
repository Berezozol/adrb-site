"""Shared fixtures. Tests run with config.settings.test (PostgreSQL from DATABASE_URL)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.http import HttpResponse

BELGRADE = ZoneInfo("Europe/Belgrade")
SUMMER_NOW = datetime(2026, 7, 15, 12, 0, tzinfo=BELGRADE)
WINTER_NOW = datetime(2026, 1, 15, 12, 0, tzinfo=BELGRADE)
EVENTS_NOW = datetime(2026, 11, 20, 12, 0, tzinfo=BELGRADE)  # 11:00Z, a Friday


@pytest.fixture
def summer_day() -> date:
    return SUMMER_NOW.date()


@pytest.fixture
def winter_day() -> date:
    return WINTER_NOW.date()


@pytest.fixture
def freeze_summer():
    """Freeze the clock at 2026-07-15 12:00 Europe/Belgrade (daylight saving time)."""
    with time_machine.travel(SUMMER_NOW, tick=False):
        yield SUMMER_NOW


@pytest.fixture
def freeze_winter():
    """Freeze the clock at 2026-01-15 12:00 Europe/Belgrade (standard time)."""
    with time_machine.travel(WINTER_NOW, tick=False):
        yield WINTER_NOW


@pytest.fixture
def freeze_events_now():
    """Freeze the clock at NOW of stage 3: Friday 2026-11-20 12:00 Europe/Belgrade (= 11:00Z)."""
    with time_machine.travel(EVENTS_NOW, tick=False):
        yield EVENTS_NOW


@pytest.fixture
def no_site_url(settings):
    """SITE_URL is empty in tests: absolute addresses fall back to the request (testserver)."""
    settings.SITE_URL = ""


@pytest.fixture
def run_middleware(rf):
    """Run LatinScriptMiddleware around a fake view returning the given response."""

    def _run(response: HttpResponse, path: str = "/sr-latn/") -> HttpResponse:
        from apps.core.middleware import LatinScriptMiddleware

        middleware = LatinScriptMiddleware(lambda request: response)
        return middleware(rf.get(path))

    return _run


@pytest.fixture(autouse=True)
def _reset_active_language():
    """The test client leaves the language of the last request active; do not leak it."""
    from django.utils import translation

    yield
    translation.deactivate_all()
    translation.deactivate()


# --- Stage 4: observing forecast ---------------------------------------------------------------
# Thursday 2026-11-26 12:00 Belgrade (= 11:00Z): the next Friday and Saturday are 27 and 28
# November, the observatory window (winter, 20:00, no closing time) is 19:00Z-22:00Z.
FORECAST_NOW = datetime(2026, 11, 26, 12, 0, tzinfo=BELGRADE)


@pytest.fixture
def freeze_forecast_now():
    """Freeze the clock at FORECAST_NOW: Thursday 2026-11-26 12:00 Europe/Belgrade (= 11:00Z)."""
    with time_machine.travel(FORECAST_NOW, tick=False):
        yield FORECAST_NOW


@pytest.fixture
def forecast_mock():
    """respx router that fails on any request without a registered route (no network)."""
    import respx

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as router:
        yield router


@pytest.fixture
def no_sleep(monkeypatch):
    """Retries must not wait: the clients' backoff goes through time.sleep (via tenacity)."""
    import time

    monkeypatch.setattr(time, "sleep", lambda seconds: None)
