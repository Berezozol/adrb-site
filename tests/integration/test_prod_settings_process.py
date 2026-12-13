"""`config.settings.prod` in a child process (spec stage 9, AC-19, AC-20; AC-21 through them).

The environment is a copy of `os.environ` plus what the criteria list; `.env` is never read
(`DJANGO_READ_ENV_FILE=false`), so the result does not depend on the developer's local file.
"""

from __future__ import annotations

import os
import re
import secrets
import string
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
# Variables that would change the outcome if the container or the developer happens to set them.
CLEARED = (
    "SITE_URL",
    "DJANGO_ALLOWED_HOSTS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_SECURE_SSL_REDIRECT",
    "DJANGO_HSTS_SECONDS",
    "DJANGO_DEBUG",
)


def _secret_key() -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(64))


def _env(**extra: str) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if key not in CLEARED}
    env.update(
        DJANGO_READ_ENV_FILE="false",
        DJANGO_SECRET_KEY=_secret_key(),
        DJANGO_SETTINGS_MODULE="config.settings.prod",
    )
    assert "DATABASE_URL" in env, "DATABASE_URL must be set, as for the other tests"
    env.update(extra)
    return env


def _run(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed interpreter, arguments from this file
        [sys.executable, *args],
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=180,
    )


def test_prod_settings_empty_site_url_fails_naming_the_setting():
    result = _run(["-c", "import config.settings.prod"], _env(SITE_URL=""))

    assert result.returncode != 0
    assert "SITE_URL" in result.stderr


def test_prod_settings_long_secret_key_with_few_distinct_characters_fails_naming_the_setting():
    result = _run(
        ["-c", "import config.settings.prod"],
        _env(
            SITE_URL="https://adrb.example",
            DJANGO_ALLOWED_HOSTS="adrb.example",
            DJANGO_SECRET_KEY="ab" * 30,
        ),
    )

    assert result.returncode != 0
    assert "SECRET_KEY" in result.stderr


def test_prod_settings_correct_site_url_and_hosts_import_cleanly():
    result = _run(
        ["-c", "import config.settings.prod"],
        _env(SITE_URL="https://adrb.example", DJANGO_ALLOWED_HOSTS="adrb.example"),
    )

    assert result.returncode == 0, result.stderr


def test_prod_settings_wildcard_allowed_hosts_fail_naming_the_setting():
    result = _run(
        ["-c", "import config.settings.prod"],
        _env(SITE_URL="https://adrb.example", DJANGO_ALLOWED_HOSTS="*"),
    )

    assert result.returncode != 0
    assert "ALLOWED_HOSTS" in result.stderr


def test_check_deploy_with_correct_settings_leaves_only_the_hsts_warning():
    result = _run(
        ["manage.py", "check", "--deploy", "--settings", "config.settings.prod"],
        _env(SITE_URL="https://adrb.example", DJANGO_ALLOWED_HOSTS="adrb.example"),
    )

    assert result.returncode == 0, result.stderr
    ids = set(re.findall(r"\((\w+\.[A-Z]\d+)\)", result.stdout + result.stderr))
    assert ids == {"security.W004"}, result.stdout + result.stderr


def test_check_deploy_fail_level_warning_reports_exactly_the_hsts_warning():
    """Stage 9 AC-29: the new admin CSP settings must not add a deploy warning or error."""
    result = _run(
        [
            "manage.py",
            "check",
            "--deploy",
            "--settings",
            "config.settings.prod",
            "--fail-level",
            "WARNING",
        ],
        _env(SITE_URL="https://adrb.example", DJANGO_ALLOWED_HOSTS="adrb.example"),
    )

    output = result.stdout + result.stderr
    ids = re.findall(r"\((\w+\.[A-Z]\d+)\)", output)
    assert ids == ["security.W004"], output
    assert result.returncode != 0, "W004 is a warning, so --fail-level WARNING must fail on it"
