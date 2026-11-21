"""Visibility rules of events (single source for pages, calendars, sitemap and home page)."""

from __future__ import annotations

from datetime import datetime

from django.db.models import QuerySet

from .models import Event

__all__ = ["past_events", "upcoming_events", "visible_events"]


def visible_events() -> QuerySet[Event]:
    """Published and cancelled events (a cancelled event stays visible, marked as cancelled)."""
    return Event.objects.filter(status__in=[Event.Status.PUBLISHED, Event.Status.CANCELLED])


def upcoming_events(now: datetime) -> QuerySet[Event]:
    """Visible events that have not ended yet (including running ones), soonest first."""
    return visible_events().filter(ends_at__gt=now).order_by("starts_at", "pk")


def past_events(now: datetime) -> QuerySet[Event]:
    """Visible events that have ended, latest first."""
    return visible_events().filter(ends_at__lte=now).order_by("-starts_at", "-pk")
