"""Checks of the production settings that must stop the process from starting."""

from __future__ import annotations

from collections.abc import Sequence
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


def validate_production_settings(
    *,
    debug: bool,
    site_url: str,
    allowed_hosts: Sequence[str],
    csrf_trusted_origins: Sequence[str],
) -> None:
    """Raise ``ImproperlyConfigured`` (naming the setting) for values unsafe in production."""
    if debug:
        return
    if not site_url.startswith("https://"):
        raise ImproperlyConfigured(
            f"SITE_URL must be an https:// origin in production; got {site_url!r}."
        )
    if not allowed_hosts:
        raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS (ALLOWED_HOSTS) must not be empty.")
    for host in allowed_hosts:
        if "*" in host or host.startswith("."):
            raise ImproperlyConfigured(
                f"ALLOWED_HOSTS must list exact host names, no wildcards; got {host!r}."
            )
    site_host = urlsplit(site_url).hostname or ""
    if site_host not in {host.lower() for host in allowed_hosts}:
        raise ImproperlyConfigured(
            f"The host of SITE_URL ({site_host!r}) must be in ALLOWED_HOSTS."
        )
    for origin in csrf_trusted_origins:
        if "*" in origin or not origin.startswith("https://"):
            raise ImproperlyConfigured(
                f"CSRF_TRUSTED_ORIGINS must be exact https:// origins; got {origin!r}."
            )
