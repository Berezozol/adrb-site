"""Audit P2 fixes: responsive Mars photos (AC-A8, AC-A9) and the site icon without 404s (AC-A11).

The rows come from the ORM with real WebP files in the test storage (a full-size preview and a
small one). ``live_server`` serves no media, so ``page.route`` answers ``/media/`` requests with
the bytes read back from that same storage: the browser decodes exactly what the model stored.
Mars API and NASA are never called.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urljoin, urlsplit

import pytest
from playwright.sync_api import expect

from pages.mars_pages import HomeMarsPage, MarsPage

LANDSCAPE = ((800, 600), (400, 300))
PORTRAIT = ((600, 800), (300, 400))
# Three Perseverance rows with both previews and one Curiosity row without a small copy.
FULL_ROWS = [(9101, "perseverance"), (9102, "perseverance"), (9103, "perseverance")]
NO_SMALL_ROW = (9201, "curiosity")
PORTRAIT_ROW = (9301, "perseverance")
SRCSET_PATTERN = re.compile(
    r"^(?P<small>\S+)\s+(?P<small_w>\d+)w,\s*(?P<main>\S+)\s+(?P<main_w>\d+)w$"
)


def webp_bytes(size: tuple[int, int]) -> bytes:
    """A small real WebP generated in memory."""
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", size, (170, 90, 60)).save(buffer, format="WEBP", quality=60)
    return buffer.getvalue()


@dataclass(frozen=True)
class MarsRows:
    """URLs the browser must see, by ``api_id`` (``small`` is empty for the row without it)."""

    main: dict[int, str]
    small: dict[int, str]
    # Real pixel sizes of the stored files, read back from the storage.
    main_size: dict[int, tuple[int, int]]
    small_size: dict[int, tuple[int, int]]


def serve_media_from_storage(target) -> None:
    """Answer ``/media/mars/**`` with the stored file (page or browser context)."""
    from django.core.files.storage import default_storage

    def handle(route) -> None:
        name = urlsplit(route.request.url).path.removeprefix("/media/")
        if not default_storage.exists(name):
            route.fulfill(status=404, body="")
            return
        with default_storage.open(name) as stored:
            route.fulfill(status=200, content_type="image/webp", body=stored.read())

    target.route("**/media/mars/**", handle)


def stored_size(name: str) -> tuple[int, int]:
    """Pixel size of a file in the test storage."""
    from django.core.files.storage import default_storage
    from PIL import Image

    with default_storage.open(name) as stored, Image.open(stored) as image:
        return image.size


def seed_rows() -> MarsRows:
    from django.core.files.base import ContentFile

    from apps.mars.models import MarsPhoto

    now = datetime.now(UTC)
    main: dict[int, str] = {}
    small: dict[int, str] = {}
    main_size: dict[int, tuple[int, int]] = {}
    small_size: dict[int, tuple[int, int]] = {}
    rows = [*FULL_ROWS, NO_SMALL_ROW, PORTRAIT_ROW]
    for index, (api_id, rover) in enumerate(rows):
        main_dims, small_dims = PORTRAIT if (api_id, rover) == PORTRAIT_ROW else LANDSCAPE
        taken_at = now - timedelta(hours=index + 1)
        photo = MarsPhoto(
            api_id=api_id,
            rover=rover,
            sol=2000 - index,
            earth_date=taken_at.date(),
            taken_at=taken_at,
            camera_code=f"CAM_{index}",
            camera_name=f"Camera {index}",
            credit="NASA/JPL-Caltech",
            image_url=f"https://mars.nasa.gov/img/{api_id}_800.jpg",
            full_image_url=f"https://mars.nasa.gov/img/{api_id}.png",
            source_link=f"https://mars.nasa.gov/raw/{api_id}",
            preview_width=main_dims[0],
            preview_height=main_dims[1],
            fetched_at=now - timedelta(minutes=30),
        )
        photo.preview.save(f"{api_id}.webp", ContentFile(webp_bytes(main_dims)), save=False)
        if (api_id, rover) != NO_SMALL_ROW:
            photo.preview_small.save(
                f"{api_id}-400.webp", ContentFile(webp_bytes(small_dims)), save=False
            )
        photo.save()
        main[api_id] = photo.preview.url
        main_size[api_id] = stored_size(photo.preview.name)
        if photo.preview_small:
            small[api_id] = photo.preview_small.url
            small_size[api_id] = stored_size(photo.preview_small.name)
    return MarsRows(main=main, small=small, main_size=main_size, small_size=small_size)


@pytest.fixture
def mars_rows(site_settings, page) -> MarsRows:
    serve_media_from_storage(page)
    return seed_rows()


def img_attrs(card) -> dict[str, str | None]:
    return card.image.evaluate(
        """el => ({
            src: el.getAttribute('src'), srcset: el.getAttribute('srcset'),
            sizes: el.getAttribute('sizes'), loading: el.getAttribute('loading'),
            fetchpriority: el.getAttribute('fetchpriority'),
            width: el.getAttribute('width'), height: el.getAttribute('height')})"""
    )


def path_of(url: str) -> str:
    return urlsplit(url).path


def assert_responsive_card(card, rows: MarsRows) -> None:
    attrs = img_attrs(card)
    api_id = card.api_id
    assert path_of(attrs["src"]) == path_of(rows.main[api_id]), "src is the main preview"
    assert path_of(attrs["src"]).endswith(".webp")
    match = SRCSET_PATTERN.match(attrs["srcset"] or "")
    assert match, f"srcset of {api_id} must be '<small> <w>w, <main> <w>w': {attrs['srcset']!r}"
    assert path_of(match["small"]) == path_of(rows.small[api_id])
    assert path_of(match["main"]) == path_of(rows.main[api_id])
    # The descriptors are the real widths of the stored files.
    assert int(match["small_w"]) == rows.small_size[api_id][0]
    assert int(match["main_w"]) == rows.main_size[api_id][0]
    assert path_of(match["small"]) != path_of(match["main"])
    assert path_of(match["small"]).endswith(".webp")
    assert attrs["sizes"] and attrs["sizes"].strip(), "sizes must not be empty"
    assert (attrs["width"], attrs["height"]) == tuple(map(str, rows.main_size[api_id]))


# --- AC-A8 ------------------------------------------------------------------------------------


def test_mars_page_photos_have_srcset_and_loading_hints(page, mars_rows):
    mars = MarsPage(page).open("sr")
    cards = mars.cards(len(FULL_ROWS) + 2)
    with_small = [card for card in cards if card.api_id in mars_rows.small]
    assert len(with_small) == len(FULL_ROWS) + 1
    for card in with_small:
        assert_responsive_card(card, mars_rows)

    portrait = mars.card(PORTRAIT_ROW[0])
    portrait_srcset = SRCSET_PATTERN.match(img_attrs(portrait)["srcset"] or "")
    assert portrait_srcset, "the portrait frame must have a srcset"
    assert (portrait_srcset["small_w"], portrait_srcset["main_w"]) == ("300", "600")

    without_small = mars.card(NO_SMALL_ROW[0])
    expect(without_small.image).to_have_count(1)
    attrs = img_attrs(without_small)
    assert attrs["srcset"] is None, "no preview_small: no srcset"
    assert path_of(attrs["src"]) == path_of(mars_rows.main[NO_SMALL_ROW[0]])

    first, *rest = cards
    first_attrs = img_attrs(first)
    assert first_attrs["fetchpriority"] == "high"
    assert first_attrs["loading"] != "lazy", "the first frame must not be lazy"
    for card in rest:
        attrs = img_attrs(card)
        assert attrs["loading"] == "lazy", f"frame {card.api_id} must be lazy"
        assert attrs["fetchpriority"] in (None, "auto")


def test_home_strip_photos_have_srcset_and_lazy_loading(page, mars_rows):
    home = HomeMarsPage(page).open("sr")
    expect(home.strip).to_be_visible()
    cards = home.cards(4)
    shown_with_small = [card for card in cards if card.api_id in mars_rows.small]
    assert shown_with_small, "the strip must show frames that have a small preview"
    for card in shown_with_small:
        assert_responsive_card(card, mars_rows)
    for card in cards:
        if card.api_id not in mars_rows.small:
            assert img_attrs(card)["srcset"] is None
    # Below the hero nothing competes for the first paint: everything after the first is lazy.
    for card in cards[1:]:
        assert img_attrs(card)["loading"] == "lazy"


# --- AC-A9 ------------------------------------------------------------------------------------


def test_phone_width_loads_the_small_copies(browser, base_url, mars_rows):
    """375 px at device pixel ratio 1: the browser picks the small file from ``srcset``."""
    context = browser.new_context(
        base_url=base_url, viewport={"width": 375, "height": 740}, device_scale_factor=1
    )
    try:
        phone = context.new_page()
        serve_media_from_storage(phone)
        responses: dict[str, int] = {}
        phone.on(
            "response", lambda response: responses.update({path_of(response.url): response.status})
        )
        mars = MarsPage(phone).open("sr")
        cards = [card for card in mars.cards(len(FULL_ROWS) + 2) if card.api_id in mars_rows.small]
        assert cards
        for card in cards[:2]:
            card.image.scroll_into_view_if_needed()
            expect(card.image).to_have_js_property("complete", True)
            current = card.image.evaluate("el => el.currentSrc")
            small_path = path_of(mars_rows.small[card.api_id])
            assert path_of(current) == small_path, current
            # With ``w`` descriptors naturalWidth is density-corrected, so the small file is
            # checked through the response the browser got for it, not through naturalWidth.
            expect(card.image).not_to_have_js_property("naturalWidth", 0)
            assert responses.get(small_path) == 200, responses
    finally:
        context.close()


# --- AC-A11 -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("page_class", "lang"),
    [(HomeMarsPage, "sr"), (MarsPage, "sr"), (HomeMarsPage, "en")],
    ids=["home-sr", "mars-sr", "home-en"],
)
def test_public_pages_have_no_404_no_console_errors_and_no_htmx(page, mars_rows, page_class, lang):
    not_found: list[str] = []
    console_errors: list[str] = []
    requested: list[str] = []
    page.on("request", lambda request: requested.append(request.url))
    page.on(
        "response",
        lambda response: not_found.append(response.url) if response.status == 404 else None,
    )
    page.on(
        "console",
        lambda message: console_errors.append(message.text) if message.type == "error" else None,
    )
    page.on("pageerror", lambda error: console_errors.append(str(error)))

    site_page = page_class(page).open(lang)
    expect(site_page.root).to_be_visible()
    page.wait_for_load_state("networkidle")

    assert not_found == []
    assert console_errors == []
    assert not [url for url in requested if "htmx" in urlsplit(url).path], "htmx must not load"
    expect(page.locator('meta[name="htmx-config"]')).to_have_count(0)


def test_icon_link_points_to_an_existing_svg(page, mars_rows):
    page.goto("/sr/")
    icon = page.locator('link[rel="icon"][type="image/svg+xml"]')
    expect(icon).to_have_count(1)
    href = icon.get_attribute("href")
    assert href and href.endswith("favicon.svg")
    response = page.request.get(urljoin(page.url, href))
    assert response.status == 200
    assert response.headers["content-type"].split(";")[0] == "image/svg+xml"
    assert "<svg" in response.text()


def test_favicon_ico_redirects_permanently_to_the_svg(page, base_url, settings):
    response = page.request.get(f"{base_url}/favicon.ico", max_redirects=0)
    assert response.status == 301
    location = response.headers["location"]
    # The target is the plain static path, not a hashed copy.
    assert location == settings.STATIC_URL + "img/favicon.svg"
    target = page.request.get(urljoin(f"{base_url}/favicon.ico", location))
    assert target.status == 200
    assert target.headers["content-type"].split(";")[0] == "image/svg+xml"
