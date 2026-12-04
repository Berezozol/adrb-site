"""Builders for stage R4 tests: observation posts, photos, members with a role, admin payloads.

Images are generated with Pillow in memory (no files, no network). The clock of these tests is
`OBSERVATION_NOW` (Saturday 2026-12-05 22:00 in Belgrade); see the `freeze_observation_now` fixture.
"""

from __future__ import annotations

import io
from datetime import UTC, date, datetime
from typing import Any

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from tests.blog_factories import make_post
from tests.sky_factories import make_night, make_record

OBSERVATION_NOW = datetime(2026, 12, 5, 21, 0, tzinfo=UTC)
NIGHT = date(2026, 11, 28)  # a Saturday, in the range of the sky tables
PHOTO_PREFIX = "observation_photos"


def png_bytes(size: tuple[int, int] = (10, 8)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (30, 60, 200)).save(buffer, format="PNG")
    return buffer.getvalue()


def jpeg_with_exif_bytes(size: tuple[int, int] = (8, 10), orientation: int = 6) -> bytes:
    """A JPEG with camera tags, GPS and an orientation tag (6 = rotate 90 degrees clockwise)."""
    exif = Image.Exif()
    exif[0x010F] = "TestCamCo"
    exif[0x0110] = "TestCam 9000"
    exif[0x0112] = orientation
    gps = exif.get_ifd(0x8825)
    gps[1] = "N"
    gps[2] = (44.0, 49.0, 24.0)
    gps[3] = "E"
    gps[4] = (20.0, 27.0, 1.0)
    buffer = io.BytesIO()
    Image.new("RGB", size, (10, 120, 200)).save(buffer, format="JPEG", exif=exif.tobytes())
    return buffer.getvalue()


def make_member(
    username: str = "petar",
    first_name: str = "Петар",
    last_name: str = "Петровић",
    role_sr: str = "члан друштва",
    role_en: str = "society member",
    **kwargs: Any,
):
    """A user with a name and (if a role is given) a `core.UserProfile`."""
    from apps.core.models import UserProfile

    user = get_user_model().objects.create_user(
        username, f"{username}@adrb.test", "pw-for-tests-only", first_name=first_name,
        last_name=last_name, **kwargs,
    )  # fmt: skip
    if role_sr or role_en:
        UserProfile.objects.create(user=user, role_sr=role_sr, role_en=role_en)
    return user


def make_observation(night: date | None = NIGHT, **kwargs: Any):
    """A visible post of an observing night (a blog post)."""
    fields: dict[str, Any] = {
        "title_sr": "Посматрање Месеца",
        "title_en": "Observing the Moon",
        "kind": "blog",
        "observed_night": night,
    }
    fields.update(kwargs)
    return make_post(**fields)


def make_photo(post: Any, *, size: tuple[int, int] = (10, 8), fmt: str = "png", **kwargs: Any):
    """An `ObservationPhoto` with a real image; returns the saved instance."""
    from apps.blog.models import ObservationPhoto

    data = png_bytes(size) if fmt == "png" else jpeg_with_exif_bytes(size)
    photo = ObservationPhoto(
        post=post,
        alt_sr=kwargs.pop("alt_sr", "Месец кроз телескоп"),
        alt_en=kwargs.pop("alt_en", "The Moon through a telescope"),
        credit_sr=kwargs.pop("credit_sr", "Марко Марковић"),
        credit_en=kwargs.pop("credit_en", "Marko Marković"),
        **kwargs,
    )
    # An uncommitted upload, as the admin gives it: `save()` re-encodes it without metadata.
    photo.image = SimpleUploadedFile(f"shot.{fmt}", data)
    photo.save()
    return photo


def make_sky_and_forecast(
    night: date = NIGHT, *, verdict: str = "no_go", reasons: list[dict] | None = None, **record
):
    """The sky of `night` (N1 shifted) and a forecast record (window 18:00-21:00 Belgrade)."""
    make_night(night)
    return make_forecast_record(night, verdict=verdict, reasons=reasons, **record)


def make_forecast_record(night: date, *, reasons: list[dict] | None = None, **overrides: Any):
    """A `ForecastRecord` of a winter night: window 18:00-21:00 Belgrade (17:00-20:00Z)."""
    start = datetime(night.year, night.month, night.day, 17, 0, tzinfo=UTC)
    fields: dict[str, Any] = {
        "window_start": start,
        "window_end": datetime(night.year, night.month, night.day, 20, 0, tzinfo=UTC),
        "verdict": "no_go",
        "reasons": reasons
        if reasons is not None
        else [{"code": "cloudy", "cloud": 85, "wind": None, "source": "Open-Meteo"}],
        "computed_at": datetime(night.year, night.month, night.day, 16, 40, tzinfo=UTC),
        "open_meteo_fetched_at": datetime(night.year, night.month, night.day, 16, 40, tzinfo=UTC),
        "seventimer_fetched_at": datetime(night.year, night.month, night.day, 16, 39, tzinfo=UTC),
    }
    fields.update(overrides)
    return make_record(night, **fields)


# --- admin payloads ---------------------------------------------------------------------------


def photo_upload(name: str = "shot.png", size: tuple[int, int] = (10, 8)) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, png_bytes(size), "image/png")


def photo_form(index: int, **overrides: Any) -> dict[str, Any]:
    """Fields of one new inline photo form."""
    data: dict[str, Any] = {
        f"{PHOTO_PREFIX}-{index}-id": "",
        f"{PHOTO_PREFIX}-{index}-post": "",
        f"{PHOTO_PREFIX}-{index}-image": photo_upload(),
        f"{PHOTO_PREFIX}-{index}-caption_sr": "",
        f"{PHOTO_PREFIX}-{index}-caption_en": "",
        f"{PHOTO_PREFIX}-{index}-alt_sr": "Месец у телескопу",
        f"{PHOTO_PREFIX}-{index}-alt_en": "",
        f"{PHOTO_PREFIX}-{index}-credit_sr": "Марко Марковић",
        f"{PHOTO_PREFIX}-{index}-credit_en": "",
        f"{PHOTO_PREFIX}-{index}-sort_order": str(index),
    }
    data.update({f"{PHOTO_PREFIX}-{index}-{k}": v for k, v in overrides.items()})
    return data


def management_form(total: int, initial: int = 0) -> dict[str, Any]:
    return {
        f"{PHOTO_PREFIX}-TOTAL_FORMS": str(total),
        f"{PHOTO_PREFIX}-INITIAL_FORMS": str(initial),
        f"{PHOTO_PREFIX}-MIN_NUM_FORMS": "0",
        f"{PHOTO_PREFIX}-MAX_NUM_FORMS": "12",
    }


def post_payload(photos: list[dict[str, Any]] | None = None, **overrides: Any) -> dict[str, Any]:
    """POST data of the admin form of a post with `photos` new inline forms (default: none)."""
    data: dict[str, Any] = {
        "title_sr": "Посматрање Месеца",
        "title_en": "Observing the Moon",
        "slug": "",
        "kind": "blog",
        "status": "published",
        "published_at_0": "2026-12-01",
        "published_at_1": "10:00:00",
        "author": "",
        "author_name_sr": "",
        "author_name_en": "",
        "observed_night": "",
        "excerpt_sr": "",
        "excerpt_en": "",
        "body_sr": "<p>Текст</p>",
        "body_en": "",
        "cover_alt_sr": "",
        "cover_alt_en": "",
    }
    forms = photos or []
    data.update(management_form(len(forms)))
    for form in forms:
        data.update(form)
    data.update(overrides)
    return data
