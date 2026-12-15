"""Rules of the Mars photos: camera groups, selection, download candidates, accepting a response
(spec stage-5, 6.3.1 - 6.3.4; AC-4 .. AC-7, AC-9).

No database, no network, no clock: the data is the set M1 of spec 6.3.4 written out in
`tests.mars_factories` (the expectations come from the spec, not from the code).
"""

from __future__ import annotations

import copy
from dataclasses import replace
from typing import Any

import pytest

from apps.mars.selection import camera_group, download_candidates, select_display, select_home
from apps.mars.services import accept_photos
from apps.mars.sources.mars_api import MarsApiContractError, _parse_page
from tests.mars_factories import (
    M1_DISPLAY,
    M1_HOME,
    M1_NOT_SHOWN,
    C,
    Frame,
    P,
    ids,
    load_photos,
    m1_frames,
    m1_short,
    m1_tie,
    utc,
)

pytestmark = pytest.mark.unit


# --- AC-4: camera_group ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "group"),
    [
        ("NAV_LEFT_B", "NAV_B"),
        ("NAV_RIGHT_B", "NAV_B"),
        ("FHAZ_LEFT_B", "FHAZ_B"),
        ("MAST_LEFT", "MAST"),
        ("MAST_RIGHT", "MAST"),
        ("MCZ_LEFT", "MCZ"),
        ("MCZ_RIGHT", "MCZ"),
        ("FRONT_HAZCAM_LEFT_A", "FRONT_HAZCAM_A"),
        ("SKYCAM", "SKYCAM"),
        ("CHEMCAM_RMI", "CHEMCAM_RMI"),
        ("MARDI", "MARDI"),
        ("LEFT", "LEFT"),  # nothing would be left: the code stays as it is
        ("LEFTCAM", "LEFTCAM"),  # a token must equal LEFT, a prefix does not count
        ("NAVCAM_LEFT", "NAVCAM"),
        ("NAVCAM_RIGHT", "NAVCAM"),
    ],
    ids=lambda v: v,
)
def test_camera_group_code_returns_the_group_of_the_table(code, group):
    assert camera_group(code) == group


# --- AC-5: select_display ----------------------------------------------------------------------


def test_select_display_m1_returns_one_photo_per_group_freshest_first():
    shown = select_display(m1_frames())
    assert {rover: ids(frames) for rover, frames in shown.items()} == M1_DISPLAY


def test_select_display_keys_are_all_rovers_in_the_rover_order():
    assert list(select_display(m1_frames())) == [P, C]
    assert select_display([]) == {P: [], C: []}


def test_select_display_m1_leaves_out_the_losers_hidden_and_unprepared_photos():
    shown = {f.api_id for frames in select_display(m1_frames()).values() for f in frames}
    assert shown.isdisjoint(M1_NOT_SHOWN)


def test_select_display_one_rover_only_keeps_the_other_key_empty():
    only_curiosity = [f for f in m1_frames() if f.rover == C]
    assert select_display(only_curiosity)[P] == []


def test_select_display_m1_tie_on_sol_and_time_picks_the_greater_api_id():
    shown = select_display(m1_tie())
    assert ids(shown[C]) == [202, 203, 204, 205, 206]  # 202 took the place of 201 in NAV_B


def test_select_display_stereo_pair_takes_the_later_frame_of_either_camera():
    # 202 (left) is a second older than 201 (right): the right camera wins, the pair counts once
    shown = ids(select_display(m1_frames())[C])
    assert 201 in shown
    assert 202 not in shown


def test_select_display_sol_beats_taken_at_and_api_id():
    older_sol = Frame(1, P, 10, utc(2026, 11, 1, 23), "SKYCAM", "c")
    newer_sol = Frame(2, P, 11, utc(2026, 11, 1, 1), "SKYCAM", "c")
    assert ids(select_display([older_sol, newer_sol])[P]) == [2]
    other_group = Frame(3, P, 9, utc(2026, 11, 1, 23), "MARDI", "c")
    assert ids(select_display([other_group, older_sol])[P]) == [1, 3]


def test_select_display_hidden_freshest_gives_way_to_the_next_of_the_group():
    shown = select_display(m1_frames(f101={"is_hidden": True}))
    assert ids(shown[P]) == [102, 103, 104]


