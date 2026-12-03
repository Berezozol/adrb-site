"""Sky calculations against published tables (spec stage-6, 6.4; AC-1, AC-2, AC-4 .. AC-11).

The references are `tests/fixtures/sky/references.json` (format 6.4.3, written by `data-engineer`
from JPL Horizons answers). Tolerances: time 60 s, altitude and azimuth 1.0 degree
(azimuth along the shortest arc), illumination 1 percentage point. No test touches the network:
the ephemeris is the excerpt in `apps/sky/data/`.

If the references file is absent, the dependent tests are skipped with that reason.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings

from apps.sky.astronomy import (
    EphemerisUnavailable,
    Observer,
    altaz,
    compute_night,
    load_ephemeris,
    moon_elongation,
    moon_events,
    moon_illumination,
    moon_phase_events,
    planet_transit,
    sun_events,
    timescale,
)
from apps.sky.night import PLANETS, night_window

pytestmark = pytest.mark.unit

REFERENCES_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "sky" / "references.json"
TIME_TOLERANCE = timedelta(seconds=60)
ANGLE_TOLERANCE = 1.0
ILLUMINATION_TOLERANCE = 1.0
OBSERVER = Observer(latitude=44.8233, longitude=20.4503)

EVENING = ("sunset", "civil_dusk", "nautical_dusk", "astronomical_dusk")
MORNING = ("astronomical_dawn", "nautical_dawn", "civil_dawn", "sunrise")
SUN_KINDS = EVENING + MORNING
MOON_KINDS = ("moonrise", "moonset", "moon_transit")
FIRST_TWILIGHT = ("civil_dusk", "nautical_dusk", "astronomical_dusk")
SECOND_TWILIGHT = ("astronomical_dawn", "nautical_dawn", "civil_dawn")
PHASE_KINDS = ("new_moon", "first_quarter", "full_moon", "last_quarter")


def parse_utc(text: str) -> datetime:
    """'2026-03-20T16:58Z' (also with seconds or an explicit offset) -> aware UTC datetime."""
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


def _load_references() -> dict[str, Any] | None:
    if not REFERENCES_PATH.exists():
        return None
    return json.loads(REFERENCES_PATH.read_text(encoding="utf-8"))


REFS = _load_references()
WAITING = pytest.mark.skip(reason="tests/fixtures/sky/references.json is not written yet")


def ref_params(section: str, kinds: tuple[str, ...] | None = None, key: str = "kind") -> list:
    """pytest params for the entries of one section of the references (a skip if there is none)."""
    if REFS is None:
        return [pytest.param(None, marks=WAITING, id="no-references")]
    entries = [e for e in REFS.get(section, []) if kinds is None or e.get(key) in kinds]
    if not entries:
        return [
            pytest.param(
                None,
                marks=pytest.mark.xfail(
                    reason=f"references.json has no '{section}' entries for this test", strict=False
                ),
                id=f"no-{section}",
            )
        ]
    return [pytest.param(e, id=_entry_id(e)) for e in entries]


def _entry_id(entry: dict[str, Any]) -> str:
    parts = [
        str(entry.get(name)) for name in ("night", "kind", "body") if entry.get(name) is not None
    ]
    when = entry.get("utc") or (entry.get("interval") or [""])[0]
    return "-".join([*parts, str(when)]) or "entry"


def observer_of_references() -> Observer:
    if REFS is None:
        return OBSERVER
    site = REFS["observer"]
    return Observer(latitude=site["latitude"], longitude=site["longitude"])


def assert_close_in_time(actual: datetime, expected: datetime, what: str) -> None:
    delta = abs(actual - expected)
    assert delta <= TIME_TOLERANCE, f"{what}: {actual:%Y-%m-%d %H:%M:%S}Z vs {expected:%H:%M:%S}Z"


def arc(a: float, b: float) -> float:
    """The shortest angular distance between two azimuths."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


@pytest.fixture(autouse=True)
def _fresh_ephemeris_cache():
    load_ephemeris.cache_clear()
    yield
    load_ephemeris.cache_clear()


# --- AC-42: the references are complete (an empty section must not look like a pass) -------------

MIN_ENTRIES = {
    "events": 40 + 24,  # 8 Sun events of R1-R5 and rise/set/transit of the Moon on R1-R8
    "absent": 2,  # a day without a moonrise and a day without a moonset (R8)
    "moon_phases": 48,  # 4 principal phases, about 12.4 lunations in 2026: at least 48 events
    "moon_illumination": 8,  # R1-R8
    "positions": 15,  # 5 planets in 3 moments
    "transits": 5,  # one per planet
}


