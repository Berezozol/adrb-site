"""Mars photos: accepting the Mars API response, the cache, previews, refresh and page data.

Pages read only the database (``mars_overview``, ``mars_home``); the ``refresh_mars`` command
calls ``refresh_mars``. Time is a parameter (``now``), never read from the clock here.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from types import TracebackType
from typing import Protocol, Self
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils.timesince import timesince
from django.utils.translation import gettext

from apps.core.dates import BELGRADE, format_long_date
from apps.core.images import delete_file_after_commit
from apps.core.models import SourceStatus

from .cameras import camera_label
from .models import MarsPhoto, Rover, mars_preview_path, mars_preview_small_path
from .previews import PREVIEW_SMALL_MAX_SIZE, make_preview, make_small_preview
from .selection import (
    HOME_PER_ROVER,
    HOME_TOTAL,
    PAGE_PER_ROVER,
    download_candidates,
    select_display,
    select_home,
)
from .sources.images import ImageDownloader, MarsImageError
from .sources.mars_api import (
    ROVERS,
    MarsApiClient,
    MarsApiContractError,
    MarsApiError,
    MarsApiPhoto,
    MarsApiPhotoPage,
    MarsApiRateLimited,
    photo_page_url,
)

logger = logging.getLogger(__name__)

__all__ = [
    "HOME_PER_ROVER",
    "HOME_TOTAL",
    "IMAGES_SOURCE",
    "PAGE_PER_ROVER",
    "PREVIEW_DOWNLOADS_PER_RUN",
    "REFRESH_INTERVAL",
    "SOURCE",
    "AcceptedPhoto",
    "MarsHome",
    "MarsOverview",
    "PhotoView",
    "RefreshReport",
    "RoverFreshness",
    "RoverPhotos",
    "StoreResult",
    "accept_photos",
    "mars_home",
    "mars_overview",
    "refresh_mars",
    "rover_freshness",
    "store_rover_photos",
]

SOURCE = "mars"
IMAGES_SOURCE = "mars-images"
REFRESH_INTERVAL = timedelta(hours=3)
PREVIEW_DOWNLOADS_PER_RUN = 24

# Column limits of MarsPhoto: longer values from foreign data are cut or the photo is dropped.
_URL_MAX = 1000
_CREDIT_MAX = 300
_CAMERA_CODE_MAX = 40
_CAMERA_NAME_MAX = 200
_INT_MAX = 2_147_483_647  # PostgreSQL integer; api_id and sol are stored in such columns


def _is_plain_https(url: str) -> bool:
    """An ``https://`` address of at most 1000 characters without login and password."""
    if not url.startswith("https://") or len(url) > _URL_MAX:
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.username is None and parts.password is None


# --- Accepting the response --------------------------------------------------


@dataclass(frozen=True, slots=True)
class AcceptedPhoto:
    """A frame of the Mars API response that passed the site's rules, ready to be stored."""

    api_id: int
    rover: str
    sol: int
    earth_date: date
    taken_at: datetime
    camera_code: str
    camera_name: str
    credit: str
    preview_source: str  # images.medium -> images.large -> img_src
    full_image_url: str
    source_link: str


def _preview_source(photo: MarsApiPhoto) -> str:
    for candidate in (photo.images.medium, photo.images.large, photo.img_src):
        if candidate is not None:
            return candidate
    return photo.img_src  # pragma: no cover - img_src is always a string


