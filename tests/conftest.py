"""Shared fixtures. Tests run with config.settings.test (PostgreSQL from DATABASE_URL)."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
import time_machine
from django.http import HttpResponse

BELGRADE = ZoneInfo("Europe/Belgrade")
SUMMER_NOW = datetime(2026, 7, 15, 12, 0, tzinfo=BELGRADE)
WINTER_NOW = datetime(2026, 1, 15, 12, 0, tzinfo=BELGRADE)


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
def run_middleware(rf):
    """Run LatinScriptMiddleware around a fake view returning the given response."""

    def _run(response: HttpResponse, path: str = "/sr-latn/") -> HttpResponse:
        from apps.core.middleware import LatinScriptMiddleware

        middleware = LatinScriptMiddleware(lambda request: response)
        return middleware(rf.get(path))

    return _run
