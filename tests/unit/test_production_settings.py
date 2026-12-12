"""Production settings checks and the Mars API private-address flag (spec stage 9, AC-15, 17, 18).

`validate_production_settings` is a pure function, so the table runs without importing settings.
The flag is read from the environment when `base.py` is imported: that is checked in a child
process (the settings of the running test session must not be reloaded).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.validation import validate_production_settings

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
VALID: dict[str, Any] = {
    "debug": False,
    "site_url": "https://adrb.example",
    "allowed_hosts": ["adrb.example"],
    "csrf_trusted_origins": [],
}

# (id, overrides, names of the settings the message may name: at least one must appear)
INVALID = [
    ("site-url-empty", {"site_url": ""}, ["SITE_URL"]),
    ("site-url-http", {"site_url": "http://adrb.example"}, ["SITE_URL"]),
    ("allowed-hosts-star", {"allowed_hosts": ["*"]}, ["ALLOWED_HOSTS"]),
    ("allowed-hosts-leading-dot", {"allowed_hosts": [".adrb.example"]}, ["ALLOWED_HOSTS"]),
    (
        "allowed-hosts-star-among-others",
        {"allowed_hosts": ["adrb.example", "*"]},
        ["ALLOWED_HOSTS"],
    ),
    ("allowed-hosts-empty", {"allowed_hosts": []}, ["ALLOWED_HOSTS"]),
    (
        "site-host-not-allowed",
        {"site_url": "https://adrb.example", "allowed_hosts": ["other.example"]},
        ["ALLOWED_HOSTS", "SITE_URL"],
    ),
    (
        "csrf-origin-http",
        {"csrf_trusted_origins": ["http://adrb.example"]},
        ["CSRF_TRUSTED_ORIGINS"],
    ),
    (
        "csrf-origin-wildcard-subdomain",
        {"csrf_trusted_origins": ["https://*.adrb.example"]},
        ["CSRF_TRUSTED_ORIGINS"],
    ),
    ("csrf-origin-star", {"csrf_trusted_origins": ["*"]}, ["CSRF_TRUSTED_ORIGINS"]),
]


# --- AC-17: dangerous values are refused -------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "names"),
    [(o, n) for _, o, n in INVALID],
    ids=[i for i, _, _ in INVALID],
)
def test_validate_production_settings_dangerous_value_raises_naming_the_setting(overrides, names):
    with pytest.raises(ImproperlyConfigured) as caught:
        validate_production_settings(**{**VALID, **overrides})

    assert any(name in str(caught.value) for name in names), str(caught.value)


# --- AC-18: correct sets and debug mode --------------------------------------------------------


@pytest.mark.parametrize(
    "values",
    [
        VALID,
        {
            "debug": False,
            "site_url": "https://adrb.example:8443",
            "allowed_hosts": ["adrb.example", "localhost"],
            "csrf_trusted_origins": ["https://adrb.example:8443"],
        },
    ],
    ids=["plain", "port-and-localhost"],
)
def test_validate_production_settings_correct_set_returns_none(values):
    assert validate_production_settings(**values) is None


@pytest.mark.parametrize(
    "overrides",
    [o for _, o, _ in INVALID],
    ids=[i for i, _, _ in INVALID],
)
def test_validate_production_settings_debug_true_accepts_any_value(overrides):
    assert validate_production_settings(**{**VALID, **overrides, "debug": True}) is None


# --- AC-15: MARS_API_ALLOW_PRIVATE_ADDRESS -----------------------------------------------------


def _read(module: str, name: str, **env: str | None) -> str:
    """Import a settings module in a child process and print one attribute."""
    full = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    full.pop("MARS_API_ALLOW_PRIVATE_ADDRESS", None)
    for key, value in env.items():
        if value is None:
            full.pop(key, None)
        else:
            full[key] = value
    result = subprocess.run(  # noqa: S603 - fixed interpreter and arguments
        [sys.executable, "-c", f"import {module} as m; print(repr(m.{name}))"],
        env=full,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.mark.parametrize(
    ("value", "expected"),
    [("true", "True"), ("false", "False"), (None, "False")],
    ids=["true", "false", "unset"],
)
def test_mars_api_allow_private_address_env_value_gives_the_setting(value, expected):
    assert (
        _read(
            "config.settings.base",
            "MARS_API_ALLOW_PRIVATE_ADDRESS",
            MARS_API_ALLOW_PRIVATE_ADDRESS=value,
        )
        == expected
    )


def test_mars_api_allow_private_address_test_settings_force_false_whatever_the_environment():
    value = _read(
        "config.settings.test",
        "MARS_API_ALLOW_PRIVATE_ADDRESS",
        MARS_API_ALLOW_PRIVATE_ADDRESS="true",
    )
    assert value == "False"
