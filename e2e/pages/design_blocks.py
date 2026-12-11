"""Page objects for the blocks of the design pass after the critique (bands, agenda, invitation)."""

from playwright.sync_api import Locator, Page


class InviteStrip:
    """``invite-strip``: the quiet invitation strip (no filled button)."""

    def __init__(self, page: Page, scope: Locator | None = None):
        parent = scope if scope is not None else page
        self.root = parent.get_by_test_id("invite-strip")
        self.when = parent.get_by_test_id("invite-strip-when")
        self.link = parent.get_by_test_id("invite-strip-link")
        self.filled_buttons = self.root.locator(".btn:not(.secondary)")


class HomeBands:
    """The two full-bleed bands of the home page: membership (green) and the Mars strip."""

    def __init__(self, page: Page):
        self.membership = page.get_by_test_id("home-membership")
        self.mars = page.get_by_test_id("mars-strip")


class HomeEventAgenda:
    """The agenda of the home page: ``event-card`` rows with the date column ``event-date``."""

    def __init__(self, page: Page):
        self.root = page.get_by_test_id("home-events")
        self.cards = self.root.get_by_test_id("event-card")

    @staticmethod
    def date_of(card: Locator) -> Locator:
        return card.get_by_test_id("event-date")

    @staticmethod
    def body_of(card: Locator) -> Locator:
        return card.locator(".body")


class FirstVisitBlock:
    """``home-first-visit``: the three steps and the dashed photo frame."""

    def __init__(self, page: Page):
        self.root = page.get_by_test_id("home-first-visit")
        self.steps = self.root.locator("ol.steps")
        self.slot = page.get_by_test_id("first-visit-photo-slot")
        self.caption = self.slot.locator("figcaption")
