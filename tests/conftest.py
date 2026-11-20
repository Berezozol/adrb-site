"""Shared fixtures. Tests run with config.settings.test (PostgreSQL from DATABASE_URL)."""

import pytest
from django.http import HttpResponse


@pytest.fixture
def run_middleware(rf):
    """Run LatinScriptMiddleware around a fake view returning the given response."""

    def _run(response: HttpResponse, path: str = "/sr-latn/") -> HttpResponse:
        from apps.core.middleware import LatinScriptMiddleware

        middleware = LatinScriptMiddleware(lambda request: response)
        return middleware(rf.get(path))

    return _run
