"""Admin screenshots for visual review (AC-21); skipped unless ``E2E_SCREENSHOTS_DIR`` is set.

``E2E_SCREENSHOTS_DIR=/tmp/adrb-shots python -m pytest e2e/test_admin_screens.py`` writes 24 PNG:
6 pages x 2 themes x 2 widths, language ``sr``. Nothing is asserted beyond the page being
rendered in the requested theme: the pictures are for a human (and for the volunteer guide).
"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

from pages.admin_pages import AdminLoginPage, expect_admin_theme, use_admin_theme

SCREENSHOTS_DIR = os.environ.get("E2E_SCREENSHOTS_DIR")

pytestmark = pytest.mark.skipif(not SCREENSHOTS_DIR, reason="E2E_SCREENSHOTS_DIR is not set")

SIZES = {"360": {"width": 360, "height": 740}, "1280": {"width": 1280, "height": 800}}
# name -> (url name, which row of ``admin_content`` it opens or None, needs sign-in)
SCREENS = {
    "login": ("admin:login", None, False),
    "index": ("admin:index", None, True),
    "event-list": ("admin:events_event_changelist", None, True),
    "event-form": ("admin:events_event_change", "event_pk", True),
    "post-form": ("admin:blog_post_change", "post_pk", True),
    "person-form": ("admin:society_person_change", "person_with_photo_pk", True),
}


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES, ids=SIZES.keys())
@pytest.mark.parametrize("name", SCREENS)
def test_admin_screenshot(page, volunteer, admin_content, name, size, theme):
    from django.urls import reverse

    url_name, row, signed_in = SCREENS[name]
    args = (getattr(admin_content, row),) if row else None
    page.set_viewport_size(SIZES[size])
    use_admin_theme(page, theme)
    if signed_in:
        AdminLoginPage(page).log_in(*volunteer)
    page.goto(reverse(url_name, args=args))
    expect_admin_theme(page, theme)
    expect(page.locator("body")).to_be_visible()
    page.wait_for_load_state("load")
    page.evaluate("document.fonts.ready")
    if row in ("event_pk", "post_pk"):
        expect(page.locator(".ProseMirror[contenteditable='true']").first).to_be_visible()

    target = Path(SCREENSHOTS_DIR) / f"{name}-{theme}-{size}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(target), full_page=True)