@pytest.mark.parametrize("section", list(MIN_ENTRIES))
def test_references_section_has_the_minimum_number_of_entries(section):
    if REFS is None:
        pytest.fail("tests/fixtures/sky/references.json is missing")
    assert len(REFS.get(section, [])) >= MIN_ENTRIES[section], (
        f"'{section}' has {len(REFS.get(section, []))} entries, expected at least "
        f"{MIN_ENTRIES[section]} (AC-42, 6.4.3-6.4.4)"
    )


def test_references_cover_all_eight_sun_events_for_the_five_reference_nights():
    if REFS is None:
        pytest.fail("tests/fixtures/sky/references.json is missing")
    sun = [e for e in REFS.get("events", []) if e["kind"] in SUN_KINDS]
    assert {e["kind"] for e in sun} == set(SUN_KINDS)
    assert len(sun) >= 40


# --- AC-1: the ephemeris is a local file, no network --------------------------------------------


@pytest.mark.usefixtures("no_network")
def test_load_ephemeris_without_network_opens_the_configured_file():
    ephemeris = load_ephemeris()
    path = getattr(ephemeris, "path", None)
    if path is not None:
        assert Path(str(path)) == Path(settings.SKYFIELD_EPHEMERIS_PATH)
    for name in (
        "sun",
        "moon",
        "earth",
        "mercury",
        "venus",
        "mars barycenter",
        "jupiter barycenter",
        "saturn barycenter",
    ):
        assert ephemeris[name] is not None


@pytest.mark.usefixtures("no_network")
def test_load_ephemeris_opens_the_file_of_the_setting_and_no_other(settings, tmp_path, monkeypatch):
    import builtins
    import shutil

    copy = tmp_path / "copy-of-the-excerpt.bsp"
    shutil.copyfile(settings.SKYFIELD_EPHEMERIS_PATH, copy)
    original = str(Path(settings.SKYFIELD_EPHEMERIS_PATH).resolve())
    settings.SKYFIELD_EPHEMERIS_PATH = str(copy)
    opened: list[str] = []
    real_open = builtins.open

    def spy(file, *args, **kwargs):
        opened.append(str(file))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", spy)
    load_ephemeris()
    monkeypatch.undo()
    assert any(Path(name) == copy for name in opened), opened
    assert original not in {str(Path(name).resolve()) for name in opened if name}


@pytest.mark.usefixtures("no_network")
def test_load_ephemeris_is_cached_for_the_process():
    assert load_ephemeris() is load_ephemeris()


@pytest.mark.usefixtures("no_network")
def test_timescale_without_network_uses_the_builtin_tables():
    scale = timescale()
    moment = scale.utc(2026, 12, 4, 15, 0, 0)
    assert moment.utc_datetime() == datetime(2026, 12, 4, 15, 0, tzinfo=UTC)
    assert 60 < moment.delta_t < 80  # TT - UT1 in seconds around 2026


