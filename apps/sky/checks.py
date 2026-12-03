"""System checks of the sky app."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.checks import CheckMessage, Warning


def check_ephemeris_file(app_configs: Any = None, **kwargs: Any) -> list[CheckMessage]:
    """Warn (sky.W001) if the ephemeris file is missing; Skyfield is not imported here."""
    path = Path(str(settings.SKYFIELD_EPHEMERIS_PATH))
    if path.is_file():
        return []
    return [
        Warning(
            "Skyfield ephemeris file not found",
            hint=str(path),
            id="sky.W001",
        )
    ]
