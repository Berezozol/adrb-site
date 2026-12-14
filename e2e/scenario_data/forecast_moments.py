"""Frozen moments of the forecast scenarios (spec 2026-12-10, section 2, "Common conditions").

The observatory hours H are ``weekdays=[5, 6]`` (ISO: Friday and Saturday), 20:00 without an end;
``_seed_forecast`` in ``conftest.py`` creates them. The clock is frozen at these moments so the
nights shown, the observatory evenings and the "not yet" / "unavailable" lines are deterministic.
"""

from datetime import UTC, date, datetime

# Thursday 16:00 Belgrade: the nights are 10, 11 and 12 December (the 10th is a closed night).
T1 = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)
# Thursday 23:30 Belgrade: the evening is over, the nights are 11, 12 and 13 December.
T2 = datetime(2026, 12, 10, 22, 30, tzinfo=UTC)
# Monday 10:00 Belgrade: the nearest observatory evening is Friday 11 December.
T3 = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
# Friday 16:00 Belgrade: tonight is an observatory evening.
T4 = datetime(2026, 12, 11, 15, 0, tzinfo=UTC)

# The clock of every scenario that does not care which day it is (fresh/stale forecast, Mars
# photos, sky nights): the same as T1, so the whole suite shares one "today" (Thursday 10 December
# 2026, 16:00 Belgrade; tonight is the night of the 10th). Checked on 2026-12-14: the tests pass
# unchanged at 23:30 and 00:30 Sunday/Monday, 02:00 Monday and 13:00 Saturday Belgrade time.
DEFAULT_MOMENT = T1

THURSDAY = date(2026, 12, 10)
FRIDAY = date(2026, 12, 11)
SATURDAY = date(2026, 12, 12)
SUNDAY = date(2026, 12, 13)