def test_ephemeris_file_matches_the_sha256_in_its_readme():
    path = Path(settings.SKYFIELD_EPHEMERIS_PATH)
    assert path.name == "de440s-excerpt.bsp"
    readme = (path.parent / "README.md").read_text(encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest in set(re.findall(r"\b[0-9a-f]{64}\b", readme.lower()))


# --- AC-2: no file / out of coverage -------------------------------------------------------------


def test_load_ephemeris_missing_file_raises_with_the_path_in_the_message(settings, tmp_path):
    missing = tmp_path / "no-such-file.bsp"
    settings.SKYFIELD_EPHEMERIS_PATH = str(missing)
    with pytest.raises(EphemerisUnavailable) as caught:
        load_ephemeris()
    assert str(missing) in str(caught.value)


def test_load_ephemeris_unreadable_file_raises_ephemeris_unavailable(settings, tmp_path):
    broken = tmp_path / "broken.bsp"
    broken.write_bytes(b"this is not a SPICE kernel")
    settings.SKYFIELD_EPHEMERIS_PATH = str(broken)
    with pytest.raises(EphemerisUnavailable):
        load_ephemeris()


OUT_OF_COVERAGE = [
    datetime(2024, 12, 31, 12, tzinfo=UTC),
    datetime(2051, 1, 1, 12, tzinfo=UTC),
]


@pytest.mark.parametrize("moment", OUT_OF_COVERAGE, ids=["before-2025", "after-2050"])
@pytest.mark.parametrize(
    "call",
    [
        lambda m: moon_illumination(m),
        lambda m: moon_elongation(m),
        lambda m: altaz(OBSERVER, "venus", [m]),
        lambda m: sun_events(OBSERVER, m, m + timedelta(days=1)),
    ],
    ids=["moon_illumination", "moon_elongation", "altaz", "sun_events"],
)
def test_calculation_outside_the_excerpt_raises_ephemeris_unavailable(moment, call):
    with pytest.raises(EphemerisUnavailable):
        call(moment)


def test_calculation_inside_the_excerpt_edges_works():
    assert 0.0 <= moon_illumination(datetime(2025, 1, 2, 0, 0, tzinfo=UTC)) <= 100.0
    assert 0.0 <= moon_illumination(datetime(2050, 12, 30, 12, 0, tzinfo=UTC)) <= 100.0


# --- AC-4 / AC-5: the Sun against Horizons ------------------------------------------------------


def _sun_event(entry: dict[str, Any]) -> datetime:
    start, end = (parse_utc(t) for t in entry["interval"])
    found = [e for e in sun_events(observer_of_references(), start, end) if e.kind == entry["kind"]]
    assert len(found) == 1, f"{entry['kind']}: expected one event in the interval, got {len(found)}"
    return found[0].time


@pytest.mark.parametrize("entry", ref_params("events", ("sunrise", "sunset")))
def test_sun_events_sunrise_and_sunset_match_horizons(entry):
    assert_close_in_time(_sun_event(entry), parse_utc(entry["utc"]), entry["kind"])


@pytest.mark.parametrize("entry", ref_params("events", FIRST_TWILIGHT + SECOND_TWILIGHT))
def test_sun_events_twilights_match_horizons(entry):
    assert_close_in_time(_sun_event(entry), parse_utc(entry["utc"]), entry["kind"])


def test_sun_events_returns_aware_utc_times_without_seconds_fraction_rounding_surprises():
    events = sun_events(
        OBSERVER, datetime(2026, 12, 4, tzinfo=UTC), datetime(2026, 12, 5, tzinfo=UTC)
    )
    assert {e.kind for e in events} == set(SUN_KINDS)
    assert all(e.time.tzinfo is not None and e.time.utcoffset() == timedelta(0) for e in events)


# --- AC-6: the Moon against Horizons ------------------------------------------------------------


@pytest.mark.parametrize("entry", ref_params("events", MOON_KINDS))
def test_moon_events_rise_set_and_transit_match_horizons(entry):
    start, end = (parse_utc(t) for t in entry["interval"])
    found = [
        e for e in moon_events(observer_of_references(), start, end) if e.kind == entry["kind"]
    ]
    assert len(found) == 1, f"{entry['kind']}: expected one event, got {len(found)}"
    assert_close_in_time(found[0].time, parse_utc(entry["utc"]), entry["kind"])


@pytest.mark.parametrize("entry", ref_params("absent", MOON_KINDS))
def test_moon_events_interval_without_an_event_of_the_kind_has_none(entry):
    start, end = (parse_utc(t) for t in entry["interval"])
    found = [
        e for e in moon_events(observer_of_references(), start, end) if e.kind == entry["kind"]
    ]
    assert found == []


# --- AC-7: phases of the Moon --------------------------------------------------------------------


@pytest.mark.parametrize("kind", PHASE_KINDS)
def test_moon_phase_events_2026_match_horizons_for_each_kind(kind):
    if REFS is None:
        pytest.skip("tests/fixtures/sky/references.json is not written yet")
    expected = sorted(parse_utc(e["utc"]) for e in REFS["moon_phases"] if e["kind"] == kind)
    assert expected, f"no {kind} in the references"
    found = sorted(
        e.time
        for e in moon_phase_events(
            datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC)
        )
        if e.kind == kind
    )
    assert len(found) == len(expected)
    for got, want in zip(found, expected, strict=True):
        assert_close_in_time(got, want, kind)


def test_moon_phase_events_2026_count_equals_the_references():
    if REFS is None:
        pytest.skip("tests/fixtures/sky/references.json is not written yet")
    found = moon_phase_events(datetime(2026, 1, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))
    assert {e.kind for e in found} == set(PHASE_KINDS)
    assert len(found) == len(REFS["moon_phases"])
    assert [e.time for e in found] == sorted(e.time for e in found)


