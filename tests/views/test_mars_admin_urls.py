"""URL fields on the `MarsPhoto` change page are links only for http/https (stage 9 rest, AC-20)."""

from __future__ import annotations

import pytest

from tests.mars_factories import make_photo

pytestmark = [
    pytest.mark.views,
    pytest.mark.django_db,
    pytest.mark.usefixtures("isolated_media"),
]

JS = "javascript:alert(1)"
DATA = "data:text/html,<script>alert(1)</script>"


def _change_page(admin_client, photo) -> str:
    response = admin_client.get(f"/admin/mars/marsphoto/{photo.pk}/change/")
    assert response.status_code == 200
    return response.content.decode()


def test_change_page_dangerous_schemes_are_text_not_links(admin_client):
    photo = make_photo(1)
    type(photo).objects.filter(pk=photo.pk).update(
        source_link=JS, full_image_url=DATA, image_url="vbscript:msgbox(1)"
    )

    content = _change_page(admin_client, photo)

    for prefix in ("javascript:", "data:", "vbscript:"):
        assert f'href="{prefix}' not in content.lower()
    assert "javascript:alert(1)" in content  # the value is still visible as text
    assert "data:text/html,&lt;script&gt;alert(1)&lt;/script&gt;" in content
    assert "<script>alert(1)</script>" not in content


def test_change_page_https_values_are_links_that_open_safely(admin_client):
    photo = make_photo(2)
    type(photo).objects.filter(pk=photo.pk).update(source_link="https://mars.nasa.gov/raw/2")

    content = _change_page(admin_client, photo)

    assert (
        '<a href="https://mars.nasa.gov/raw/2" rel="noopener noreferrer" target="_blank">'
        "https://mars.nasa.gov/raw/2</a>"
    ) in content
