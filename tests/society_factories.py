"""Builders and image helpers for society tests (data is created in tests, never from content/)."""

from __future__ import annotations

import io
from datetime import time
from typing import Any

from PIL import Image

from apps.society.models import (
    HistorySection,
    Meeting,
    OpeningHours,
    Person,
    PriceItem,
    Telescope,
)


def make_hours(**kwargs: Any) -> OpeningHours:
    defaults: dict[str, Any] = {
        "venue": "observatory",
        "weekdays": [5, 6],
        "opens_at": time(20, 0),
        "closes_at": time(22, 0),
        "season": "all",
    }
    return OpeningHours.objects.create(**{**defaults, **kwargs})


def make_price(**kwargs: Any) -> PriceItem:
    defaults: dict[str, Any] = {
        "category": "observatory",
        "name_sr": "Одрасли",
        "name_en": "Adults",
        "price_rsd": 100,
    }
    return PriceItem.objects.create(**{**defaults, **kwargs})


def make_person(**kwargs: Any) -> Person:
    defaults: dict[str, Any] = {"name_sr": "Основач", "name_en": "Founder", "role": "founder"}
    return Person.objects.create(**{**defaults, **kwargs})


def make_telescope(**kwargs: Any) -> Telescope:
    defaults: dict[str, Any] = {"name_sr": "Рефрактор", "name_en": "Refractor"}
    return Telescope.objects.create(**{**defaults, **kwargs})


def make_section(**kwargs: Any) -> HistorySection:
    defaults: dict[str, Any] = {"title_sr": "Почеци", "title_en": "Beginnings", "body_sr": "Текст"}
    return HistorySection.objects.create(**{**defaults, **kwargs})


def make_meeting(**kwargs: Any) -> Meeting:
    defaults: dict[str, Any] = {
        "name_sr": "Редован састанак",
        "name_en": "Regular meeting",
        "recurrence_sr": "сваког првог понедељка у месецу",
        "recurrence_en": "every first Monday of the month",
    }
    return Meeting.objects.create(**{**defaults, **kwargs})


def image_bytes(fmt: str = "PNG", size: tuple[int, int] = (10, 8)) -> bytes:
    """A real image of the given format generated in memory."""
    buffer = io.BytesIO()
    Image.new("RGB", size, (200, 30, 30)).save(buffer, format=fmt)
    return buffer.getvalue()