# --- AC-8: illumination --------------------------------------------------------------------------


@pytest.mark.parametrize("entry", ref_params("moon_illumination", key="percent"))
def test_moon_illumination_matches_horizons_within_one_percentage_point(entry):
    value = moon_illumination(parse_utc(entry["utc"]))
    assert abs(value - entry["percent"]) <= ILLUMINATION_TOLERANCE


def test_moon_illumination_is_consistent_with_the_phase_events_and_the_elongation():
    events = moon_phase_events(datetime(2026, 12, 1, tzinfo=UTC), datetime(2027, 1, 1, tzinfo=UTC))
    by_kind = {e.kind: e.time for e in events}
    assert moon_illumination(by_kind["full_moon"]) > 99.0
    assert moon_illumination(by_kind["new_moon"]) < 1.0
    assert 49.0 < moon_illumination(by_kind["first_quarter"]) < 51.0
    assert arc(moon_elongation(by_kind["full_moon"]), 180.0) < 0.5
    assert arc(moon_elongation(by_kind["new_moon"]), 0.0) < 0.5
    assert arc(moon_elongation(by_kind["first_quarter"]), 90.0) < 0.5
    assert arc(moon_elongation(by_kind["last_quarter"]), 270.0) < 0.5


# --- AC-9: planets against Horizons --------------------------------------------------------------


@pytest.mark.parametrize("entry", ref_params("positions", key="body"))
def test_altaz_planet_position_matches_horizons_without_refraction(entry):
    ((altitude, azimuth),) = altaz(
        observer_of_references(), entry["body"], [parse_utc(entry["utc"])]
    )
    assert abs(altitude - entry["altitude"]) <= ANGLE_TOLERANCE, f"altitude {altitude}"
    assert arc(azimuth, entry["azimuth"]) <= ANGLE_TOLERANCE, f"azimuth {azimuth}"


@pytest.mark.parametrize("entry", ref_params("transits", key="body"))
def test_planet_transit_matches_horizons_within_a_minute(entry):
    start, end = (parse_utc(t) for t in entry["interval"])
    found = planet_transit(observer_of_references(), entry["body"], start, end)
    assert found is not None
    assert_close_in_time(found, parse_utc(entry["utc"]), f"{entry['body']} transit")


def test_altaz_returns_one_pair_per_moment_with_azimuth_in_range():
    moments = [
        datetime(2026, 12, 4, 16, 0, tzinfo=UTC) + timedelta(hours=h) for h in range(0, 12, 3)
    ]
    pairs = altaz(OBSERVER, "jupiter", moments)
    assert len(pairs) == len(moments)
    assert all(-90.0 <= alt <= 90.0 and 0.0 <= az < 360.0 for alt, az in pairs)


# --- AC-10: whole nights around the clock changes -------------------------------------------------


def _sun_references_in(day: date) -> list[dict[str, Any]]:
    """Reference events of the Sun that fall in the window of the night of `day`."""
    assert REFS is not None
    window = night_window(day)
    return [
        e
        for e in REFS["events"]
        if e["kind"] in SUN_KINDS and window.start <= parse_utc(e["utc"]) < window.end
    ]


@pytest.mark.parametrize(
    ("day", "hours", "transition"),
    [
        (date(2026, 3, 28), 23, datetime(2026, 3, 29, 1, 0, tzinfo=UTC)),
        (date(2026, 10, 24), 25, datetime(2026, 10, 25, 1, 0, tzinfo=UTC)),
    ],
    ids=["R2-spring-forward", "R4-fall-back"],
)
def test_compute_night_across_a_clock_change_matches_horizons_and_splits_at_the_transition(
    day, hours, transition
):
    window = night_window(day)
    assert window.end - window.start == timedelta(hours=hours)
    night = compute_night(OBSERVER, day)
    for kind in EVENING:
        assert window.start <= getattr(night, kind) < transition, kind
    for kind in MORNING:
        assert transition < getattr(night, kind) <= window.end, kind
    if REFS is None:
        pytest.skip("tests/fixtures/sky/references.json is not written yet")
    matched = _sun_references_in(day)
    assert {e["kind"] for e in matched} == set(SUN_KINDS), "references lack events of this night"
    for entry in matched:
        assert_close_in_time(getattr(night, entry["kind"]), parse_utc(entry["utc"]), entry["kind"])


# --- AC-11: structure of every night of two years ------------------------------------------------

