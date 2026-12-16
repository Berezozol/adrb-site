"""Report data sources that are stale, failing or missing: exit 0 and ``OK: N sources``, else 1.

Alerts go to stderr, one line each, so the ``scheduler`` log (supercronic) shows them and marks
the job as failed. Lines are log output and are not translated.
"""

from __future__ import annotations

import unicodedata
from datetime import UTC
from typing import Any

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.core.monitoring import MONITORED_SOURCES, SourceAlert, source_alerts

MAX_ERROR_CHARS = 200


def _quote(text: str) -> str:
    """First 200 characters, escaped so that the value stays on one line inside quotes.

    ``\\`` and ``"`` get a backslash, CRLF/LF/CR become ``\\n``, any other control or line
    separator character (Unicode Cc, Zl, Zp) becomes ``\\xNN`` (below 0x100) or ``\\uNNNN``.
    """
    text = text[:MAX_ERROR_CHARS].replace("\r\n", "\n")
    out: list[str] = []
    for char in text:
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char in "\n\r":
            out.append("\\n")
        elif unicodedata.category(char) in ("Cc", "Zl", "Zp"):
            code = ord(char)
            out.append(f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}")
        else:
            out.append(char)
    return "".join(out)


def format_alert(alert: SourceAlert) -> str:
    """One ``ALERT source=... reasons=...`` line."""
    last_success = (
        alert.last_success_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        if alert.last_success_at
        else "never"
    )
    return (
        f"ALERT source={alert.source} reasons={','.join(alert.reasons)} "
        f"consecutive_failures={alert.consecutive_failures} last_success_at={last_success} "
        f'last_error="{_quote(alert.last_error)}"'
    )


class Command(BaseCommand):
    help = "Exit 1 and print an ALERT line per data source that is stale, failing or missing."

    def handle(self, *args: Any, **options: Any) -> None:
        alerts = source_alerts(timezone.now())
        if not alerts:
            self.stdout.write(f"OK: {len(MONITORED_SOURCES)} sources")
            return
        for alert in alerts:
            self.stderr.write(format_alert(alert))
        raise SystemExit(1)
