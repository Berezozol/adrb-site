"""Human-readable camera captions for Mars photos (display only).

The Mars API gives a camera code (``NAVCAM_LEFT``, ``SHERLOC_WATSON``, ...) and an English name.
The page shows a caption in the visitor's language; an unknown code falls back to the API name.
"""

from __future__ import annotations

from django.utils.functional import Promise
from django.utils.translation import gettext, gettext_lazy

# Order matters: the first prefix that matches wins, so longer / more specific ones go first.
_BASES: tuple[tuple[str, Promise], ...] = (
    ("FRONT_HAZCAM", gettext_lazy("Front hazard camera")),
    ("REAR_HAZCAM", gettext_lazy("Rear hazard camera")),
    ("SHERLOC_WATSON", gettext_lazy("SHERLOC WATSON camera")),
    ("SHERLOC_ACI", gettext_lazy("SHERLOC close-up imager")),
    ("CHEMCAM_RMI", gettext_lazy("ChemCam close-up imager")),
    ("SUPERCAM_RMI", gettext_lazy("SuperCam close-up imager")),
    ("PIXL_MCC", gettext_lazy("PIXL context camera")),
    ("CACHECAM", gettext_lazy("Sample cache camera")),
    ("NAVCAM", gettext_lazy("Navigation camera")),
    ("SKYCAM", gettext_lazy("Sky camera (MEDA)")),
    ("MAHLI", gettext_lazy("Hand lens imager (MAHLI)")),
    ("MARDI", gettext_lazy("Descent camera (MARDI)")),
    ("MAST", gettext_lazy("Mast camera")),
    ("MCZ", gettext_lazy("Mast zoom camera (Mastcam-Z)")),
    ("FHAZ", gettext_lazy("Front hazard camera")),
    ("RHAZ", gettext_lazy("Rear hazard camera")),
    ("NAV", gettext_lazy("Navigation camera")),
    ("EDL_", gettext_lazy("Landing camera")),
)


def _side(code: str) -> str:
    """``"left"``, ``"right"`` or ``""`` from a ``LEFT`` / ``RIGHT`` part of the code."""
    parts = code.split("_")
    if "LEFT" in parts:
        return "left"
    if "RIGHT" in parts:
        return "right"
    return ""


def camera_label(code: str, api_name: str) -> str:
    """Caption of a camera by its code; ``api_name`` unchanged for an unknown code."""
    normalized = code.strip().upper()
    for prefix, base in _BASES:
        if normalized.startswith(prefix):
            text = str(base)
            side = _side(normalized)
            if side == "left":
                return gettext("%(camera)s, left") % {"camera": text}
            if side == "right":
                return gettext("%(camera)s, right") % {"camera": text}
            return text
    return api_name
