"""Settings of the Mars sources are validated when settings are imported (fail fast).

Same method as `test_settings_site_url.py`: a child process imports Django with the value in the
environment (spec stage-5, section 13.4 and 13.6).
"""

import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.integration


def django_setup(**env: str) -> subprocess.CompletedProcess[str]:
    full = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test", **env}
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        env=full,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.mark.parametrize(
    "value",
    [
        "https://user:pass@mars-api.example",
        "https://user@mars-api.example",
        "https://mars-api.example?token=1",
        "https://mars-api.example#frag",
        "ftp://mars-api.example",
        "mars-api.example",
    ],
    ids=["login-password", "login", "query", "fragment", "ftp", "no-scheme"],
)
def test_settings_with_invalid_mars_api_base_url_fail_fast(value):
    result = django_setup(MARS_API_BASE_URL=value)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert "MARS_API_BASE_URL" in result.stderr


@pytest.mark.parametrize(
    "value",
    ["", "https://mars-api.example", "http://localhost:8000", "http://host.docker.internal:8000"],
    ids=["empty", "https", "localhost", "docker-host"],
)
def test_settings_with_valid_or_empty_mars_api_base_url_load(value):
    result = django_setup(MARS_API_BASE_URL=value)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "value",
    ["", "   ", ",", "*", "*.nasa.gov", "https://mars.nasa.gov", "mars.nasa.gov:443", "mars nasa"],
    ids=["empty", "blank", "comma", "star", "wildcard", "scheme", "port", "space"],
)
def test_settings_with_invalid_mars_image_hosts_fail_fast(value):
    result = django_setup(MARS_IMAGE_HOSTS=value)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr
    assert "MARS_IMAGE_HOSTS" in result.stderr


@pytest.mark.parametrize(
    "value",
    ["mars.nasa.gov", "mars.nasa.gov, images.nasa.gov", "a-b.example"],
    ids=["default", "two-hosts", "dash"],
)
def test_settings_with_valid_mars_image_hosts_load(value):
    result = django_setup(MARS_IMAGE_HOSTS=value)
    assert result.returncode == 0, result.stderr


def test_settings_default_mars_image_hosts_is_mars_nasa_gov():
    env = {k: v for k, v in os.environ.items() if k != "MARS_IMAGE_HOSTS"}
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import django; django.setup(); from django.conf import settings; "
            "print(settings.MARS_IMAGE_HOSTS)",
        ],
        env={**env, "DJANGO_SETTINGS_MODULE": "config.settings.test"},
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "['mars.nasa.gov']"