def test_select_display_freshest_without_preview_gives_way_to_the_older_one():
    # 109 is newer than 103 but has no preview yet: 103 stays on the page
    assert 103 in ids(select_display(m1_frames())[P])
    shown = select_display(m1_frames(f109={"has_preview": True}))
    assert ids(shown[P]) == [101, 109, 104]


def test_select_display_photo_with_blank_credit_is_never_shown():
    shown = select_display(m1_frames(f101={"credit": "   "}))
    assert ids(shown[P]) == [102, 103, 104]


def test_select_display_does_not_depend_on_the_input_order():
    frames = m1_frames()
    expected = {rover: ids(v) for rover, v in select_display(frames).items()}
    reversed_result = select_display(list(reversed(frames)))
    assert {rover: ids(v) for rover, v in reversed_result.items()} == expected


def test_select_display_does_not_change_its_input():
    frames = m1_frames()
    snapshot = copy.deepcopy(frames)
    select_display(frames)
    assert frames == snapshot


# --- AC-6: select_home -------------------------------------------------------------------------


# Spec 2026-12-14, 6.4 (F11, AC-24): a frame is fit for the home page when its camera code starts
# with one of HOME_CAMERA_PREFIXES, its preview has both sizes, the long side is >= 600 and the
# aspect ratio <= 2.0. Of the fit frames of a rover the prefix rank (MCZ, MAST, NAV, FRONT_HAZCAM,
# FHAZ) decides the order, then freshness. Two per rover, topped up to four; a total of three is
# cut to two; no fit frame at all falls back to the old rule over every frame.


def test_home_constants_are_the_ones_of_the_specification():
    from apps.mars import selection

    assert selection.HOME_CAMERA_PREFIXES == ("MCZ", "MAST", "NAV", "FRONT_HAZCAM", "FHAZ")
    assert selection.HOME_MIN_LONG_SIDE == 600
    assert selection.HOME_MAX_ASPECT == 2.0
    assert selection.HOME_TOTAL == 4


def _home(*frames: Frame) -> list[int]:
    return ids(select_home(select_display(list(frames))))


def _frame(api_id, rover, code, *, sol=100, size=(800, 600), **changes) -> Frame:
    return Frame(
        api_id,
        rover,
        sol,
        utc(2026, 11, 1),
        code,
        "c",
        preview_width=size[0],
        preview_height=size[1],
        **changes,
    )


def test_select_home_m1_leaves_out_sky_and_science_cameras_and_orders_by_prefix_rank():
    # Perseverance: only MCZ (104) is fit; Curiosity: MAST 205, NAV 201, FHAZ 203 by rank
    # (CHEMCAM 204 and MARDI 206 are not in the list); the shortfall is filled from Curiosity.
    assert ids(select_home(select_display(m1_frames()))) == M1_HOME == [104, 205, 201, 203]


def test_select_home_short_curiosity_has_no_filler_when_nothing_else_is_fit():
    assert ids(select_home(select_display(m1_short()))) == [104, 201]


def test_select_home_empty_input_returns_an_empty_list():
    assert select_home(select_display([])) == []
    assert select_home({}) == []


def test_select_home_only_curiosity_three_fit_frames_are_cut_to_two():
    frames = [f for f in m1_frames() if f.rover == C]
    assert ids(select_home(select_display(frames))) == [205, 201]


def test_select_home_only_perseverance_returns_its_one_fit_frame():
    frames = [f for f in m1_frames() if f.rover == P]
    assert ids(select_home(select_display(frames))) == [104]


def test_select_home_one_frame_per_rover_keeps_only_the_fit_one():
    frames = [f for f in m1_frames() if f.api_id in {101, 201}]  # SKYCAM is not in the list
    assert ids(select_home(select_display(frames))) == [201]


def test_select_home_never_returns_more_than_four_fit_frames():
    codes = ["MCZ_LEFT", "MAST_LEFT", "NAVCAM_LEFT", "FRONT_HAZCAM_LEFT_A", "FHAZ_LEFT_B"]
    many = [_frame(n, P, code, sol=3000 - n) for n, code in enumerate(codes, start=1)]
    many += [_frame(100 + n, C, code, sol=5000 - n) for n, code in enumerate(codes, start=1)]
    assert len(select_home(select_display(many))) == 4


