"""`srcset` and `sizes` of Mars photos (audit-P2 refinement, AC-A8).

A frame with both previews offers the browser the small copy and the main one with their real
widths (`photo.image_small_width` is the width of the small copy, `photo.width` of the main one).
A frame without the small copy has no `srcset`, so the browser takes the main file.
"""

from __future__ import annotations

import re

import pytest

from apps.mars.models import MarsPhoto
from tests.html_helpers import Node, parse
from tests.mars_factories import C, P, make_photo

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures(
        "freeze_mars_now", "no_site_url", "mars_public_url_unset", "isolated_media", "forecast_mock"
    ),
]

PAGE = "/{lang}/mars/"
HOME = "/{lang}/"
PAGES = [PAGE, HOME]
IDS = ["page", "home"]


def _photo_images(client, template: str, lang: str = "sr") -> list[Node]:
    response = client.get(template.format(lang=lang))
    assert response.status_code == 200
    root = parse(response.content.decode())
    return [n for n in root.find_all(tag="img") if "mars-photo-img" in (n.get("class") or "")]


def _resize(photo: MarsPhoto, width: int, height: int) -> None:
    MarsPhoto.objects.filter(pk=photo.pk).update(preview_width=width, preview_height=height)


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_photo_with_both_previews_gets_srcset_with_the_real_widths(client, template):
    photo = make_photo(1, P, small=True)  # 800 x 600 -> the small copy is 400 x 300

    (img,) = _photo_images(client, template)

    assert img.get("srcset") == f"{photo.preview_small.url} 400w, {photo.preview.url} 800w"
    assert img.get("src") == photo.preview.url
    assert img.get("width") == "800"


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_portrait_photo_srcset_uses_widths_smaller_than_800_and_400(client, template):
    photo = make_photo(1, P, small=True)
    _resize(photo, 450, 900)  # the main copy is 450 wide, the small one 225 x 450 -> 200 x 400

    (img,) = _photo_images(client, template)

    assert img.get("srcset") == f"{photo.preview_small.url} 200w, {photo.preview.url} 450w"
    assert img.get("width") == "450"


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_small_picture_srcset_does_not_claim_a_width_beyond_the_main_copy(client, template):
    photo = make_photo(1, P, small=True)
    _resize(photo, 300, 200)  # never enlarged: the small copy is as wide as the main one

    (img,) = _photo_images(client, template)

    assert img.get("srcset") == f"{photo.preview_small.url} 300w, {photo.preview.url} 300w"


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_photo_without_the_small_copy_has_no_srcset_and_no_sizes(client, template):
    photo = make_photo(1, P, small=False)

    (img,) = _photo_images(client, template)

    assert img.get("src") == photo.preview.url
    assert img.get("srcset") is None
    assert img.get("sizes") is None


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_srcset_is_per_photo_when_only_some_photos_have_the_small_copy(client, template):
    with_small = make_photo(1, P, small=True, sol=2032)
    without = make_photo(2, C, small=False, sol=4000, camera_code="MARDI")

    images = {n.get("src"): n for n in _photo_images(client, template)}

    assert images[with_small.preview.url].get("srcset")
    assert images[without.preview.url].get("srcset") is None


@pytest.mark.parametrize("template", PAGES, ids=IDS)
def test_photo_with_srcset_has_nonempty_sizes(client, template):
    make_photo(1, P, small=True)

    (img,) = _photo_images(client, template)

    assert (img.get("sizes") or "").strip()
    assert re.search(r"\d", img.get("sizes") or "")


def test_the_only_photo_of_the_first_rover_has_sizes_with_the_page_column_width(client):
    make_photo(1, P, small=True)

    (img,) = _photo_images(client, PAGE)

    assert "48rem" in (img.get("sizes") or "")


def test_photo_among_several_does_not_get_the_single_frame_sizes(client):
    for n in range(1, 4):
        make_photo(n, P, small=True, sol=3000 - n, camera_code=f"CAM{n:02d}")

    images = _photo_images(client, PAGE)

    assert len(images) == 3
    assert all("48rem" not in (img.get("sizes") or "") for img in images)
    assert all((img.get("sizes") or "").strip() for img in images)