R_NIGHTS = {
    "R1": date(2026, 3, 20),
    "R2": date(2026, 3, 28),
    "R3": date(2026, 6, 21),
    "R4": date(2026, 10, 24),
    "R5": date(2026, 12, 21),
}


@pytest.mark.parametrize("day", list(R_NIGHTS.values()), ids=list(R_NIGHTS))
def test_compute_night_reference_night_has_the_eight_sun_events_in_order(day):
    night = compute_night(OBSERVER, day)
    times = [getattr(night, kind) for kind in SUN_KINDS]
    assert all(t is not None for t in times)
    assert times == sorted(times)
    assert len(set(times)) == 8


def test_moon_events_two_years_give_at_most_one_rise_and_one_set_per_night():
    first, last = date(2026, 1, 1), date(2027, 12, 31)
    start, end = night_window(first).start, night_window(last).end
    events = moon_events(OBSERVER, start, end)
    assert events == sorted(events, key=lambda e: e.time)
    rises = [e.time for e in events if e.kind == "moonrise"]
    sets = [e.time for e in events if e.kind == "moonset"]
    day = first
    nights = 0
    while day <= last:
        window = night_window(day)
        in_night_rises = [t for t in rises if window.start <= t < window.end]
        in_night_sets = [t for t in sets if window.start <= t < window.end]
        assert len(in_night_rises) <= 1, f"{day}: {len(in_night_rises)} moonrises"
        assert len(in_night_sets) <= 1, f"{day}: {len(in_night_sets)} moonsets"
        day += timedelta(days=1)
        nights += 1
    assert nights == 730
    assert len(rises) >= 700 and len(sets) >= 700  # about 24 h 50 min apart: ~705 in two years


def test_sun_events_two_years_give_all_eight_events_in_order_every_night():
    first, last = date(2026, 1, 1), date(2027, 12, 31)
    start, end = night_window(first).start, night_window(last).end
    events = sun_events(OBSERVER, start, end)
    day = first
    while day <= last:
        window = night_window(day)
        in_night = sorted(
            (e for e in events if window.start <= e.time < window.end), key=lambda e: e.time
        )
        assert [e.kind for e in in_night] == list(SUN_KINDS), f"{day}: {[e.kind for e in in_night]}"
        day += timedelta(days=1)


# --- compute_night: the structure of a night (6.3.2 - 6.3.6) -------------------------------------


def test_compute_night_returns_five_planets_in_the_published_order():
    night = compute_night(OBSERVER, date(2026, 12, 4))
    assert [p.body for p in night.planets] == list(PLANETS)
    assert [p.sort_order for p in night.planets] == [1, 2, 3, 4, 5]


def test_compute_night_moon_fields_are_consistent():
    night = compute_night(OBSERVER, date(2026, 12, 4))
    window = night_window(date(2026, 12, 4))
    assert night.moon_phase in {
        "new_moon",
        "waxing_crescent",
        "first_quarter",
        "waxing_gibbous",
        "full_moon",
        "waning_gibbous",
        "last_quarter",
        "waning_crescent",
    }
    assert isinstance(night.moon_illumination, int)
    assert 0 <= night.moon_illumination <= 100
    for kind in MOON_KINDS:
        value = getattr(night, kind)
        assert value is None or window.start <= value < window.end, kind
    if night.moon_phase_at is not None:
        assert window.start <= night.moon_phase_at < window.end


def test_compute_night_visible_planet_fields_follow_the_rule_of_6_3_4():
    day = date(2026, 12, 4)
    night = compute_night(OBSERVER, day)
    visible = [p for p in night.planets if p.is_visible]
    assert visible, "at least one planet is expected to be visible on this night"
    for planet in visible:
        assert night.civil_dusk <= planet.visible_from <= planet.visible_until <= night.civil_dawn
        assert planet.visible_from <= planet.best_time <= planet.visible_until
        assert 10.0 <= float(planet.best_altitude) <= 90.0
        assert 0.0 <= float(planet.best_azimuth) < 360.0
        # the highest minute of the interval is the "best" one (one minute sampling)
        step = timedelta(minutes=1)
        count = int((planet.visible_until - planet.visible_from) / step) + 1
        moments = [planet.visible_from + step * k for k in range(count)]
        samples = altaz(OBSERVER, planet.body, moments)
        assert all(alt >= 10.0 - 0.06 for alt, _az in samples)
        best_alt, _best_az = max(samples, key=lambda pair: pair[0])
        assert abs(best_alt - float(planet.best_altitude)) <= 0.06
        ((_alt, az_at_best),) = altaz(OBSERVER, planet.body, [planet.best_time])
        assert arc(az_at_best, float(planet.best_azimuth)) <= 0.06
    for planet in night.planets:
        if not planet.is_visible:
            assert planet.visible_from is None and planet.best_altitude is None