@pytest.mark.parametrize(
    ("code", "rank"),
    [
        ("MCZ_LEFT", 0),
        ("MAST_RIGHT", 1),
        ("NAVCAM_LEFT", 2),
        ("NAV_LEFT_B", 2),
        ("FRONT_HAZCAM_LEFT_A", 3),
        ("FHAZ_LEFT_B", 4),
    ],
)
def test_select_home_prefix_rank_orders_the_frames_of_one_rover(code, rank):
    """The frame under test is the oldest, so freshness alone would put it last: the rank wins."""
    prefixes = ["MCZ_LEFT", "MAST_LEFT", "NAVCAM_LEFT", "FRONT_HAZCAM_LEFT_A", "FHAZ_LEFT_B"]
    frame = _frame(1, C, code, sol=1)
    # the rival is fresher and ranks one place lower (the last rank is paired with the first)
    rival = _frame(2, C, prefixes[(rank + 1) % 5], sol=999)
    expected = [1, 2] if rank < 4 else [2, 1]
    assert _home(frame, rival) == expected


def test_select_home_same_rank_is_ordered_by_freshness_newest_first():
    older = _frame(1, C, "NAV_LEFT_B", sol=10)
    newer = _frame(2, C, "NAVCAM_LEFT", sol=11)  # another group, the same prefix NAV
    assert _home(older, newer) == [2, 1]


def test_select_home_prefix_match_is_by_start_of_the_code_only():
    # No code starts with a listed prefix (a prefix inside the code does not count), so nothing is
    # fit and the old rule keeps the frames: of equal freshness the greater api_id goes first.
    assert _home(_frame(1, P, "SUPERCAM_NAV_RMI"), _frame(2, P, "XMAST_LEFT")) == [2, 1]
    assert _home(_frame(3, P, "ACMCZ_LEFT"), _frame(4, C, "SKYCAM")) == [3, 4]


@pytest.mark.parametrize(
    ("size", "fit"),
    [
        ((600, 300), True),  # long side 600, aspect 2.0: both limits are inclusive
        ((599, 400), False),  # long side 599
        ((800, 397), False),  # aspect 2.015
        ((1000, 500), True),  # aspect 2.0
        ((1005, 500), False),  # aspect 2.01
        ((400, 800), True),  # portrait, aspect 2.0
        ((300, 601), False),  # portrait, aspect 2.003
        ((600, 600), True),
        ((4000, 3000), True),
        ((None, 600), False),
        ((800, None), False),
        ((None, None), False),
    ],
    ids=[
        "600x300-edge",
        "599x400-too-small",
        "800x397-too-wide",
        "1000x500-edge",
        "1005x500-too-wide",
        "400x800-portrait-edge",
        "300x601-portrait-too-wide",
        "600x600",
        "4000x3000",
        "no-width",
        "no-height",
        "no-size",
    ],
)
def test_select_home_preview_size_decides_whether_a_frame_is_fit(size, fit):
    unfit_filler = _frame(9, C, "NAV_LEFT_B")  # always fit: the rule must still pick by size
    frame = _frame(1, P, "MCZ_LEFT", size=size)
    result = _home(frame, unfit_filler)
    assert (1 in result) is fit
    assert 9 in result


def test_select_home_fit_frame_of_a_group_is_taken_from_select_display_only():
    # the freshest NAV frame is too small; select_display never offers the older fit one
    fresh_small = _frame(1, C, "NAV_LEFT_B", sol=20, size=(300, 200))
    older_fit = _frame(2, C, "NAV_RIGHT_B", sol=10)
    other = _frame(3, C, "MAST_LEFT", sol=5)
    assert _home(fresh_small, older_fit, other) == [3]


def test_select_home_nothing_fit_falls_back_to_the_old_rule_over_all_frames():
    small = {"size": (500, 400)}
    frames = [_frame(n, P, f"CAM{n}", sol=300 - n) for n in range(1, 4)]
    frames += [_frame(100 + n, C, f"CAM{n}", sol=500 - n, **small) for n in range(1, 4)]
    # old rule: two per rover from the freshest of each camera group, Perseverance first
    assert _home(*frames) == [1, 2, 101, 102]


