"""Page data of the Mars photos: the address of the small preview (audit-P2, R1, AC-A8 data)."""

from __future__ import annotations

import pytest

from apps.mars.services import mars_home, mars_overview
from tests.mars_factories import MARS_NOW, P, make_photo

pytestmark = [
    pytest.mark.integration,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]


def test_overview_photo_with_a_small_preview_has_both_addresses_under_media():
    make_photo(101, P, small=True)

    (rover,) = [r for r in mars_overview(MARS_NOW).rovers if r.photos]
    (photo,) = rover.photos

    assert photo.image_url == "/media/mars/perseverance/101.jpg"
    assert photo.image_small_url == "/media/mars/perseverance/101-400.webp"
    assert (photo.width, photo.height) == (800, 600)  # the sizes are those of the main preview


def test_overview_legacy_photo_without_a_small_preview_has_an_empty_small_address():
    make_photo(101, P)

    (rover,) = [r for r in mars_overview(MARS_NOW).rovers if r.photos]

    assert rover.photos[0].image_url == "/media/mars/perseverance/101.jpg"
    assert rover.photos[0].image_small_url == ""


def test_home_strip_carries_the_small_address_per_photo():
    # F11: only frames of the listed cameras reach the home strip
    make_photo(101, P, camera_code="MCZ_LEFT", small=True)
    make_photo(102, P, camera_code="NAVCAM_LEFT", sol=2031)

    photos = {p.api_id: p for p in mars_home(MARS_NOW).photos}

    assert photos[101].image_small_url == "/media/mars/perseverance/101-400.webp"
    assert photos[102].image_small_url == ""