def test_compute_night_is_deterministic():
    assert compute_night(OBSERVER, date(2026, 12, 4)) == compute_night(OBSERVER, date(2026, 12, 4))


def test_compute_night_other_place_gives_other_times():
    here = compute_night(OBSERVER, date(2026, 12, 4))
    there = compute_night(Observer(latitude=45.25, longitude=19.85), date(2026, 12, 4))
    assert here.sunset != there.sunset
    assert abs(here.sunset - there.sunset) < timedelta(minutes=10)


# --- compute_night as a whole against the references (review of stage 6) --------------------------

NIGHT_BY_REF = {
    "R1": date(2026, 3, 20),
    "R2": date(2026, 3, 28),
    "R3": date(2026, 6, 21),
    "R4": date(2026, 10, 24),
    "R5": date(2026, 12, 21),
    "R6": date(2026, 12, 23),
    "R7": date(2026, 11, 8),
}


def _local_midnight_illumination_refs() -> list:
    """(night date, reference) for the illumination points taken at 00:00 local of D+1."""
    from apps.core.dates import BELGRADE

    if REFS is None:
        return [pytest.param(None, None, marks=WAITING, id="no-references")]
    found = []
    for entry in REFS.get("moon_illumination", []):
        local = parse_utc(entry["utc"]).astimezone(BELGRADE)
        if (local.hour, local.minute) == (0, 0):
            found.append(
                pytest.param(local.date() - timedelta(days=1), entry, id=str(local.date()))
            )
    return found or [pytest.param(None, None, marks=pytest.mark.xfail(reason="no midnight points"))]


def test_references_have_the_midnight_illumination_points_of_eight_nights():
    assert len(_local_midnight_illumination_refs()) >= 8


@pytest.mark.parametrize(("day", "entry"), _local_midnight_illumination_refs())
def test_compute_night_illumination_matches_the_reference_at_local_midnight(day, entry):
    night = compute_night(OBSERVER, day)
    assert abs(night.moon_illumination - entry["percent"]) <= ILLUMINATION_TOLERANCE


@pytest.mark.parametrize(
    ("ref", "phase", "kind"),
    [("R6", "full_moon", "full_moon"), ("R7", "new_moon", "new_moon")],
)
def test_compute_night_of_a_principal_phase_names_the_phase_and_its_moment(ref, phase, kind):
    if REFS is None:
        pytest.skip("tests/fixtures/sky/references.json is not written yet")
    day = NIGHT_BY_REF[ref]
    window = night_window(day)
    wanted = [
        parse_utc(e["utc"])
        for e in REFS["moon_phases"]
        if e["kind"] == kind and window.start <= parse_utc(e["utc"]) < window.end
    ]
    assert len(wanted) == 1, f"the references have no {kind} in the night of {day}"
    night = compute_night(OBSERVER, day)
    assert night.moon_phase == phase
    assert night.moon_phase_at is not None
    assert_close_in_time(night.moon_phase_at, wanted[0], kind)


# --- moon_up: the horizon state around the reference rise and set -------------------------------


def _moon_entries(kind: str) -> list:
    if REFS is None:
        return [pytest.param(None, marks=WAITING, id="no-references")]
    entries = [e for e in REFS.get("events", []) if e["kind"] == kind][:3]
    return [pytest.param(e, id=_entry_id(e)) for e in entries]


@pytest.mark.parametrize("entry", _moon_entries("moonrise"))
def test_moon_up_around_the_reference_moonrise_is_false_then_true(entry):
    from apps.sky.astronomy import moon_up

    at = parse_utc(entry["utc"])
    assert moon_up(observer_of_references(), at - timedelta(minutes=2)) is False
    assert moon_up(observer_of_references(), at + timedelta(minutes=2)) is True


@pytest.mark.parametrize("entry", _moon_entries("moonset"))
def test_moon_up_around_the_reference_moonset_is_true_then_false(entry):
    from apps.sky.astronomy import moon_up

    at = parse_utc(entry["utc"])
    assert moon_up(observer_of_references(), at - timedelta(minutes=2)) is True
    assert moon_up(observer_of_references(), at + timedelta(minutes=2)) is False
