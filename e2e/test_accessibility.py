"""axe-core: no serious/critical violations on the home page."""

import pytest

from pages.home_page import HomePage

WIDTHS = {"mobile-360": (360, 740), "desktop-1280": (1280, 800)}


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", WIDTHS.values(), ids=WIDTHS.keys())
@pytest.mark.parametrize("lang", ["sr", "en"])
def test_home_has_no_serious_a11y_violations(
    page, assert_no_serious_a11y_violations, lang, size, scheme
):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.emulate_media(color_scheme=scheme)
    HomePage(page).open(lang)
    assert_no_serious_a11y_violations()