def accept_photos(rover: str, page: MarsApiPhotoPage) -> list[AcceptedPhoto]:
    """Apply the site's rules to a Mars API page (6.3.1 of the stage-5 specification).

    A frame of another rover or a sample type other than ``full`` breaks the contract for the
    whole response. Frames without ``credit`` or without ``https`` picture addresses are dropped.
    """
    for photo in page.items:
        if photo.rover != rover or photo.sample_type != "full":
            raise MarsApiContractError(
                f"photo {photo.id}: expected rover {rover!r} and sample_type 'full', "
                f"got {photo.rover!r} and {photo.sample_type!r}",
                status=200,
            )
    accepted: list[AcceptedPhoto] = []
    seen: set[int] = set()
    for photo in page.items:
        credit = (photo.credit or "").strip()
        source = _preview_source(photo)
        if not credit or len(credit) > _CREDIT_MAX or photo.id in seen:
            continue
        if len(photo.camera.code) > _CAMERA_CODE_MAX:
            continue
        if photo.id > _INT_MAX or photo.sol > _INT_MAX:
            continue
        if not (_is_plain_https(source) and _is_plain_https(photo.img_src)):
            continue
        link = photo.source_link or ""
        if not link.startswith(("https://", "http://")) or len(link) > _URL_MAX:
            link = ""
        seen.add(photo.id)
        accepted.append(
            AcceptedPhoto(
                api_id=photo.id,
                rover=rover,
                sol=photo.sol,
                earth_date=photo.earth_date,
                taken_at=photo.taken_at,
                camera_code=photo.camera.code,
                camera_name=photo.camera.name[:_CAMERA_NAME_MAX],
                credit=credit,
                preview_source=source,
                full_image_url=photo.img_src,
                source_link=link,
            )
        )
    return accepted


# --- Storage -----------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class StoreResult:
    created: int
    updated: int
    removed: int


_UPDATED_FIELDS = (
    "rover",
    "sol",
    "earth_date",
    "taken_at",
    "camera_code",
    "camera_name",
    "credit",
    "image_url",
    "full_image_url",
    "source_link",
    "preview",
    "preview_small",
    "preview_width",
    "preview_height",
    "fetched_at",
)


def store_rover_photos(rover: str, photos: list[AcceptedPhoto], now: datetime) -> StoreResult:
    """Make the cached set of the rover equal to ``photos`` (one transaction).

    Upsert by ``api_id``: ``is_hidden`` and the preview are kept (the preview is dropped when the
    source address changed); photos of the rover that are not in ``photos`` are deleted together
    with their preview files. ``photos`` must not be empty (an empty response keeps the cache).
    """
    with transaction.atomic():
        ids = [photo.api_id for photo in photos]
        existing = {row.api_id: row for row in MarsPhoto.objects.filter(api_id__in=ids)}
        to_create: list[MarsPhoto] = []
        to_update: list[MarsPhoto] = []
        for photo in photos:
            row = existing.get(photo.api_id)
            if row is None:
                row = MarsPhoto(api_id=photo.api_id)
                to_create.append(row)
            else:
                to_update.append(row)
                if row.image_url != photo.preview_source:
                    delete_file_after_commit(row.preview.storage, row.preview.name or "")
                    delete_file_after_commit(
                        row.preview_small.storage, row.preview_small.name or ""
                    )
                    row.preview = ""
                    row.preview_small = ""
                    row.preview_width = None
                    row.preview_height = None
            row.rover = photo.rover
            row.sol = photo.sol
            row.earth_date = photo.earth_date
            row.taken_at = photo.taken_at
            row.camera_code = photo.camera_code
            row.camera_name = photo.camera_name
            row.credit = photo.credit
            row.image_url = photo.preview_source
            row.full_image_url = photo.full_image_url
            row.source_link = photo.source_link
            row.fetched_at = now
        MarsPhoto.objects.bulk_create(to_create)
        MarsPhoto.objects.bulk_update(to_update, list(_UPDATED_FIELDS))
        # Queryset delete sends post_delete per row: the preview files go after the commit.
        stale = MarsPhoto.objects.filter(rover=rover).exclude(api_id__in=ids)
        removed = stale.count()
        stale.delete()
    return StoreResult(created=len(to_create), updated=len(to_update), removed=removed)


# --- Refresh -----------------------------------------------------------------


@dataclass(slots=True)
class RefreshReport:
    """Outcome of one run: stdout lines and errors (any error makes the command fail)."""

    lines: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    previews_downloaded: int = 0
    previews_failed: int = 0
    previews_small_built: int = 0
    previews_small_failed: int = 0


class _Downloader(Protocol):
    def fetch(self, url: str) -> bytes: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...


