"""SITE_URL is validated when settings are imported (fail fast): scheme://hostname[:port]."""

import os
import subprocess
import sys

import pytest

pytestmark = pytest.mark.integration


def django_setup(site_url: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "SITE_URL": site_url, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.mark.parametrize(
    "value",
    [
        "adrb.example",
        "ftp://adrb.example",
        "https://adrb.example/",
        'https://x"onmouseover=alert(1)',
        "https://user@host",
        "https://a<b",
        "https://host path",
    ],
    ids=["no-scheme", "ftp", "trailing-slash", "quote-injection", "userinfo", "angle", "space"],
)
def test_settings_with_invalid_site_url_fail_fast_with_improperly_configured(value):
    result = django_setup(value)
    assert result.returncode != 0
    assert "ImproperlyConfigured" in result.stderr


@pytest.mark.parametrize(
    "value",
    ["", "https://adrb.example", "http://localhost:8100", "http://127.0.0.1:8100"],
    ids=["empty", "https", "localhost-port", "ip-port"],
)
def test_settings_with_valid_or_empty_site_url_load(value):
    result = django_setup(value)
    assert result.returncode == 0, result.stderr
