"""The Mars photo set M1 of the stage 5 specification (6.3.4), without frame 106.

Frame 106 has no credit and cannot be stored, so it exists only in the pure-rule tests.
The columns: api_id, rover, sol, taken_at (UTC), camera code, camera name, credit, hidden,
has preview. The set is written out here on purpose: e2e does not import from ``tests/``.
"""

from datetime import UTC, datetime

PERSEVERANCE = "perseverance"
CURIOSITY = "curiosity"

JPL = "NASA/JPL-Caltech"
CAB = "NASA/JPL-Caltech/CAB"
LANL = "NASA/JPL-Caltech/LANL/CNES/IRAP"
ASU = "NASA/JPL-Caltech/ASU"
MSSS = "NASA/JPL-Caltech/MSSS"
CHEMCAM = "NASA/JPL-Caltech/LANL/CNES/CNRS/IRAP/IAS/LPG"


def _utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


M1_ROWS = [
    (
        101,
        PERSEVERANCE,
        2032,
        _utc(2026, 11, 7, 11, 12, 25),
        "SKYCAM",
        "MEDA Skycam",
        CAB,
        False,
        True,
    ),
    (
        102,
        PERSEVERANCE,
        2032,
        _utc(2026, 11, 7, 10, 0, 0),
        "SKYCAM",
        "MEDA Skycam",
        CAB,
        False,
        True,
    ),
    (
        103,
        PERSEVERANCE,
        2031,
        _utc(2026, 11, 6, 12, 16, 25),
        "SUPERCAM_RMI",
        "SuperCam Remote Micro Imager",
        LANL,
        False,
        True,
    ),
    (
        104,
        PERSEVERANCE,
        2024,
        _utc(2026, 10, 30, 9, 21, 53),
        "MCZ_LEFT",
        "Mast Camera Zoom - Left",
        ASU,
        False,
        True,
    ),
    (
        105,
        PERSEVERANCE,
        2024,
        _utc(2026, 10, 30, 9, 21, 51),
        "MCZ_RIGHT",
        "Mast Camera Zoom - Right",
        ASU,
        False,
        True,
    ),
    (
        107,
        PERSEVERANCE,
        2033,
        _utc(2026, 11, 8, 7, 0, 0),
        "FRONT_HAZCAM_LEFT_A",
        "Front Hazard Avoidance Camera - Left A",
        JPL,
        True,
        True,
    ),
    (
        108,
        PERSEVERANCE,
        2033,
        _utc(2026, 11, 8, 6, 0, 0),
        "NAVCAM_RIGHT",
        "Navigation Camera - Right",
        JPL,
        False,
        False,
    ),
    (
        109,
        PERSEVERANCE,
        2031,
        _utc(2026, 11, 6, 13, 0, 0),
        "SUPERCAM_RMI",
        "SuperCam Remote Micro Imager",
        LANL,
        False,
        False,
    ),
    (
        201,
        CURIOSITY,
        5079,
        _utc(2026, 11, 19, 20, 11, 34),
        "NAV_RIGHT_B",
        "Navigation Camera - Right B",
        JPL,
        False,
        True,
    ),
    (
        202,
        CURIOSITY,
        5079,
        _utc(2026, 11, 19, 20, 11, 33),
        "NAV_LEFT_B",
        "Navigation Camera - Left B",
        JPL,
        False,
        True,
    ),
    (
        203,
        CURIOSITY,
        5079,
        _utc(2026, 11, 19, 19, 43, 43),
        "FHAZ_RIGHT_B",
        "Front Hazard Avoidance Camera - Right B",
        JPL,
        False,
        True,
    ),
    (
        204,
        CURIOSITY,
        5078,
        _utc(2026, 11, 18, 16, 14, 14),
        "CHEMCAM_RMI",
        "ChemCam Remote Micro Imager",
        CHEMCAM,
        False,
        True,
    ),
    (
        205,
        CURIOSITY,
        5073,
        _utc(2026, 11, 13, 17, 28, 56),
        "MAST_LEFT",
        "Mast Camera - Left",
        MSSS,
        False,
        True,
    ),
    (
        206,
        CURIOSITY,
        5070,
        _utc(2026, 11, 10, 10, 0, 0),
        "MARDI",
        "Mars Descent Imager",
        MSSS,
        False,
        True,
    ),
]

# What the site shows (spec 6.3.4): by rover, in page order.
DISPLAYED = {PERSEVERANCE: [101, 103, 104], CURIOSITY: [201, 203, 204, 205, 206]}
HOME_DISPLAYED = [101, 103, 201, 203]
NOT_DISPLAYED = [102, 105, 107, 108, 109, 202]
