"""Pure rules of `apps.sky.night` (spec stage-6, 6.3; AC-12 .. AC-18).

Every row of the tables of 6.3.1 - 6.3.7 is one parametrized case. Nothing touches the database,
the network or Skyfield. Times are written as UTC instants; Belgrade is UTC+1 in December.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

import pytest

from apps.core.dates import BELGRADE
from apps.sky import night
from apps.sky.models import SkyTonight
from apps.sky.windows import Window

pytestmark = pytest.mark.unit


def utc(year, month, day, hour=0, minute=0, second=0) -> datetime:
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def local(year, month, day, hour=0, minute=0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=BELGRADE)


# --- constants of 6.3 ------------------------------------------------------------------------


def test_constants_have_the_values_of_the_specification():
    assert time(12, 0) == night.NIGHT_START
    assert night.NIGHT_ROLLOVER_HOUR == 6
    assert night.PLANETS == ("mercury", "venus", "mars", "jupiter", "saturn")
    assert night.PLANET_MIN_ALTITUDE == 10.0
    assert night.SUN_MAX_ALTITUDE == -6.0
    assert timedelta(minutes=1) == night.SAMPLE_STEP
    assert night.MOON_MIN_OVERLAP_MINUTES == 30
    assert night.MOON_BRIGHT_MIN == 50
    assert night.COMPASS_POINTS == ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    assert date(2025, 1, 1) == night.SKY_FIRST_NIGHT
    assert date(2050, 12, 30) == night.SKY_LAST_NIGHT


# --- AC-12 / 6.3.1: the night -----------------------------------------------------------------

NIGHT_WINDOWS = [
    (date(2026, 12, 4), utc(2026, 12, 4, 11), utc(2026, 12, 5, 11), 24),
    (date(2026, 7, 17), utc(2026, 7, 17, 10), utc(2026, 7, 18, 10), 24),
    (date(2026, 3, 28), utc(2026, 3, 28, 11), utc(2026, 3, 29, 10), 23),
    (date(2026, 10, 24), utc(2026, 10, 24, 10), utc(2026, 10, 25, 11), 25),
]


@pytest.mark.parametrize(
    ("day", "start", "end", "hours"),
    NIGHT_WINDOWS,
    ids=["winter", "summer", "spring-forward-23h", "fall-back-25h"],
)
def test_night_window_day_returns_noon_to_noon_in_belgrade_as_utc(day, start, end, hours):
    window = night.night_window(day)
    assert isinstance(window, Window)
    assert (window.start, window.end) == (start, end)
    assert window.start.utcoffset() == timedelta(0)
    assert window.end.utcoffset() == timedelta(0)
    assert window.end - window.start == timedelta(hours=hours)


NIGHT_DATES = [
    (utc(2026, 12, 5, 4, 59), date(2026, 12, 4)),
    (utc(2026, 12, 5, 5, 0), date(2026, 12, 5)),
    (utc(2026, 12, 4, 22, 30), date(2026, 12, 4)),
    (utc(2026, 12, 4, 23, 30), date(2026, 12, 4)),
    (utc(2026, 7, 18, 3, 59), date(2026, 7, 17)),
    (utc(2026, 7, 18, 4, 0), date(2026, 7, 18)),
    (utc(2026, 3, 29, 3, 59), date(2026, 3, 28)),
    (utc(2026, 3, 29, 4, 0), date(2026, 3, 29)),
]


@pytest.mark.parametrize(
    ("now", "expected"),
    NIGHT_DATES,
    ids=[
        "05:59-CET-still-yesterday",
        "06:00-CET-rolls-over",
        "23:30-CET",
        "00:30-CET-next-day",
        "05:59-CEST",
        "06:00-CEST",
        "dst-day-05:59",
        "dst-day-06:00",
    ],
)
def test_night_date_now_returns_the_night_that_is_tonight_with_rollover_at_six(now, expected):
    assert night.night_date(now) == expected


# --- AC-13 / 6.3.2: rounding and labels -------------------------------------------------------

ROUNDING = [
    (utc(2026, 12, 4, 15, 58, 29), "16:58"),
    (utc(2026, 12, 4, 15, 58, 30), "16:59"),
    (utc(2026, 12, 4, 22, 59, 30), "00:00"),
    (utc(2026, 7, 17, 19, 4, 59), "21:05"),
]


@pytest.mark.parametrize(
    ("moment", "label"),
    ROUNDING,
    ids=["29s-down", "30s-up", "past-midnight", "summer-cest"],
)
def test_round_to_minute_moment_returns_nearest_minute_half_up_shown_in_belgrade(moment, label):
    rounded = night.round_to_minute(moment)
    assert rounded.second == 0
    assert rounded.microsecond == 0
    assert rounded.astimezone(BELGRADE).strftime("%H:%M") == label


def test_round_to_minute_whole_minute_is_unchanged():
    moment = utc(2026, 12, 4, 15, 58)
    assert night.round_to_minute(moment) == moment


def test_round_to_minute_microseconds_count_towards_the_half_minute():
    assert night.round_to_minute(utc(2026, 12, 4, 15, 58, 29) + timedelta(microseconds=999999)) == (
        utc(2026, 12, 4, 15, 58)
    )


# --- AC-14 / 6.3.3: phase and illumination ----------------------------------------------------

PHASES = [
    ("full_moon", 178.0, "full_moon"),
    ("new_moon", 359.5, "new_moon"),
    ("first_quarter", 91.0, "first_quarter"),
    ("last_quarter", 268.0, "last_quarter"),
    (None, 0.0, "waxing_crescent"),
    (None, 89.99, "waxing_crescent"),
    (None, 90.0, "waxing_gibbous"),
    (None, 179.99, "waxing_gibbous"),
    (None, 180.0, "waning_gibbous"),
    (None, 270.0, "waning_crescent"),
    (None, 359.99, "waning_crescent"),
]


@pytest.mark.parametrize(
    ("principal", "elongation", "expected"),
    PHASES,
    ids=[f"{p or 'none'}-{e}" for p, e, _ in PHASES],
)
def test_phase_name_principal_or_elongation_returns_phase_code(principal, elongation, expected):
    assert night.phase_name(principal, elongation) == expected


def test_phase_name_covers_the_gap_between_270_and_360_as_waning_crescent():
    assert night.phase_name(None, 269.99) == "waning_gibbous"
    assert night.phase_name(None, 270.0) == "waning_crescent"


ILLUMINATION = [
    (0.004, 0),
    (0.49494, 49),
    (0.495, 50),
    (0.99499, 99),
    (0.995, 100),
    (1.0, 100),
    (0.0, 0),
    (0.5, 50),
]


@pytest.mark.parametrize(("fraction", "percent"), ILLUMINATION)
def test_illumination_percent_fraction_returns_rounded_integer_half_up(fraction, percent):
    result = night.illumination_percent(fraction)
    assert result == percent
    assert isinstance(result, int)


# --- AC-15 / 6.3.4: visibility of planets -----------------------------------------------------

T0 = utc(2026, 12, 4, 16, 30)  # a "civil dusk"; the samples are one minute apart


def _samples(altitudes: list[float]) -> list[datetime]:
    return [T0 + night.SAMPLE_STEP * k for k in range(len(altitudes))]


def _as_k_ranges(intervals, times) -> list[tuple[int, int]]:
    """Intervals as (first sample, last sample) indexes, whatever shape the function returns."""
    out = []
    for first, last in intervals:
        if isinstance(first, datetime):
            out.append((times.index(first), times.index(last)))
        else:
            out.append((int(first), int(last)))
    return out


VISIBILITY = [
    ([12, 11, 10.0, 9.99, 5], [(0, 2)], (0, 2)),
    ([9.99, 9.99, 9.0], [], None),
    ([5, 10, 15, 10, 5], [(1, 3)], (1, 3)),
    ([10, 12, 9, 9, 11, 11, 11], [(0, 1), (4, 6)], (4, 6)),
    ([11, 11, 9, 11, 11], [(0, 1), (3, 4)], (0, 1)),
    ([10, 10, 10], [(0, 2)], (0, 2)),
    ([], [], None),
]
VISIBILITY_IDS = [
    "row1",
    "row2-never",
    "row3-peak",
    "row4-longest",
    "row5-tie-early",
    "row6",
    "row7",
]


@pytest.mark.parametrize(("altitudes", "series", "chosen"), VISIBILITY, ids=VISIBILITY_IDS)
def test_visibility_intervals_altitudes_returns_runs_at_or_above_ten_degrees(
    altitudes, series, chosen
):
    times = _samples(altitudes)
    intervals = night.visibility_intervals(times, altitudes)
    assert _as_k_ranges(list(intervals), times) == series


@pytest.mark.parametrize(("altitudes", "series", "chosen"), VISIBILITY, ids=VISIBILITY_IDS)
def test_choose_interval_runs_returns_the_longest_and_the_earliest_on_a_tie(
    altitudes, series, chosen
):
    times = _samples(altitudes)
    intervals = list(night.visibility_intervals(times, altitudes))
    picked = night.choose_interval(intervals)
    if chosen is None:
        assert picked is None
    else:
        assert _as_k_ranges([picked], times) == [chosen]


def test_visibility_intervals_threshold_is_a_parameter_with_default_ten():
    altitudes = [12, 11, 10.0, 9.99, 5]
    times = _samples(altitudes)
    assert _as_k_ranges(night.visibility_intervals(times, altitudes, min_altitude=11.0), times) == [
        (0, 1)
    ]
    assert _as_k_ranges(night.visibility_intervals(times, altitudes, min_altitude=5.0), times) == [
        (0, 4)
    ]


PERIODS = [
    (local(2026, 12, 4, 17, 30), "evening"),
    (local(2026, 12, 4, 23, 59), "evening"),
    (local(2026, 12, 5, 0, 0), "morning"),
    (local(2026, 12, 5, 4, 10), "morning"),
]


@pytest.mark.parametrize(
    ("visible_from", "expected"),
    PERIODS,
    ids=["17:30", "23:59", "00:00-next-day", "04:10-next-day"],
)
def test_planet_period_visible_from_returns_evening_or_morning_by_local_date(
    visible_from, expected
):
    assert night.planet_period(visible_from, date(2026, 12, 4)) == expected


def test_planet_period_accepts_utc_instants_and_uses_the_belgrade_date():
    # 23:30Z on 4 December is 00:30 on 5 December in Belgrade: the morning part of the night
    assert night.planet_period(utc(2026, 12, 4, 23, 30), date(2026, 12, 4)) == "morning"
    assert night.planet_period(utc(2026, 12, 4, 22, 30), date(2026, 12, 4)) == "evening"


# --- AC-16 / 6.3.5: compass points ------------------------------------------------------------

COMPASS = [
    (0.0, "N"),
    (22.49, "N"),
    (22.5, "NE"),
    (67.49, "NE"),
    (67.5, "E"),
    (112.5, "SE"),
    (157.49, "SE"),
    (180.0, "S"),
    (202.5, "SW"),
    (247.49, "SW"),
    (247.5, "W"),
    (337.49, "NW"),
    (337.5, "N"),
    (359.99, "N"),
]


@pytest.mark.parametrize(("azimuth", "point"), COMPASS, ids=[str(a) for a, _ in COMPASS])
def test_compass_point_azimuth_returns_one_of_eight_points(azimuth, point):
    assert night.compass_point(azimuth) == point


def test_compass_point_cardinal_directions_are_the_centres_of_their_sectors():
    centres = {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}
    assert {az: night.compass_point(float(az)) for az in centres} == centres


# --- AC-17 / 6.3.6: the Moon above the horizon and the note in the forecast --------------------

NIGHT_D = date(2026, 12, 4)
NIGHT = night.night_window(NIGHT_D)  # 2026-12-04 11:00Z .. 2026-12-05 11:00Z
OBSERVING = Window(start=utc(2026, 12, 4, 19), end=utc(2026, 12, 4, 22))


def at(hhmm: str, next_day: bool = False) -> datetime:
    hour, minute = (int(part) for part in hhmm.split(":"))
    return utc(2026, 12, 5 if next_day else 4, hour, minute)


def w(start: datetime, end: datetime) -> Window:
    return Window(start=start, end=end)


UP_INTERVALS = [
    (False, at("18:00"), None, [w(at("18:00"), NIGHT.end)]),
    (True, None, at("02:00", True), [w(NIGHT.start, at("02:00", True))]),
    (
        True,
        at("23:00"),
        at("13:30"),
        [w(NIGHT.start, at("13:30")), w(at("23:00"), NIGHT.end)],
    ),
    (False, at("14:00"), at("02:00", True), [w(at("14:00"), at("02:00", True))]),
    (False, None, None, []),
    (True, None, None, [w(NIGHT.start, NIGHT.end)]),
    (False, None, at("13:00"), []),
]
UP_IDS = [
    "rises-and-stays",
    "up-at-start-sets",
    "sets-and-rises-again",
    "rises-and-sets",
    "never-up",
    "up-all-night",
    "set-while-down-skipped",
]


@pytest.mark.parametrize(("up_at_start", "rise", "set_", "expected"), UP_INTERVALS, ids=UP_IDS)
def test_moon_up_intervals_state_and_events_return_intervals_within_the_night(
    up_at_start, rise, set_, expected
):
    assert night.moon_up_intervals(NIGHT, up_at_start, rise, set_) == tuple(expected)


def test_moon_up_intervals_returns_a_tuple_of_windows():
    result = night.moon_up_intervals(NIGHT, True, None, None)
    assert isinstance(result, tuple)
    assert all(isinstance(item, Window) for item in result)


def test_moon_up_intervals_rise_while_already_up_is_skipped():
    assert night.moon_up_intervals(NIGHT, True, at("15:00"), None) == (w(NIGHT.start, NIGHT.end),)


def test_overlap_minutes_intervals_returns_whole_minutes_of_the_intersection():
    intervals = (w(at("18:00"), at("19:10")), w(at("21:40"), at("23:00")))
    assert night.overlap_minutes(OBSERVING, intervals) == 30
    assert night.overlap_minutes(OBSERVING, ()) == 0
    assert night.overlap_minutes(OBSERVING, (w(at("22:00"), at("23:00")),)) == 0  # touches only
    assert night.overlap_minutes(OBSERVING, (w(at("19:00"), at("19:00")),)) == 0


def _moon_row(rise, set_, up_at_start, illumination) -> SkyTonight:
    """An unsaved row: moon_note reads only the Moon fields of the night."""
    return SkyTonight(
        date=NIGHT_D,
        moonrise=rise,
        moonset=set_,
        moon_up_at_start=up_at_start,
        moon_illumination=illumination,
    )


END = NIGHT.end
MOON_NOTES = [
    (_moon_row(at("18:00"), at("23:00"), False, 90), 180, "moon_bright", 90),
    (_moon_row(at("18:00"), at("23:00"), False, 50), 180, "moon_bright", 50),
    (_moon_row(at("18:00"), at("23:00"), False, 49), 180, "moon_up", 49),
    (_moon_row(at("21:30"), None, False, 90), 30, "moon_bright", 90),
    (_moon_row(at("21:31"), None, False, 90), 29, "moon_absent", None),
    (_moon_row(None, utc(2026, 12, 4, 19, 30), True, 90), 30, "moon_bright", 90),
    (_moon_row(None, utc(2026, 12, 4, 19, 29, 59), True, 90), 29, "moon_absent", None),
    (_moon_row(at("21:40"), utc(2026, 12, 4, 19, 10), True, 80), 30, "moon_bright", 80),
    (_moon_row(None, None, False, 100), 0, "moon_absent", None),
]
NOTE_IDS = [
    "180min-90",
    "180min-50-bright-boundary",
    "180min-49-up",
    "30min-boundary",
    "29min",
    "starts-up-30min",
    "1799s-is-29-minutes",
    "two-intervals-10+20",
    "never-up",
]


@pytest.mark.parametrize(("row", "overlap", "code", "illumination"), MOON_NOTES, ids=NOTE_IDS)
def test_moon_note_moon_row_returns_code_by_overlap_and_illumination(
    row, overlap, code, illumination
):
    intervals = night.moon_up_intervals(
        night.night_window(NIGHT_D), row.moon_up_at_start, row.moonrise, row.moonset
    )
    assert night.overlap_minutes(OBSERVING, intervals) == overlap
    note = night.moon_note(OBSERVING, row)
    assert note is not None
    assert note.code == code
    if illumination is not None:
        assert note.illumination == illumination


def test_moon_note_without_a_night_returns_none():
    assert night.moon_note(OBSERVING, None) is None


def test_moon_note_codes_are_the_published_ones():
    codes = {
        night.moon_note(OBSERVING, _moon_row(at("18:00"), at("23:00"), False, 80)).code,
        night.moon_note(OBSERVING, _moon_row(at("18:00"), at("23:00"), False, 10)).code,
        night.moon_note(OBSERVING, _moon_row(None, None, False, 80)).code,
    }
    assert codes == {"moon_bright", "moon_up", "moon_absent"}


# --- AC-18 / 6.3.7: the date parameter --------------------------------------------------------

DEFAULT = date(2026, 12, 4)
MIN_DATE = date(2025, 1, 1)
MAX_DATE = date(2027, 2, 2)  # the default night + 60
PARSE = [
    (None, DEFAULT, False),
    ("", DEFAULT, False),
    ("2026-12-10", date(2026, 12, 10), False),
    ("2026-12-04", DEFAULT, False),
    ("2027-02-02", MAX_DATE, False),
    ("2027-02-03", DEFAULT, True),
    ("2026-12-03", date(2026, 12, 3), False),
    ("2025-01-01", MIN_DATE, False),
    ("2024-12-31", DEFAULT, True),
    ("2026-2-10", DEFAULT, True),
    ("2026-02-30", DEFAULT, True),
    ("abc", DEFAULT, True),
    (" 2026-12-10", DEFAULT, True),
    ("2026-12-10 ", DEFAULT, True),
    ("2026-12-10\n", DEFAULT, True),
    ("2026-12-10T00", DEFAULT, True),
    ("２０２６-12-10", DEFAULT, True),
    ("2026-12-10" * 100, DEFAULT, True),
    ("x" * 1000, DEFAULT, True),
    ("<script>alert(1)</script>", DEFAULT, True),
]
PARSE_IDS = [
    "none",
    "empty",
    "future",
    "today",
    "max",
    "over-max",
    "past",
    "min",
    "under-min",
    "no-zero-padding",
    "feb-30",
    "letters",
    "leading-space",
    "trailing-space",
    "trailing-newline",
    "datetime",
    "fullwidth-digits",
    "repeated-date",
    "1000-chars",
    "script",
]


@pytest.mark.parametrize(("raw", "expected", "invalid"), PARSE, ids=PARSE_IDS)
def test_parse_night_date_raw_value_returns_date_and_invalid_flag(raw, expected, invalid):
    assert night.parse_night_date(raw, DEFAULT, MIN_DATE, MAX_DATE) == (expected, invalid)


def test_parse_night_date_range_follows_the_arguments_not_the_clock():
    assert night.parse_night_date("2026-12-10", DEFAULT, MIN_DATE, date(2026, 12, 9)) == (
        DEFAULT,
        True,
    )
    assert night.parse_night_date("2026-12-09", DEFAULT, MIN_DATE, date(2026, 12, 9)) == (
        date(2026, 12, 9),
        False,
    )
