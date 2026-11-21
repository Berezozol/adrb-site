"""Live Mars API checks (stage 1 AC-15). Run only via /mars-contract.

Enabled by MARS_API_LIVE_BASE_URL; otherwise skipped. Marked contract_live only (not contract),
so they never run in CI. Budget per run: 3 requests inside the rate limit (2 photo pages, 1 error
probe) plus 1 HTML page outside it.
"""

from __future__ import annotations

import os

import httpx
import pytest

from apps.mars.sources.mars_api import (
    ROVERS,
    MarsApiClient,
    MarsApiPhotoPage,
    MarsApiRequestError,
)
from tests.contract.helpers import assert_full_photo_page_properties

LIVE_BASE_URL = os.environ.get("MARS_API_LIVE_BASE_URL", "").strip()
LIVE_USER_AGENT = "adrb-site/contract-live"

pytestmark = [
    pytest.mark.contract_live,
    pytest.mark.skipif(not LIVE_BASE_URL, reason="MARS_API_LIVE_BASE_URL not set"),
]


@pytest.fixture(scope="module")
def live_client():
    with MarsApiClient(LIVE_BASE_URL, user_agent=LIVE_USER_AGENT) as client:
        yield client


@pytest.fixture(scope="module")
def live_pages(live_client) -> dict[str, MarsApiPhotoPage]:
    """One request per rover for the whole module (keeps within the rate limit)."""
    return {rover: live_client.recent_full_photos(rover) for rover in ROVERS}


@pytest.mark.parametrize("rover", ROVERS)
def test_live_recent_full_photos_returns_photos_satisfying_contract(rover, live_pages):
    page = live_pages[rover]

    assert page.total >= len(page.items) >= 1
    assert_full_photo_page_properties(page, rover)


def test_live_unknown_rover_returns_rover_not_found(live_client):
    with pytest.raises(MarsApiRequestError) as info:
        live_client._get_json(
            "/api/v2/rovers/notarover/photos", {"sample_type": "full", "per_page": 1}
        )

    assert info.value.status == 404
    assert info.value.code == "rover_not_found"


def test_live_photo_page_is_served_as_html(live_client, live_pages):
    photo = live_pages["perseverance"].items[0]

    response = httpx.get(
        live_client.photo_page_url(photo.id),
        headers={"User-Agent": LIVE_USER_AGENT},
        timeout=10.0,
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
