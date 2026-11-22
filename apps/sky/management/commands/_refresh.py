"""Shared body of the refresh_* commands."""

from __future__ import annotations

from collections.abc import Callable

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.sky.services import ForecastClient, refresh_source


def run_refresh(
    command: BaseCommand, source: str, client_factory: Callable[[], ForecastClient]
) -> None:
    """Refresh one source; print one line on success, raise ``CommandError`` on any failure."""
    try:
        result = refresh_source(source, client_factory, timezone.now())
    except Exception as exc:
        raise CommandError(f"{source}: {type(exc).__name__}: {exc}") from exc
    issued = f"{result.issued_at:%Y-%m-%dT%H:%MZ}" if result.issued_at else "-"
    state = "new" if result.created else "confirmed"
    command.stdout.write(
        f"{source}: {result.point_count} points, issued {issued}, "
        f"snapshot {result.snapshot.pk} ({state})"
    )
