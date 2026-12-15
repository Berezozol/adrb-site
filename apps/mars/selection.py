"""Which photos to show and which previews to download: pure functions, no database, no clock.

A photo is "fresher" by the key ``(sol, taken_at, api_id)``; of each camera group (the left and
right cameras of one instrument count as one camera) only the freshest photo is picked.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import datetime
from typing import Protocol

from .sources.mars_api import ROVERS

__all__ = [
    "HOME_CAMERA_PREFIXES",
    "HOME_MAX_ASPECT",
    "HOME_MIN_LONG_SIDE",
    "HOME_PER_ROVER",
    "HOME_TOTAL",
    "PAGE_PER_ROVER",
    "PhotoLike",
    "camera_group",
    "download_candidates",
    "select_display",
    "select_home",
]

PAGE_PER_ROVER = 12
HOME_PER_ROVER = 2
HOME_TOTAL = 4
# The home page shows only photos from these cameras (best first), big enough and not too wide.
HOME_CAMERA_PREFIXES = ("MCZ", "MAST", "NAV", "FRONT_HAZCAM", "FHAZ")
HOME_MIN_LONG_SIDE = 600
HOME_MAX_ASPECT = 2.0

_SIDE_TOKENS = frozenset({"LEFT", "RIGHT"})


class PhotoLike(Protocol):
    """What the rules need to know about a photo (``MarsPhoto`` and test doubles match)."""

    @property
    def api_id(self) -> int: ...
    @property
    def rover(self) -> str: ...
    @property
    def sol(self) -> int: ...
    @property
    def taken_at(self) -> datetime: ...
    @property
    def camera_code(self) -> str: ...
    @property
    def credit(self) -> str: ...
    @property
    def is_hidden(self) -> bool: ...
    @property
    def has_preview(self) -> bool: ...
    @property
    def preview_width(self) -> int | None: ...
    @property
    def preview_height(self) -> int | None: ...


def camera_group(code: str) -> str:
    """Camera code without the ``LEFT``/``RIGHT`` tokens: ``NAV_LEFT_B`` -> ``NAV_B``."""
    group = "_".join(token for token in code.split("_") if token not in _SIDE_TOKENS)
    return group or code


def _freshness(photo: PhotoLike) -> tuple[int, datetime, int]:
    return (photo.sol, photo.taken_at, photo.api_id)


def _freshest_per_group[P: PhotoLike](photos: Iterable[P]) -> list[P]:
    """The freshest photo of each camera group, freshest first (one rover at a time)."""
    best: dict[str, P] = {}
    for photo in photos:
        group = camera_group(photo.camera_code)
        current = best.get(group)
        if current is None or _freshness(photo) > _freshness(current):
            best[group] = photo
    return sorted(best.values(), key=_freshness, reverse=True)


def _by_rover[P: PhotoLike](photos: Iterable[P]) -> dict[str, list[P]]:
    grouped: dict[str, list[P]] = {rover: [] for rover in ROVERS}
    for photo in photos:
        if photo.rover in grouped:
            grouped[photo.rover].append(photo)
    return grouped


def select_display[P: PhotoLike](photos: Iterable[P]) -> dict[str, list[P]]:
    """Photos to show, by rover (all rovers are keys, in ``ROVERS`` order)."""
    eligible = [
        photo
        for photo in photos
        if photo.credit.strip() and not photo.is_hidden and photo.has_preview
    ]
    return {rover: _freshest_per_group(items) for rover, items in _by_rover(eligible).items()}


def _home_rank(photo: PhotoLike) -> int | None:
    """Rank of a photo fit for the home page (lower is better); ``None`` if it is not fit.

    Fit: the camera code starts with one of ``HOME_CAMERA_PREFIXES``, the preview size is known,
    its long side is at least ``HOME_MIN_LONG_SIDE``, the aspect ratio at most ``HOME_MAX_ASPECT``.
    """
    width, height = photo.preview_width, photo.preview_height
    if not width or not height:
        return None
    if (
        max(width, height) < HOME_MIN_LONG_SIDE
        or max(width, height) / min(width, height) > HOME_MAX_ASPECT
    ):
        return None
    code = photo.camera_code.upper()
    for rank, prefix in enumerate(HOME_CAMERA_PREFIXES):
        if code.startswith(prefix):
            return rank
    return None


def _fit_for_home[P: PhotoLike](photos: Sequence[P]) -> list[P]:
    """Photos fit for the home page: best camera rank first, then the freshest first."""
    ranked = [(rank, photo) for photo in photos if (rank := _home_rank(photo)) is not None]
    ranked.sort(key=lambda pair: _freshness(pair[1]), reverse=True)
    ranked.sort(key=lambda pair: pair[0])  # stable: freshness order is kept inside a rank
    return [photo for _rank, photo in ranked]


def _pick_home[P: PhotoLike](by_rover: Mapping[str, Sequence[P]], *, trim: bool) -> list[P]:
    """2 per rover, the shortfall filled from the remaining photos, in ``ROVERS`` order."""
    chosen = {rover: list(by_rover.get(rover, ()))[:HOME_PER_ROVER] for rover in ROVERS}
    total = sum(len(items) for items in chosen.values())
    for rover in ROVERS:
        rest = list(by_rover.get(rover, ()))[HOME_PER_ROVER:]
        while rest and total < HOME_TOTAL:
            chosen[rover].append(rest.pop(0))
            total += 1
    if trim and total == HOME_TOTAL - 1:
        # Three photos make a ragged strip: drop the last one of the fullest rover (a tie:
        # the last rover of ``ROVERS``).
        fullest = max(reversed(ROVERS), key=lambda rover: len(chosen[rover]))
        chosen[fullest].pop()
    return [photo for rover in ROVERS for photo in chosen[rover]]


def select_home[P: PhotoLike](by_rover: Mapping[str, Sequence[P]]) -> list[P]:
    """Photos for the home page: only the fit ones (see ``_home_rank``), 2 per rover, up to 4.

    Without any fit photo the older rule applies to all photos (2 per rover, filled up to 4).
    """
    fit = {rover: _fit_for_home(list(by_rover.get(rover, ()))) for rover in ROVERS}
    if any(fit.values()):
        return _pick_home(fit, trim=True)
    return _pick_home(by_rover, trim=False)


def download_candidates[P: PhotoLike](photos: Iterable[P], limit: int) -> list[P]:
    """Photos whose preview should be downloaded: the freshest of a group, if it has none yet.

    Only the groups that would be shown count (the first ``PAGE_PER_ROVER`` of each rover); a
    photo without ``credit`` or a hidden one is never a candidate.
    """
    eligible = [photo for photo in photos if photo.credit.strip() and not photo.is_hidden]
    candidates: list[P] = []
    for items in _by_rover(eligible).values():
        picked = _freshest_per_group(items)[:PAGE_PER_ROVER]
        candidates.extend(photo for photo in picked if not photo.has_preview)
    return candidates[: max(limit, 0)]