def refresh_mars(
    now: datetime,
    *,
    client_factory: Callable[[], MarsApiClient] = MarsApiClient.from_settings,
    downloader_factory: Callable[[], _Downloader] = ImageDownloader.from_settings,
) -> RefreshReport:
    """Fetch the newest photos of both rovers, store them, then download missing previews.

    Must not be called inside an outer ``atomic`` block: each rover is stored in its own
    transaction and the preview files of removed photos are deleted on commit.
    """
    report = RefreshReport()
    try:
        client = client_factory()
    except ImproperlyConfigured as exc:
        message = f"ImproperlyConfigured: {exc}"
        SourceStatus.record_failure(SOURCE, REFRESH_INTERVAL, now, message)
        report.errors.append(message)
        return report

    rate_limited = False
    with client:
        for rover in ROVERS:
            if rate_limited:
                report.lines.append(f"{rover}: skipped after 429")
                report.errors.append(f"{rover}: skipped after 429")
                continue
            try:
                page = client.recent_full_photos(rover)
                accepted = accept_photos(rover, page)
                if not accepted:
                    report.lines.append(f"{rover}: {len(page.items)} received, cache kept")
                    continue
                result = store_rover_photos(rover, accepted, now)
            except Exception as exc:
                if isinstance(exc, MarsApiRateLimited):
                    rate_limited = True
                if not isinstance(exc, MarsApiError):
                    logger.exception("Mars refresh of %s failed", rover)
                text = exc.message if isinstance(exc, MarsApiError) else str(exc)
                report.lines.append(f"{rover}: error {type(exc).__name__}: {text}")
                report.errors.append(f"{type(exc).__name__}: {rover}: {text}")
                continue
            report.lines.append(
                f"{rover}: {len(page.items)} received, {len(accepted)} accepted "
                f"({result.created} new, {result.updated} updated, {result.removed} removed)"
            )

    if report.errors:
        SourceStatus.record_failure(SOURCE, REFRESH_INTERVAL, now, "; ".join(report.errors))
    else:
        SourceStatus.record_success(SOURCE, REFRESH_INTERVAL, now)

    _download_previews(now, downloader_factory, report)
    build_missing_small_previews(report)
    return report


def _download_previews(
    now: datetime, downloader_factory: Callable[[], _Downloader], report: RefreshReport
) -> None:
    candidates = download_candidates(list(MarsPhoto.objects.all()), PREVIEW_DOWNLOADS_PER_RUN)
    failures: list[str] = []
    downloaded = 0
    if candidates:
        with downloader_factory() as downloader:
            for photo in candidates:
                try:
                    _store_preview(photo, downloader)
                except Exception as exc:
                    if not isinstance(exc, MarsImageError):
                        logger.exception("Preview of Mars photo %s failed", photo.api_id)
                    text = exc.message if isinstance(exc, MarsImageError) else str(exc)
                    failures.append(f"{photo.api_id}: {text}")
                else:
                    downloaded += 1
    report.previews_downloaded = downloaded
    report.previews_failed = len(failures)
    report.lines.append(f"previews: {downloaded} downloaded, {len(failures)} failed")
    if failures:
        message = (
            f"MarsImageError: {len(failures)} of {len(candidates)} previews failed; "
            f"first: {failures[0]}"
        )
        SourceStatus.record_failure(IMAGES_SOURCE, REFRESH_INTERVAL, now, message)
        report.errors.append(message)
    else:
        SourceStatus.record_success(IMAGES_SOURCE, REFRESH_INTERVAL, now)


