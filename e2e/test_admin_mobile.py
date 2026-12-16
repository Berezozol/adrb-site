"""The admin on a 360 px phone: no horizontal scroll in either theme (AC-15), events (AC-16)."""

import re

import pytest
from playwright.sync_api import expect

from pages.admin_pages import AdminLoginPage, EventChangeForm, expect_admin_theme, use_admin_theme
from pages.events_pages import EventsListPage, belgrade_window

PHONE = {"width": 360, "height": 740}
THEMES = ["light", "dark"]

# name -> (url name, args resolved from the ``admin_content`` fixture or fixed, needs sign-in)
PAGES = {
    "login": ("admin:login", None, False),
    "index": ("admin:index", None, True),
    "historysection-add": ("admin:society_historysection_add", None, True),
    "person-add": ("admin:society_person_add", None, True),
    "telescope-add": ("admin:society_telescope_add", None, True),
    "priceitem-add": ("admin:society_priceitem_add", None, True),
    "openinghours-add": ("admin:society_openinghours_add", None, True),
    "meeting-add": ("admin:society_meeting_add", None, True),
    "event-add": ("admin:events_event_add", None, True),
    "post-add": ("admin:blog_post_add", None, True),
    "tag-add": ("admin:blog_tag_add", None, True),
    "user-add": ("admin:auth_user_add", None, True),
    "sitesettings-change": ("admin:core_sitesettings_change", (1,), True),
    "person-change-with-photo": ("admin:society_person_change", "photo", True),
    "person-list": ("admin:society_person_changelist", None, True),
    "priceitem-list": ("admin:society_priceitem_changelist", None, True),
    "event-list": ("admin:events_event_changelist", None, True),
}


def _scroll_width(page) -> int:
    """``documentElement.scrollWidth`` once fonts and styles are applied."""
    page.wait_for_load_state("load")
    return page.evaluate("document.fonts.ready.then(() => document.documentElement.scrollWidth)")


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("name", PAGES)
def test_admin_page_has_no_horizontal_scroll_on_a_phone(
    page, volunteer, admin_content, name, theme
):
    from django.urls import reverse

    url_name, args, signed_in = PAGES[name]
    if args == "photo":
        args = (admin_content.person_with_photo_pk,)
    page.set_viewport_size(PHONE)
    use_admin_theme(page, theme)
    if signed_in:
        AdminLoginPage(page).log_in(*volunteer)
    page.goto(reverse(url_name, args=args))
    expect_admin_theme(page, theme)

    assert _scroll_width(page) <= PHONE["width"], f"{name} ({theme}) overflows {PHONE['width']} px"


# The sources alert label (``UNFOLD["ENVIRONMENT"]``): the e2e database has no SourceStatus rows,
# so it is always shown. Unfold draws it as a ``span.rounded-default`` inside the user links.
ALERT_TEXT = re.compile("пажњу|attention", re.IGNORECASE)

# For the label: its box in the viewport, and the first ancestor box (with a clipping overflow)
# that does not contain it.
LABEL_GEOMETRY = """(el) => {
  const box = el.getBoundingClientRect();
  const clippers = [];
  for (let p = el.parentElement; p; p = p.parentElement) {
    const style = getComputedStyle(p);
    if ([style.overflow, style.overflowX, style.overflowY].some((v) => v !== 'visible')) {
      const r = p.getBoundingClientRect();
      if (box.top < r.top - 0.5 || box.bottom > r.bottom + 0.5
          || box.left < r.left - 0.5 || box.right > r.right + 0.5) {
        clippers.push({tag: p.tagName, cls: String(p.className).slice(0, 80),
                       top: r.top, bottom: r.bottom, left: r.left, right: r.right});
      }
    }
  }
  return {top: box.top, bottom: box.bottom, left: box.left, right: box.right, clippers};
}"""


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("name", ["index", "person-change-with-photo"])
def test_sources_alert_label_is_whole_on_a_phone(page, volunteer, admin_content, name, theme):
    from django.urls import reverse

    url_name, args, _ = PAGES[name]
    if args == "photo":
        args = (admin_content.person_with_photo_pk,)
    page.set_viewport_size(PHONE)
    use_admin_theme(page, theme)
    AdminLoginPage(page).log_in(*volunteer)
    page.goto(reverse(url_name, args=args))
    expect_admin_theme(page, theme)

    label = page.locator("span.rounded-default").filter(has_text=ALERT_TEXT)
    expect(label).to_have_count(1)
    expect(label).to_be_visible()
    page.evaluate("document.fonts.ready")
    geometry = label.evaluate(LABEL_GEOMETRY)

    where = f"{name} ({theme}): {geometry}"
    assert geometry["top"] >= 0, f"label cut by the top edge, {where}"
    assert geometry["left"] >= 0, f"label cut by the left edge, {where}"
    assert geometry["right"] <= PHONE["width"], f"label cut by the right edge, {where}"
    assert geometry["clippers"] == [], f"label clipped by an ancestor, {where}"
    # What a finger would hit at the top and the bottom of the label is the label itself.
    for y in (geometry["top"] + 1, geometry["bottom"] - 1):
        x = (geometry["left"] + geometry["right"]) / 2
        hit = page.evaluate(
            "([x, y, el]) => { const t = document.elementFromPoint(x, y);"
            " return !!t && (t === el || el.contains(t)); }",
            [x, y, label.element_handle()],
        )
        assert hit, f"label is covered at y={y:.0f}, {where}"


def test_volunteer_creates_an_event_on_a_phone_in_the_dark_theme(page, volunteer):
    page.set_viewport_size(PHONE)
    use_admin_theme(page, "dark")
    start, end = belgrade_window(7)
    AdminLoginPage(page).log_in(*volunteer)
    form = EventChangeForm(page).open_add()
    expect_admin_theme(page, "dark")
    form.fill_event(
        title_sr="Мобилно вече",
        title_en="Mobile evening",
        start=start,
        end=end,
        description_sr="Створено са телефона.",
    )
    form.save()

    from apps.events.models import Event

    assert Event.objects.filter(title_sr="Мобилно вече", status="published").count() == 1
    cards = EventsListPage(page).open("sr").cards
    expect(cards.filter(has_text="Мобилно вече")).to_have_count(1)