def test_select_home_all_previews_too_small_falls_back_to_the_old_rule():
    frames = [replace(f, preview_width=500, preview_height=300) for f in m1_frames()]
    assert ids(select_home(select_display(frames))) == [101, 103, 201, 203]


def test_select_home_fit_frame_in_one_rover_only_switches_the_fallback_off():
    # A fit frame exists (Curiosity NAV), so the old rule is not used: the SKYCAM stays out.
    frames = [_frame(1, P, "SKYCAM"), _frame(2, C, "NAV_LEFT_B")]
    assert _home(*frames) == [2]


def test_select_home_three_in_total_cuts_the_last_frame_of_the_rover_with_more():
    two_p = [_frame(1, P, "MCZ_LEFT"), _frame(2, P, "MAST_LEFT")]
    one_c = [_frame(3, C, "NAV_LEFT_B")]
    assert _home(*two_p, *one_c) == [1, 3]
    one_p = [_frame(4, P, "MCZ_LEFT")]
    two_c = [_frame(5, C, "NAV_LEFT_B"), _frame(6, C, "FHAZ_LEFT_B")]
    assert _home(*one_p, *two_c) == [4, 5]


def test_select_home_does_not_change_its_input():
    by_rover = select_display(m1_frames())
    snapshot = {rover: list(frames) for rover, frames in by_rover.items()}
    select_home(by_rover)
    assert by_rover == snapshot


# --- AC-7: download_candidates -----------------------------------------------------------------


def test_download_candidates_m1_returns_the_freshest_unprepared_photos():
    assert ids(download_candidates(m1_frames(), limit=24)) == [108, 109]


def test_download_candidates_limit_cuts_the_list():
    assert ids(download_candidates(m1_frames(), limit=1)) == [108]
    assert download_candidates(m1_frames(), limit=0) == []


def test_download_candidates_photo_without_credit_or_hidden_is_not_a_candidate():
    candidates = ids(download_candidates(m1_frames(), limit=24))
    assert 106 not in candidates  # no credit (and no preview in the real life)
    assert 107 not in candidates  # hidden
    without_credit = m1_frames(f106={"has_preview": False}, f108={"credit": ""})
    assert 106 not in ids(download_candidates(without_credit, limit=24))
    assert 108 not in ids(download_candidates(without_credit, limit=24))


def test_download_candidates_hidden_freshest_hands_over_to_the_next_of_the_group():
    # 108 is hidden: the group NAVCAM has no other eligible photo; 109 stays the only candidate
    assert ids(download_candidates(m1_frames(f108={"is_hidden": True}), limit=24)) == [109]
    # 101 is hidden and 102 (same group, with a preview) is the freshest one left: no candidate
    assert ids(download_candidates(m1_frames(f101={"is_hidden": True}), limit=24)) == [108, 109]
    no_preview_102 = m1_frames(f101={"is_hidden": True}, f102={"has_preview": False})
    assert ids(download_candidates(no_preview_102, limit=24)) == [108, 102, 109]


def test_download_candidates_group_with_a_prepared_freshest_photo_has_no_candidate():
    assert 101 not in ids(download_candidates(m1_frames(), limit=24))
    assert download_candidates([f for f in m1_frames() if f.has_preview], limit=24) == []


def test_download_candidates_order_is_by_rover_then_freshness():
    frames = m1_frames()
    frames = [replace(f, has_preview=False) if f.api_id in {201, 204} else f for f in frames]
    assert ids(download_candidates(frames, limit=24)) == [108, 109, 201, 204]


def test_download_candidates_only_the_first_twelve_groups_of_a_rover_count():
    frames = [
        Frame(n, P, 2000 - n, utc(2026, 11, 1), f"CAM{n:02d}", "c", has_preview=False)
        for n in range(1, 15)
    ]
    assert ids(download_candidates(frames, limit=24)) == list(range(1, 13))


# --- AC-9: accept_photos -----------------------------------------------------------------------


def _accept(rover: str, payload: dict[str, Any]):
    return accept_photos(rover, _parse_page(payload))


def _by_id(accepted) -> dict[int, Any]:
    return {a.api_id: a for a in accepted}


@pytest.mark.parametrize("rover", [P, C])
def test_accept_photos_recorded_page_accepts_all_fifty(rover):
    assert len(_accept(rover, load_photos(rover))) == 50


