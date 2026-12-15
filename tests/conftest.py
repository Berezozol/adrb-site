"""Shared fixtures. Tests run with config.settings.test (PostgreSQL from DATABASE_URL)."""

from datetime import UTC, date, datetime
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


# --- Stage 6: sky over Belgrade ----------------------------------------------------------------
# Friday 2026-12-04 16:00 Belgrade (= 15:00Z): the default night is 2026-12-04 (set N1).
SKY_NOW = datetime(2026, 12, 4, 15, 0, tzinfo=UTC)


@pytest.fixture
def freeze_sky_now():
    """Freeze the clock at SKY_NOW: 2026-12-04 15:00Z (16:00 Europe/Belgrade)."""
    with time_machine.travel(SKY_NOW, tick=False):
        yield SKY_NOW


@pytest.fixture
def no_network(monkeypatch):
    """Any `socket.connect` fails: the sky calculation must work without a network (AC-1)."""
    import socket

    def refuse(self, address, *args, **kwargs):
        raise OSError(f"network is disabled in this test (connect to {address!r})")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)


# --- Stage 5: Mars today -----------------------------------------------------------------------
# Sunday 2026-11-22 12:00 Belgrade (= 11:00Z); the photos of the set M1 were fetched 2 h before.
MARS_NOW = datetime(2026, 11, 22, 12, 0, tzinfo=BELGRADE)


@pytest.fixture
def freeze_mars_now():
    """Freeze the clock at MARS_NOW: 2026-11-22 12:00 Europe/Belgrade (= 11:00Z)."""
    with time_machine.travel(MARS_NOW, tick=False):
        yield MARS_NOW


@pytest.fixture
def isolated_media(settings):
    """A fresh in-memory media storage for one test (preview files never leak between tests).

    Re-assigning STORAGES makes Django's `setting_changed` handler drop the cached storage objects,
    so the next access builds a new, empty `InMemoryStorage`; the real `media/` is never touched.
    """
    settings.STORAGES = {**settings.STORAGES}


@pytest.fixture
def mars_public_url_unset(settings):
    """The links 'photo in Mars API' are built from MARS_API_BASE_URL (https://mars-api.test)."""
    settings.MARS_API_PUBLIC_URL = ""


# --- Stage R4: observation posts ---------------------------------------------------------------
# Saturday 2026-12-05 21:00Z (22:00 Belgrade): the night of 2026-11-28 is a week in the past.
OBSERVATION_NOW = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)


@pytest.fixture
def freeze_observation_now():
    """Freeze the clock at OBSERVATION_NOW: 2026-12-05 21:00Z (22:00 Europe/Belgrade)."""
    with time_machine.travel(OBSERVATION_NOW, tick=False):
        yield OBSERVATION_NOW


# --- Stage 9: outbound-address guard (ADR 0013) --------------------------------------------------


@pytest.fixture
def outbound_net(monkeypatch):
    """Fake DNS (`apps.core.outbound.resolve_host`) and fake TCP connect (`SyncBackend`).

    Nothing leaves the process: the fake connect returns a stream whose TLS handshake is refused.
    """
    from tests.outbound_helpers import install_outbound_net

    return install_outbound_net(monkeypatch)


# --- Demo content: photos, people, lunar month -------------------------------------------------
# Tuesday 2026-12-15 15:00Z (16:00 Belgrade, standard time): the default night is 2026-12-15.
MOON_NOW = datetime(2026, 12, 15, 15, 0, tzinfo=UTC)


@pytest.fixture
def freeze_moon_now():
    """Freeze the clock at MOON_NOW: 2026-12-15 15:00Z (16:00 Europe/Belgrade)."""
    with time_machine.travel(MOON_NOW, tick=False):
        yield MOON_NOW
