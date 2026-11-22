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


def test_select_home_m1_takes_two_from_each_rover_in_rover_order():
    assert ids(select_home(select_display(m1_frames()))) == M1_HOME


def test_select_home_short_curiosity_is_topped_up_from_perseverance():
    assert ids(select_home(select_display(m1_short()))) == [101, 103, 104, 201]


def test_select_home_empty_input_returns_an_empty_list():
    assert select_home(select_display([])) == []
    assert select_home({}) == []


def test_select_home_only_curiosity_takes_the_rest_from_curiosity():
    frames = [f for f in m1_frames() if f.rover == C]
    assert ids(select_home(select_display(frames))) == [201, 203, 204, 205]


def test_select_home_only_perseverance_returns_its_three():
    frames = [f for f in m1_frames() if f.rover == P]
    assert ids(select_home(select_display(frames))) == [101, 103, 104]


def test_select_home_one_photo_per_rover_returns_both():
    frames = [f for f in m1_frames() if f.api_id in {101, 201}]
    assert ids(select_home(select_display(frames))) == [101, 201]


def test_select_home_never_returns_more_than_four():
    many = [Frame(n, P, 3000 - n, utc(2026, 11, 1), f"CAM{n}", "c") for n in range(1, 11)]
    many += [Frame(100 + n, C, 5000 - n, utc(2026, 11, 1), f"CAM{n}", "c") for n in range(1, 11)]
    assert len(select_home(select_display(many))) == 4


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