def test_accept_photos_perseverance_takes_the_preview_from_images_medium():
    payload = load_photos(P)
    accepted = _by_id(_accept(P, payload))
    first = payload["items"][0]
    assert first["id"] == 1723130
    assert accepted[1723130].preview_source == first["images"]["medium"]
    assert accepted[1723130].preview_source.endswith("_800.jpg")


def test_accept_photos_curiosity_takes_the_preview_from_img_src():
    payload = load_photos(C)
    accepted = _by_id(_accept(C, payload))
    first = payload["items"][0]
    assert first["images"]["medium"] is None
    assert accepted[1732097].preview_source == first["img_src"]


def test_accept_photos_medium_missing_falls_back_to_large_then_to_img_src():
    payload = load_photos(P)
    item = payload["items"][0]
    item["images"]["medium"] = None
    assert _by_id(_accept(P, payload))[1723130].preview_source == item["images"]["large"]
    item["images"]["large"] = None
    assert _by_id(_accept(P, payload))[1723130].preview_source == item["img_src"]


@pytest.mark.parametrize("credit", [None, "", "   "], ids=["null", "empty", "blank"])
def test_accept_photos_photo_without_credit_is_dropped(credit):
    payload = load_photos(P)
    payload["items"][0]["credit"] = credit
    accepted = _by_id(_accept(P, payload))
    assert len(accepted) == 49
    assert 1723130 not in accepted


def test_accept_photos_credit_is_stripped():
    payload = load_photos(P)
    payload["items"][0]["credit"] = "  NASA/JPL-Caltech/CAB \n"
    assert _by_id(_accept(P, payload))[1723130].credit == "NASA/JPL-Caltech/CAB"


@pytest.mark.parametrize("link", ["javascript:alert(1)", "ftp://x", "//evil.test/x", ""])
def test_accept_photos_unsafe_source_link_becomes_empty(link):
    payload = load_photos(P)
    payload["items"][0]["source"]["link"] = link
    assert _by_id(_accept(P, payload))[1723130].source_link == ""


def test_accept_photos_http_and_https_source_links_are_kept_as_they_are():
    payload = load_photos(P)
    payload["items"][0]["source"]["link"] = "http://example.org/a?b=1"
    payload["items"][1]["source"]["link"] = "https://example.org/c"
    accepted = _by_id(_accept(P, payload))
    assert accepted[1723130].source_link == "http://example.org/a?b=1"
    assert accepted[1723131].source_link == "https://example.org/c"


def test_accept_photos_null_source_link_becomes_empty():
    payload = load_photos(P)
    payload["items"][0]["source"]["link"] = None
    assert _by_id(_accept(P, payload))[1723130].source_link == ""


@pytest.mark.parametrize(
    "key", ["img_src", "preview"], ids=["img_src-not-https", "preview-not-https"]
)
def test_accept_photos_address_that_is_not_https_drops_the_photo(key):
    payload = load_photos(P)
    item = payload["items"][0]
    if key == "img_src":
        item["img_src"] = "http://mars.nasa.gov/x.png"
        item["images"]["full"] = item["img_src"]  # keep the recorded invariant
    else:
        item["images"]["medium"] = "http://mars.nasa.gov/x_800.jpg"
    accepted = _by_id(_accept(P, payload))
    assert len(accepted) == 49
    assert 1723130 not in accepted


def test_accept_photos_page_without_a_usable_photo_returns_an_empty_list():
    payload = load_photos(P)
    for item in payload["items"]:
        item["credit"] = None
    assert _accept(P, payload) == []


def test_accept_photos_empty_page_returns_an_empty_list():
    assert _accept(P, load_photos(P, "synthetic_photos_empty.json")) == []


def test_accept_photos_photo_of_another_rover_rejects_the_whole_response():
    payload = load_photos(P)
    payload["items"][5]["rover"] = "curiosity"
    with pytest.raises(MarsApiContractError):
        _accept(P, payload)


def test_accept_photos_other_sample_type_rejects_the_whole_response():
    payload = load_photos(C)
    payload["items"][3]["sample_type"] = "subframe"
    with pytest.raises(MarsApiContractError):
        _accept(C, payload)


