"""Human labels of Mars cameras (N11, AC-89; table 6.1 of the N7-N11 proposal).

`camera_label(code, api_name)` turns the code of a camera into a short label with the side
("left" / "right") read from the code. An unknown code keeps the name the Mars API gave. English
is checked against the msgids of the table; Serbian strings are the proposal of the table and are
final only after `content-editor` (AC-95), so they live in separate tests.
"""

from __future__ import annotations

import pytest
from django.utils import translation

from apps.mars.cameras import camera_label

pytestmark = pytest.mark.unit

# code -> (English label, Serbian label), straight from the table 6.1 with the side added.
LEFT_RIGHT = [
    ("NAV_LEFT_B", "Navigation camera, left", "Навигациона камера, лева"),
    ("NAV_RIGHT_B", "Navigation camera, right", "Навигациона камера, десна"),
    ("NAVCAM_LEFT", "Navigation camera, left", "Навигациона камера, лева"),
    ("NAVCAM_RIGHT", "Navigation camera, right", "Навигациона камера, десна"),
    ("FHAZ_LEFT_B", "Front hazard camera, left", "Предња камера за препреке, лева"),
    ("FHAZ_RIGHT_B", "Front hazard camera, right", "Предња камера за препреке, десна"),
    ("FRONT_HAZCAM_LEFT_A", "Front hazard camera, left", "Предња камера за препреке, лева"),
    ("FRONT_HAZCAM_RIGHT_A", "Front hazard camera, right", "Предња камера за препреке, десна"),
    ("RHAZ_LEFT_B", "Rear hazard camera, left", "Задња камера за препреке, лева"),
    ("RHAZ_RIGHT_B", "Rear hazard camera, right", "Задња камера за препреке, десна"),
    ("REAR_HAZCAM_LEFT", "Rear hazard camera, left", "Задња камера за препреке, лева"),
    ("REAR_HAZCAM_RIGHT_A", "Rear hazard camera, right", "Задња камера за препреке, десна"),
    ("MAST_LEFT", "Mast camera, left", "Камера на јарболу, лева"),
    ("MAST_RIGHT", "Mast camera, right", "Камера на јарболу, десна"),
    (
        "MCZ_LEFT",
        "Mast zoom camera (Mastcam-Z), left",
        "Зум-камера на јарболу (Mastcam-Z), лева",
    ),
    (
        "MCZ_RIGHT",
        "Mast zoom camera (Mastcam-Z), right",
        "Зум-камера на јарболу (Mastcam-Z), десна",
    ),
]
NO_SIDE = [
    ("CHEMCAM_RMI", "ChemCam close-up imager", "ChemCam, камера за детаље"),
    ("SUPERCAM_RMI", "SuperCam close-up imager", "SuperCam, камера за детаље"),
    ("MAHLI", "Hand lens imager (MAHLI)", "Камера-лупа (MAHLI)"),
    ("MARDI", "Descent camera (MARDI)", "Камера спуштања (MARDI)"),
    ("SKYCAM", "Sky camera (MEDA)", "Камера за небо (MEDA)"),
    ("PIXL_MCC", "PIXL context camera", "PIXL, преглед узорка"),
    ("SHERLOC_ACI", "SHERLOC close-up imager", "SHERLOC, камера за детаље"),
    ("SHERLOC_WATSON", "SHERLOC WATSON camera", "SHERLOC, камера WATSON"),
    ("CACHECAM", "Sample cache camera", "Камера спремника узорака"),
    ("EDL_RDCAM", "Landing camera", "Камера слетања"),
    ("EDL_PUCAM1", "Landing camera", "Камера слетања"),
]
ALL = LEFT_RIGHT + NO_SIDE
IDS = [row[0] for row in ALL]


def label(code: str, api_name: str, lang: str) -> str:
    with translation.override(lang):
        return str(camera_label(code, api_name))


# --- English: every row of the table ----------------------------------------------------------


@pytest.mark.parametrize(("code", "english", "_serbian"), ALL, ids=IDS)
def test_camera_label_known_code_in_english_returns_the_table_label(code, english, _serbian):
    assert label(code, "Name From The API", "en") == english


@pytest.mark.parametrize(("code", "english", "_serbian"), ALL, ids=IDS)
def test_camera_label_known_code_ignores_the_api_name(code, english, _serbian):
    assert label(code, "Navigation Camera - Left B", "en") == label(code, "Other", "en")


@pytest.mark.parametrize(
    ("code", "english", "_serbian"), LEFT_RIGHT, ids=[r[0] for r in LEFT_RIGHT]
)
def test_camera_label_code_with_a_side_says_left_or_right_after_a_comma(code, english, _serbian):
    result = label(code, "x", "en")
    assert result.endswith(", left" if "LEFT" in code else ", right")
    assert result.count(",") == 1


@pytest.mark.parametrize(("code", "english", "_serbian"), NO_SIDE, ids=[r[0] for r in NO_SIDE])
def test_camera_label_code_without_a_side_has_no_left_or_right(code, english, _serbian):
    result = label(code, "x", "en")
    assert not result.endswith((", left", ", right"))


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("NAV_LEFT_A", "Navigation camera, left"),
        ("NAV_LEFT_B", "Navigation camera, left"),
        ("NAV_RIGHT_A", "Navigation camera, right"),
        ("FHAZ_RIGHT_A", "Front hazard camera, right"),
    ],
    ids=["left-a", "left-b", "right-a", "right-b-suffix-letter-does-not-matter"],
)
def test_camera_label_trailing_letter_of_the_code_is_not_shown(code, expected):
    assert label(code, "x", "en") == expected


# --- unknown codes ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "api_name"),
    [
        ("PANCAM", "Panoramic Camera"),
        ("XYZ_LEFT", "Strange Camera - Left"),
        ("", "Camera Without A Code"),
    ],
    ids=["unknown", "unknown-with-a-side", "empty-code"],
)
@pytest.mark.parametrize("lang", ["en", "sr"])
def test_camera_label_unknown_code_returns_the_api_name_as_it_is(code, api_name, lang):
    assert label(code, api_name, lang) == api_name


# --- Serbian (final only after content-editor, AC-95) ----------------------------------------


@pytest.mark.parametrize(("code", "english", "serbian"), ALL, ids=IDS)
def test_camera_label_known_code_in_serbian_returns_the_table_label(code, english, serbian):
    result = label(code, "Name From The API", "sr")
    assert result.strip()
    assert result != english  # a translated label, not the msgid
    assert result == serbian


@pytest.mark.parametrize(
    ("code", "side"),
    [
        ("NAV_LEFT_B", "лева"),
        ("NAV_RIGHT_B", "десна"),
        ("MCZ_LEFT", "лева"),
        ("MAST_RIGHT", "десна"),
    ],
)
def test_camera_label_in_serbian_names_the_side_in_the_feminine(code, side):
    assert label(code, "x", "sr").endswith(f", {side}")


def test_camera_label_language_follows_the_active_translation():
    assert label("SKYCAM", "x", "en") == "Sky camera (MEDA)"
    assert label("SKYCAM", "x", "sr") == "Камера за небо (MEDA)"
    assert label("SKYCAM", "x", "en") == "Sky camera (MEDA)"
