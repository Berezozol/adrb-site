"""Alerts about stale or failing data sources (no external services: a command and an admin label).

``source_alerts`` is the single rule; ``check_sources`` prints it for the ``scheduler`` log and
``admin_environment`` shows it as a label in the admin header (``UNFOLD["ENVIRONMENT"]``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import ngettext

from .models import SourceStatus

# Strings on purpose: no imports from ``sky``/``mars`` (cycles). A test compares them with the
# names the refresh code really writes, so a renamed source cannot go unnoticed.
MONITORED_SOURCES: tuple[str, ...] = ("7timer", "open-meteo", "mars", "mars-images", "sky")

REASON_MISSING = "missing"
REASON_STALE = "stale"
REASON_FAILURES = "failures"


@dataclass(frozen=True)
class SourceAlert:
    """One data source that needs attention and why."""

    source: str
    reasons: tuple[str, ...]
    consecutive_failures: int
    last_success_at: datetime | None
    last_error: str


def row_reasons(row: SourceStatus, now: datetime) -> tuple[str, ...]:
    """Reasons (``stale``, ``failures``, in this order) why a status row needs attention."""
    reasons: list[str] = []
    if row.is_stale(now):
        reasons.append(REASON_STALE)
    if row.has_alert_failures:
        reasons.append(REASON_FAILURES)
    return tuple(reasons)


def source_alerts(now: datetime) -> list[SourceAlert]:
    """Alerts for ``MONITORED_SOURCES`` in their order; rows of other sources are ignored."""
    rows = {row.source: row for row in SourceStatus.objects.filter(source__in=MONITORED_SOURCES)}
    alerts: list[SourceAlert] = []
    for source in MONITORED_SOURCES:
        row = rows.get(source)
        if row is None:
            alerts.append(SourceAlert(source, (REASON_MISSING,), 0, None, ""))
            continue
        reasons = row_reasons(row, now)
        if reasons:
            alerts.append(
                SourceAlert(
                    source, reasons, row.consecutive_failures, row.last_success_at, row.last_error
                )
            )
    return alerts


def admin_environment(request: HttpRequest) -> list[str] | None:
    """Label for the admin header: ``[text, "danger"]``, or None when there is nothing to show."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.has_perm("core.view_sourcestatus"):
        return None
    count = len(source_alerts(timezone.now()))
    if not count:
        return None
    text = ngettext(
        "%(count)d data source needs attention",
        "%(count)d data sources need attention",
        count,
    ) % {"count": count}
    return [text, "danger"]
