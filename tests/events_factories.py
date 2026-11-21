"""Builders for events tests (data is created in tests, never from content/)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from django.core.files.base import ContentFile

from apps.events.models import Event
from tests.society_factories import image_bytes

BELGRADE = ZoneInfo("Europe/Belgrade")
NOW = datetime(2026, 11, 20, 12, 0, tzinfo=BELGRADE)

REFERENCE_UID = uuid.UUID("0b5f3c0e-6f0a-4d7e-9a53-2d4c8a1e7b10")
REFERENCE_SLUG = "predavanje-mars-2027-03-28"
REFERENCE_UPDATED_AT = datetime(2027, 3, 1, 10, 0, tzinfo=UTC)


def bg(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    """A wall-clock time in Belgrade as an aware datetime."""
    return datetime(year, month, day, hour, minute, tzinfo=BELGRADE)


def make_event(**kwargs: Any) -> Event:
    defaults: dict[str, Any] = {
        "title_sr": "Предавање",
        "title_en": "Lecture",
        "kind": "lecture",
        "status": "published",
        "starts_at": bg(2026, 11, 28, 19),
        "ends_at": bg(2026, 11, 28, 21),
    }
    return Event.objects.create(**{**defaults, **kwargs})


def reference_event_fields(**overrides: Any) -> dict[str, Any]:
    """The reference event of spec 6.3.4 (Sunday 2027-03-28, the day of the DST change)."""
    fields: dict[str, Any] = {
        "title_sr": "Предавање: Марс",
        "title_en": "Lecture: Mars",
        "slug": REFERENCE_SLUG,
        "kind": "lecture",
        "status": "published",
        "starts_at": bg(2027, 3, 28, 19),
        "ends_at": bg(2027, 3, 28, 21),
        "location_sr": "Опсерваторија, Калемегдан",
        "location_en": "Observatory, Kalemegdan",
        "summary_sr": "Јавно предавање",
        "summary_en": "Public lecture",
        "price_rsd": 200,
        "uid": REFERENCE_UID,
    }
    fields.update(overrides)
    return fields


def build_reference_event(**overrides: Any) -> Event:
    """Unsaved reference event (no database): `updated_at` is set explicitly."""
    return Event(**{"updated_at": REFERENCE_UPDATED_AT, **reference_event_fields(**overrides)})


def make_reference_event(**overrides: Any) -> Event:
    return Event.objects.create(**reference_event_fields(**overrides))


def attach_cover(obj: Any, size: tuple[int, int] = (10, 8)) -> str:
    """Save a real PNG as the cover of an event or post; returns the stored name."""
    obj.cover.save("cover.png", ContentFile(image_bytes("PNG", size)), save=True)
    return str(obj.cover.name)
