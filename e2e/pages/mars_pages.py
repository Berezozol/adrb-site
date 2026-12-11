"""Page objects for stage 5: the "Mars today" page, the home strip and one photo card."""

from playwright.sync_api import Locator, Page, expect

from pages.events_pages import PublicPage


class MarsPhotoCard:
    """One ``mars-photo`` figure (page or home strip)."""

    def __init__(self, root: Locator):
        self.root = root
        self.image = root.get_by_test_id("mars-photo-img")
        self.rover = root.get_by_test_id("mars-photo-rover")
        self.sol = root.get_by_test_id("mars-photo-sol")
        self.date = root.get_by_test_id("mars-photo-date")
        self.camera = root.get_by_test_id("mars-photo-camera")
        self.credit = root.get_by_test_id("mars-photo-credit")
        self.mars_api_link = root.get_by_test_id("mars-photo-link")
        self.nasa_link = root.get_by_test_id("mars-photo-nasa-link")

    @property
    def api_id(self) -> int:
        return int(self.root.get_attribute("data-api-id") or "0")

    def expect_image_loaded(self) -> None:
        """The preview is really decoded (lazy images load once scrolled into view)."""
        self.image.scroll_into_view_if_needed()
        expect(self.image).to_have_js_property("naturalWidth", 800)


class MarsBlocks:
    """Locators shared by the Mars page and the home strip; ``scope`` limits them to the block."""

    def _init_mars(self, page: Page, scope: Locator) -> None:
        self.scope = scope
        self.photos = scope.get_by_test_id("mars-photo")
        self.empty = scope.get_by_test_id("mars-empty")
        self.stale_note = scope.get_by_test_id("mars-stale")
        self.stale_icon = self.stale_note.locator("svg use[href='#i-clock']")
        self.empty_next = scope.get_by_test_id("mars-empty-next")
        self.update_items = scope.locator(".mars-updates li")

    def card(self, api_id: int) -> MarsPhotoCard:
        return MarsPhotoCard(
            self.scope.locator(f'[data-testid="mars-photo"][data-api-id="{api_id}"]')
        )

    def cards(self, expected: int) -> list[MarsPhotoCard]:
        expect(self.photos).to_have_count(expected)
        return [MarsPhotoCard(self.photos.nth(i)) for i in range(expected)]

    def photo_ids(self, expected: int) -> list[int]:
        return [card.api_id for card in self.cards(expected)]

    def updated(self, rover: str) -> Locator:
        return self.scope.locator(f'[data-testid="mars-updated"][data-rover="{rover}"]')


class MarsPage(PublicPage, MarsBlocks):
    path_template = "/{lang}/mars/"
    root_testid = "page-mars"

    def __init__(self, page: Page):
        super().__init__(page)
        self._init_mars(page, self.root)
        self.about = page.get_by_test_id("mars-about")
        self.sol_note = page.get_by_test_id("mars-sol-note")
        self.rovers = page.get_by_test_id("mars-rover")

    def rover(self, name: str) -> Locator:
        return self.page.locator(f'[data-testid="mars-rover"][data-rover="{name}"]')

    def photo_list(self, name: str) -> Locator:
        """``ul.mars-photos`` of one rover (carries ``data-count``)."""
        return self.rover(name).locator("ul.mars-photos")

    def rover_photo_ids(self, name: str, expected: int) -> list[int]:
        photos = self.rover(name).get_by_test_id("mars-photo")
        expect(photos).to_have_count(expected)
        return [MarsPhotoCard(photos.nth(i)).api_id for i in range(expected)]


class HomeMarsPage(PublicPage, MarsBlocks):
    """The home page seen through the ``mars-strip`` block."""

    path_template = "/{lang}/"
    root_testid = "home-hero"

    def __init__(self, page: Page):
        super().__init__(page)
        self.strip = page.get_by_test_id("mars-strip")
        self._init_mars(page, self.strip)
        self.link = page.get_by_test_id("mars-link")

    def open_mars_page(self) -> MarsPage:
        self.link.click()
        self.page.wait_for_url(lambda url: url.endswith("/mars/"))
        mars = MarsPage(self.page)
        expect(mars.root).to_be_visible()
        return mars
