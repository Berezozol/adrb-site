from __future__ import annotations

import re
from datetime import date
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from apps.sky.tonight import SkyArgumentError, refresh_sky

_DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _parse_date(value: str) -> date:
    message = f"--from must be a date YYYY-MM-DD, got {value!r}"
    if _DATE_RE.fullmatch(value) is None:
        raise CommandError(message)
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise CommandError(message) from exc


class Command(BaseCommand):
    help = (
        "Calculate the sky over Belgrade (Skyfield, no network): the coming nights and missing "
        "past nights. Rows are never deleted."
    )

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--from",
            dest="from_date",
            metavar="YYYY-MM-DD",
            help="also fill in all missing past nights from this date (e.g. 2025-01-01)",
        )
        parser.add_argument(
            "--recompute",
            action="store_true",
            help="with --from: recalculate the past nights that already exist",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        raw = options["from_date"]
        from_date = _parse_date(raw) if raw is not None else None
        try:
            result = refresh_sky(timezone.now(), from_date, bool(options["recompute"]))
        except SkyArgumentError as exc:
            raise CommandError(str(exc)) from exc
        except Exception as exc:
            raise CommandError(f"sky: {type(exc).__name__}: {exc}") from exc
        nights = (result.last - result.first).days + 1
        self.stdout.write(
            f"sky: {nights} nights {result.first}..{result.last}, {result.created} new, "
            f"{result.updated} updated, {result.backfilled} backfilled"
        )
