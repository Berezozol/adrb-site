"""Mars API client configuration: photo page URL, settings, version (stage 1 AC-13, AC-14)."""

from __future__ import annotations

import tomllib
from pathlib import Path

import httpx
import pytest
import respx
from django.core.exceptions import ImproperlyConfigured

from apps.mars.sources.mars_api import MarsApiClient

pytestmark = pytest.mark.unit

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"
EMPTY_PAGE = {"items": [], "page": 1, "per_page": 50, "total": 0}


@pytest.mark.parametrize(
    "base_url",
    [
        pytest.param("https://mars-api.test", id="no-trailing-slash"),
        pytest.param("https://mars-api.test/", id="trailing-slash"),
    ],
)
def test_photo_page_url_any_base_form_builds_single_slash_url(base_url):
    with MarsApiClient(base_url) as client:
        assert client.photo_page_url(81234) == "https://mars-api.test/photos/81234"


def test_from_settings_empty_base_url_raises_improperly_configured_without_requests(settings):
    settings.MARS_API_BASE_URL = ""

    with respx.mock(assert_all_mocked=True) as router, pytest.raises(ImproperlyConfigured):
        MarsApiClient.from_settings()

    assert router.calls.call_count == 0


def test_from_settings_test_base_url_builds_client_with_versioned_user_agent(settings):
    # config.settings.test pins this base for respx routes.
    assert settings.MARS_API_BASE_URL == "https://mars-api.test"

    with respx.mock(assert_all_mocked=True) as router:
        route = router.get("https://mars-api.test/api/v2/rovers/curiosity/photos").mock(
            return_value=httpx.Response(200, json=EMPTY_PAGE)
        )
        with MarsApiClient.from_settings() as client:
            client.recent_full_photos("curiosity")
            assert client.photo_page_url(5) == "https://mars-api.test/photos/5"

    assert route.calls.last.request.headers["User-Agent"] == f"adrb-site/{settings.APP_VERSION}"


def test_from_settings_other_base_url_is_used_for_requests(settings):
    settings.MARS_API_BASE_URL = "https://other-mars.test"

    with respx.mock(assert_all_mocked=True) as router:
        route = router.get("https://other-mars.test/api/v2/rovers/perseverance/photos").mock(
            return_value=httpx.Response(200, json=EMPTY_PAGE)
        )
        with MarsApiClient.from_settings() as client:
            client.recent_full_photos("perseverance")

    assert route.call_count == 1


def test_app_version_matches_pyproject_project_version(settings):
    expected = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["version"]

    assert expected == settings.APP_VERSION
