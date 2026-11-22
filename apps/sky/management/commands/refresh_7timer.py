from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand

from apps.sky.models import ForecastSnapshot
from apps.sky.sources import SevenTimerClient

from ._refresh import run_refresh


class Command(BaseCommand):
    help = "Fetch the 7Timer ASTRO forecast and store it (makes a live request)."

    def handle(self, *args: Any, **options: Any) -> None:
        run_refresh(self, ForecastSnapshot.Source.SEVENTIMER, SevenTimerClient.from_settings)
