"""Observing nights of stage R4 (spec 6.4): one night per state of the night card.

All dates are fixed and in the past, so the page state never depends on the day the suite runs;
the only exception is ``NOT_FINAL`` which is built from the real "now" (a window still ahead).
Expected labels are written out here, never taken from the site code.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

BELGRADE = ZoneInfo("Europe/Belgrade")

# Saturday: sky row + final forecast (no_go, 85 % clouds) + the Moon note.
NIGHT_NO_GO = date(2026, 11, 28)
# Saturday: a final forecast "go"; Friday: "maybe". Their sky rows are absent (state missing).
NIGHT_GO = date(2026, 11, 14)
NIGHT_MAYBE = date(2026, 11, 13)
# Thursday: no forecast is kept (not an observing day). Saturday 11-21: kept, but not saved.
NIGHT_THURSDAY = date(2026, 11, 26)
NIGHT_UNSAVED = date(2026, 11, 21)
# A night nobody wrote about (the sky page shows no list of posts).
NIGHT_QUIET = date(2026, 11, 25)
# Before the first calculated night (2025-01-01).
NIGHT_OUT_OF_RANGE = date(2024, 12, 31)

# Window 18:00-21:00 Belgrade (CET) on 2026-11-28; last computed 17:40 Belgrade.
NO_GO_WINDOW = (
    datetime(2026, 11, 28, 17, 0, tzinfo=UTC),
    datetime(2026, 11, 28, 20, 0, tzinfo=UTC),
)
NO_GO_COMPUTED_AT = datetime(2026, 11, 28, 16, 40, tzinfo=UTC)

# state -> (slug, observed night); ``photos`` counts are set in the fixture.
SLUGS = {
    "no_go": "e2e-ocena-no-go",
    "go": "e2e-ocena-go",
    "maybe": "e2e-ocena-maybe",
    "not_final": "e2e-ocena-nije-konacna",
    "thursday": "e2e-ocena-cetvrtak",
    "unsaved": "e2e-ocena-nije-sacuvana",
    "out_of_range": "e2e-izvan-opsega",
}


@dataclass(frozen=True)
class NotFinalWindow:
    """A window that has not started yet: two hours ahead of the real now, on the whole minute."""

    night: date
    start: datetime
    end: datetime

    @property
    def start_label(self) -> str:
        return self.start.astimezone(BELGRADE).strftime("%H:%M")

    @property
    def end_label(self) -> str:
        return self.end.astimezone(BELGRADE).strftime("%H:%M")


def not_final_window() -> NotFinalWindow:
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    start = now + timedelta(hours=2)
    return NotFinalWindow(
        night=datetime.now(BELGRADE).date(), start=start, end=start + timedelta(hours=3)
    )