def _store_preview(photo: MarsPhoto, downloader: _Downloader) -> None:
    """Download, shrink and save both previews of one photo (files first, then the row)."""
    previews = make_preview(downloader.fetch(photo.image_url))
    storage = photo.preview.storage
    path = mars_preview_path(photo, "")
    small_path = mars_preview_small_path(photo, "")
    for stale in (path, small_path):
        if storage.exists(stale):
            storage.delete(stale)
    saved: list[str] = []
    try:
        for wanted, content in (
            (path, previews.main.content),
            (small_path, previews.small.content),
        ):
            name = storage.save(wanted, ContentFile(content))
            saved.append(name)
            if name != wanted:
                raise OSError(f"preview was stored as {name!r}, not {wanted!r}")
        photo.preview = path
        photo.preview_small = small_path
        photo.preview_width = previews.main.width
        photo.preview_height = previews.main.height
        photo.save(update_fields=["preview", "preview_small", "preview_width", "preview_height"])
    except Exception:
        for name in saved:
            storage.delete(name)
        raise


def build_missing_small_previews(report: RefreshReport) -> None:
    """Build ``preview_small`` from the local ``preview`` file for rows that lack it (no network).

    One failing row does not stop the others; failures are counted in the report line and logged.
    """
    built = 0
    failed = 0
    for photo in MarsPhoto.objects.exclude(preview="").filter(preview_small=""):
        try:
            _store_small_preview(photo)
        except (MarsImageError, OSError) as exc:
            logger.warning("Small preview of Mars photo %s failed: %s", photo.api_id, exc)
            failed += 1
        except Exception:
            logger.exception("Small preview of Mars photo %s failed", photo.api_id)
            failed += 1
        else:
            built += 1
    report.previews_small_built = built
    report.previews_small_failed = failed
    report.lines.append(f"previews_small: {built} built, {failed} failed")


def _store_small_preview(photo: MarsPhoto) -> None:
    storage = photo.preview.storage
    with storage.open(photo.preview.name or "", "rb") as source:
        small = make_small_preview(source.read())
    path = mars_preview_small_path(photo, "")
    if storage.exists(path):
        storage.delete(path)
    saved = storage.save(path, ContentFile(small.content))
    try:
        if saved != path:
            raise OSError(f"small preview was stored as {saved!r}, not {path!r}")
        photo.preview_small = saved
        photo.save(update_fields=["preview_small"])
    except Exception:
        storage.delete(saved)
        raise


# --- Page data ---------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PhotoView:
    api_id: int
    rover: str
    rover_label: str
    sol: int
    sol_label: str
    taken_at: datetime  # aware, Europe/Belgrade
    date_label: str
    datetime_label: str
    camera_code: str
    camera_name: str
    camera_label: str  # human caption by camera code (apps.mars.cameras)
    credit: str
    image_url: str
    image_small_url: str  # "" when there is no small preview
    image_small_width: int  # real width of the small copy; 0 when there is none
    width: int
    height: int
    alt: str
    mars_api_url: str  # "" when no Mars API address is configured
    nasa_url: str  # "" when the photo has no http(s) source link


@dataclass(frozen=True, slots=True)
class RoverFreshness:
    rover: str
    rover_label: str
    fetched_at: datetime | None
    state: str  # fresh | stale | missing
    text: str


@dataclass(frozen=True, slots=True)
class RoverPhotos:
    rover: str
    rover_label: str
    photos: tuple[PhotoView, ...]
    freshness: RoverFreshness


@dataclass(frozen=True, slots=True)
class MarsOverview:
    rovers: tuple[RoverPhotos, ...]
    is_empty: bool
    has_stale: bool


@dataclass(frozen=True, slots=True)
class MarsHome:
    photos: tuple[PhotoView, ...]
    freshness: tuple[RoverFreshness, ...]
    is_empty: bool
    has_stale: bool


def _rover_label(rover: str) -> str:
    return str(Rover(rover).label)


def rover_freshness(rover: str, fetched_at: datetime | None, now: datetime) -> RoverFreshness:
    """Freshness of a rover's photos: stale if older than 3 refresh intervals (strictly)."""
    label = _rover_label(rover)
    if fetched_at is None:
        text = gettext("%(rover)s: no photos yet") % {"rover": label}
        return RoverFreshness(rover, label, None, "missing", text)
    limit = SourceStatus.STALE_FACTOR * REFRESH_INTERVAL
    state = "stale" if now - fetched_at > limit else "fresh"
    text = gettext("%(rover)s: updated %(age)s ago") % {
        "rover": label,
        "age": timesince(fetched_at, now, depth=1),
    }
    return RoverFreshness(rover, label, fetched_at, state, text)