def test_accept_photos_rover_check_wins_over_credit_filter():
    # a foreign photo without credit would be dropped silently if the check came second
    payload = load_photos(P)
    payload["items"][0]["rover"] = "curiosity"
    payload["items"][0]["credit"] = None
    with pytest.raises(MarsApiContractError):
        _accept(P, payload)


# --- section 13.3: limits of the stored columns --------------------------------------------------

JPG = "https://mars.nasa.gov/"


def _url(length: int) -> str:
    return JPG + "a" * (length - len(JPG) - 4) + ".jpg"


def _first(payload: dict[str, Any]) -> dict[str, Any]:
    return payload["items"][0]


def _ids_of(payload: dict[str, Any]) -> set[int]:
    return {a.api_id for a in _accept(P, payload)}


@pytest.mark.parametrize(
    ("credit", "kept"),
    [
        ("c" * 300, True),
        ("c" * 301, False),
        ("  " + "c" * 300 + "  ", True),  # the limit counts the stripped text
        ("c" * 301 + "   ", False),
    ],
    ids=["300", "301", "300-padded", "301-padded"],
)
def test_accept_photos_credit_longer_than_300_drops_the_photo_and_is_never_cut(credit, kept):
    payload = load_photos(P)
    _first(payload)["credit"] = credit
    accepted = _by_id(_accept(P, payload))
    assert (1723130 in accepted) is kept
    if kept:
        assert accepted[1723130].credit == "c" * 300


@pytest.mark.parametrize(("length", "kept"), [(40, True), (41, False)], ids=["40", "41"])
def test_accept_photos_camera_code_longer_than_40_drops_the_photo(length, kept):
    payload = load_photos(P)
    _first(payload)["camera"]["code"] = "K" * length
    assert (1723130 in _ids_of(payload)) is kept


@pytest.mark.parametrize("key", ["id", "sol"])
@pytest.mark.parametrize(
    ("value", "kept"), [(2_147_483_647, True), (2_147_483_648, False)], ids=["max-int", "over"]
)
def test_accept_photos_id_or_sol_over_the_int_range_drops_the_photo(key, value, kept):
    payload = load_photos(P)
    _first(payload)[key] = value
    ids_kept = _ids_of(payload)
    assert len(ids_kept) == (50 if kept else 49)


@pytest.mark.parametrize("place", ["medium", "img_src"])
@pytest.mark.parametrize(("length", "kept"), [(1000, True), (1001, False)], ids=["1000", "1001"])
def test_accept_photos_image_address_longer_than_1000_drops_the_photo(place, length, kept):
    payload = load_photos(P)
    item = _first(payload)
    if place == "medium":
        item["images"]["medium"] = _url(length)
    else:
        item["img_src"] = item["images"]["full"] = _url(length)
    assert (1723130 in _ids_of(payload)) is kept


@pytest.mark.parametrize("place", ["medium", "img_src"])
@pytest.mark.parametrize(
    "url",
    ["https://user:secret@mars.nasa.gov/x.jpg", "https://user@mars.nasa.gov/x.jpg"],
    ids=["login-password", "login-only"],
)
def test_accept_photos_image_address_with_credentials_drops_the_photo(place, url):
    payload = load_photos(P)
    item = _first(payload)
    if place == "medium":
        item["images"]["medium"] = url
    else:
        item["img_src"] = item["images"]["full"] = url
    assert 1723130 not in _ids_of(payload)


def test_accept_photos_camera_name_longer_than_200_is_cut_to_200():
    payload = load_photos(P)
    _first(payload)["camera"]["name"] = "N" * 201
    accepted = _by_id(_accept(P, payload))
    assert accepted[1723130].camera_name == "N" * 200
    assert len(accepted) == 50


def test_accept_photos_camera_name_of_200_is_kept_whole():
    payload = load_photos(P)
    _first(payload)["camera"]["name"] = "N" * 200
    assert _by_id(_accept(P, payload))[1723130].camera_name == "N" * 200


@pytest.mark.parametrize(("length", "kept"), [(1000, True), (1001, False)], ids=["1000", "1001"])
def test_accept_photos_source_link_longer_than_1000_becomes_empty(length, kept):
    payload = load_photos(P)
    link = _url(length)
    _first(payload)["source"]["link"] = link
    accepted = _by_id(_accept(P, payload))
    assert len(accepted) == 50  # the photo stays
    assert accepted[1723130].source_link == (link if kept else "")
