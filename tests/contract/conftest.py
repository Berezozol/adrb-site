"""Shared pieces for Mars API contract tests: fixture loading, respx router, client."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from typing import Any

import pytest
import respx

from apps.mars.sources.mars_api import MarsApiClient
from tests.contract.helpers import BASE_URL, load_fixture


@pytest.fixture
def fixture_json() -> Callable[[str], dict[str, Any]]:
    """Return a fresh deep copy of a recorded fixture, safe to mutate."""

    def _load(name: str) -> dict[str, Any]:
        return copy.deepcopy(load_fixture(name))

    return _load


@pytest.fixture
def mars_mock() -> Iterator[respx.MockRouter]:
    """Router that rejects any request without a registered route (no network)."""
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as router:
        yield router


@pytest.fixture
def photos_route(mars_mock: respx.MockRouter) -> Callable[[str], respx.Route]:
    """Register the photos route for a rover and return it."""

    def _route(rover: str) -> respx.Route:
        return mars_mock.get(f"{BASE_URL}/api/v2/rovers/{rover}/photos")

    return _route


@pytest.fixture
def client() -> Iterator[MarsApiClient]:
    with MarsApiClient(BASE_URL, user_agent="adrb-site/test", backoff_seconds=0) as c:
        yield c