def _mars_api_base() -> str:
    """Address for visitor links: the public one, else the base one only if it is https."""
    public = str(settings.MARS_API_PUBLIC_URL or "")
    if public:
        return public
    base = str(settings.MARS_API_BASE_URL or "")
    return base if base.startswith("https://") else ""


def _small_width(photo: MarsPhoto) -> int:
    """Width of the small copy: the main preview scaled to fit 400 px (never enlarged)."""
    width = photo.preview_width or 0
    height = photo.preview_height or 0
    if not width or not height:
        return 0
    return max(1, round(width * min(1, PREVIEW_SMALL_MAX_SIZE / max(width, height))))


def _photo_view(photo: MarsPhoto, api_base: str) -> PhotoView:
    taken = photo.taken_at.astimezone(BELGRADE)
    date_label = format_long_date(taken.date())
    label = _rover_label(photo.rover)
    cam_label = camera_label(photo.camera_code, photo.camera_name)
    return PhotoView(
        api_id=photo.api_id,
        rover=photo.rover,
        rover_label=label,
        sol=photo.sol,
        sol_label=gettext("Sol %(sol)s") % {"sol": photo.sol},
        taken_at=taken,
        date_label=date_label,
        datetime_label=f"{date_label}, {taken:%H:%M}",
        camera_code=photo.camera_code,
        camera_name=photo.camera_name,
        camera_label=cam_label,
        credit=photo.credit,
        image_url=photo.preview.url,
        image_small_url=photo.preview_small.url if photo.preview_small else "",
        image_small_width=_small_width(photo) if photo.preview_small else 0,
        width=photo.preview_width or 0,
        height=photo.preview_height or 0,
        alt=gettext("%(rover)s rover, sol %(sol)s, %(camera)s")
        % {"rover": label, "sol": photo.sol, "camera": cam_label},
        mars_api_url=photo_page_url(api_base, photo.api_id) if api_base else "",
        nasa_url=photo.nasa_url,
    )


def _freshness_by_rover(rows: list[MarsPhoto], now: datetime) -> dict[str, RoverFreshness]:
    latest: dict[str, datetime] = {}
    for row in rows:
        if row.rover not in latest or row.fetched_at > latest[row.rover]:
            latest[row.rover] = row.fetched_at
    return {rover: rover_freshness(rover, latest.get(rover), now) for rover in ROVERS}


def mars_overview(now: datetime) -> MarsOverview:
    """Data of the "Mars today" page: the newest photo of each camera, by rover (one query)."""
    rows = list(MarsPhoto.objects.all())
    display = select_display(rows)
    freshness = _freshness_by_rover(rows, now)
    api_base = _mars_api_base()
    rovers = tuple(
        RoverPhotos(
            rover=rover,
            rover_label=_rover_label(rover),
            photos=tuple(_photo_view(p, api_base) for p in display[rover][:PAGE_PER_ROVER]),
            freshness=freshness[rover],
        )
        for rover in ROVERS
    )
    return MarsOverview(
        rovers=rovers,
        is_empty=not any(item.photos for item in rovers),
        has_stale=any(item.freshness.state == "stale" for item in rovers),
    )


def mars_home(now: datetime) -> MarsHome:
    """Data of the home page strip: up to 4 photos, 2 per rover (one query)."""
    rows = list(MarsPhoto.objects.all())
    display = {rover: items[:PAGE_PER_ROVER] for rover, items in select_display(rows).items()}
    freshness = _freshness_by_rover(rows, now)
    api_base = _mars_api_base()
    photos = tuple(_photo_view(p, api_base) for p in select_home(display))
    return MarsHome(
        photos=photos,
        freshness=tuple(freshness[rover] for rover in ROVERS),
        is_empty=not photos,
        has_stale=any(item.state == "stale" for item in freshness.values()),
    )
