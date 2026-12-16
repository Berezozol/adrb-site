"""R5 texts (docs/proposals/2026-12-15-texts-fonts.md, AC-8): every public address in three
languages fits a 360 px phone.

Two checks per address and language: the page does not scroll sideways, and no button, pill,
filter, tag, menu or language link is clipped (its text stays inside its box and the box inside
the viewport). The mobile menu is opened for the second pass, so its links are measured too.
A failure names the element and its text: shorten the string, do not loosen the check.
"""

import pytest
from playwright.sync_api import expect

from pages.events_pages import open_mobile_menu

LANGS = ["sr", "sr-latn", "en"]
MOBILE = {"width": 360, "height": 780}

# Address keys of the 15 public pages of the spec (section 1); ``{lang}`` is filled in per test.
ADDRESSES = [
    "home",
    "blog",
    "observations",
    "post",
    "event",
    "prices",
    "events",
    "archive",
    "contact",
    "mars",
    "sky",
    "about",
    "forecast",
    "schedule",
    "telescopes",
]


@pytest.fixture
def texts_world(polish_world, observation_posts):
    """Every page has something to show: events, a post with a tag, Mars, sky, prices, hours."""
    return polish_world


def path_for(key: str, lang: str, content) -> str:
    base = f"/{lang}/"
    return {
        "home": base,
        "blog": f"{base}blog/",
        "observations": f"{base}blog/posmatranja/",
        "post": f"{base}blog/{content.post_slug}/",
        "event": f"{base}dogadjaji/{content.event_slug}/",
        "prices": f"{base}cene/",
        "events": f"{base}dogadjaji/",
        "archive": f"{base}dogadjaji/arhiva/",
        "contact": f"{base}kontakt/",
        "mars": f"{base}mars/",
        "sky": f"{base}nebo/",
        "about": f"{base}o-drustvu/",
        "forecast": f"{base}prognoza/",
        "schedule": f"{base}raspored/",
        "telescopes": f"{base}teleskopi/",
    }[key]


# Controls whose text must stay whole. Roles/tags, not CSS classes: links, buttons, summaries,
# form controls and anything that declares itself a button or a tab.
JS_CLIPPED_CONTROLS = """
(viewport) => {
  const selector = 'a[href], button, summary, label, select, input:not([type=hidden]), '
    + '[role=button], [role=tab], [role=link]';
  const scrolls = (el) => {
    for (let node = el.parentElement; node; node = node.parentElement) {
      const overflowX = getComputedStyle(node).overflowX;
      if ((overflowX === 'auto' || overflowX === 'scroll') && node.scrollWidth > node.clientWidth) {
        return true;
      }
    }
    return false;
  };
  const problems = [];
  for (const el of document.querySelectorAll(selector)) {
    const box = el.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    if (getComputedStyle(el).visibility === 'hidden') continue;
    if (el.closest('[hidden], [aria-hidden=true]')) continue;
    // Skip visually hidden helpers (skip links off-screen, sr-only labels).
    if (box.width <= 1 || box.height <= 1) continue;
    if (box.right < 0 || box.bottom < 0) continue;
    const label = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim();
    const id = el.dataset.testid || el.getAttribute('href') || '';
    const name = el.tagName.toLowerCase() + '[' + id
      + '] ' + JSON.stringify(label.slice(0, 80));
    const inScroller = scrolls(el);
    if (!inScroller && (box.left < -0.5 || box.right > viewport + 0.5)) {
      problems.push(name + ': box ' + Math.round(box.left) + '..' + Math.round(box.right)
        + ' leaves the ' + viewport + ' px viewport');
    }
    // Visible overflow is not clipping (a rotated chevron adds 2 px to a summary): the text
    // itself is checked below. Only a box that cuts its content can hide a letter.
    if (el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1
        && getComputedStyle(el).overflowX !== 'visible') {
      problems.push(name + ': text is clipped (scrollWidth ' + el.scrollWidth + ' > clientWidth '
        + el.clientWidth + ')');
    }
    if (el.clientHeight > 0 && el.scrollHeight > el.clientHeight + 1
        && getComputedStyle(el).overflowY !== 'visible') {
      problems.push(name + ': text is clipped (scrollHeight ' + el.scrollHeight + ' > clientHeight '
        + el.clientHeight + ')');
    }
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let reported = false;
    for (let node = walker.nextNode(); node && !reported; node = walker.nextNode()) {
      if (!node.textContent.trim()) continue;
      const holder = node.parentElement;
      const holderBox = holder.getBoundingClientRect();
      const style = getComputedStyle(holder);
      // Visually hidden helper text (sr-only: 1 px box, clip) is not drawn: skip it.
      if (holderBox.width <= 1 || holderBox.height <= 1) continue;
      if (style.clip !== 'auto' || style.clipPath !== 'none' || style.visibility === 'hidden') {
        continue;
      }
      const range = document.createRange();
      range.selectNodeContents(node);
      for (const line of range.getClientRects()) {
        if (line.width === 0) continue;
        // A wrapped line stays inside the box; only a line sticking out is a defect.
        if (line.right > box.right + 1 || line.left < box.left - 1) {
          problems.push(name + ': text runs out of its box (text ' + Math.round(line.left)
            + '..' + Math.round(line.right) + ', box ' + Math.round(box.left) + '..'
            + Math.round(box.right) + ')');
          reported = true;
          break;
        }
      }
    }
  }
  return problems;
}
"""

# Pills and chips are often spans, not links: look at the language switcher and every element
# with an explicit pill/tag/filter test id as well.
JS_CLIPPED_TESTID_BOXES = """
(viewport) => {
  const problems = [];
  for (const el of document.querySelectorAll('[data-testid]')) {
    const id = el.dataset.testid;
    if (!/(pill|chip|tag|filter|badge|switcher|verdict|lang-)/.test(id)) continue;
    const box = el.getBoundingClientRect();
    if (box.width <= 1 || box.height <= 1) continue;
    if (el.closest('[hidden], [aria-hidden=true]')) continue;
    const label = (el.innerText || '').trim().slice(0, 80);
    const name = el.tagName.toLowerCase() + '[data-testid=' + id + '] ' + JSON.stringify(label);
    if (box.left < -0.5 || box.right > viewport + 0.5) {
      problems.push(name + ': box ' + Math.round(box.left) + '..' + Math.round(box.right)
        + ' leaves the ' + viewport + ' px viewport');
    }
    // Visible overflow is not clipping (a rotated chevron adds 2 px to a summary): the text
    // itself is checked below. Only a box that cuts its content can hide a letter.
    if (el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1
        && getComputedStyle(el).overflowX !== 'visible') {
      problems.push(name + ': text is clipped (scrollWidth ' + el.scrollWidth + ' > clientWidth '
        + el.clientWidth + ')');
    }
  }
  return problems;
}
"""


def open_phone_page(page, key: str, lang: str, content) -> None:
    page.set_viewport_size(MOBILE)
    response = page.goto(path_for(key, lang, content))
    assert response is not None and response.status == 200, (key, lang, response)
    page.evaluate("document.fonts.ready.then(() => true)")


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", ADDRESSES)
def test_no_horizontal_scroll_at_360(page, texts_world, events_blog_content, key, lang):
    open_phone_page(page, key, lang, events_blog_content)
    widths = page.evaluate(
        "({scroll: document.documentElement.scrollWidth,"
        " client: document.documentElement.clientWidth})"
    )
    assert widths["scroll"] <= widths["client"], (path_for(key, lang, events_blog_content), widths)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", ADDRESSES)
def test_buttons_pills_and_links_are_not_clipped_at_360(
    page, texts_world, events_blog_content, key, lang
):
    open_phone_page(page, key, lang, events_blog_content)
    address = path_for(key, lang, events_blog_content)
    problems = page.evaluate(JS_CLIPPED_CONTROLS, MOBILE["width"])
    problems += page.evaluate(JS_CLIPPED_TESTID_BOXES, MOBILE["width"])
    assert not problems, f"{address}:\n" + "\n".join(dict.fromkeys(problems))


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("key", ADDRESSES)
def test_the_open_mobile_menu_is_not_clipped_at_360(
    page, texts_world, events_blog_content, key, lang
):
    open_phone_page(page, key, lang, events_blog_content)
    address = path_for(key, lang, events_blog_content)
    nav_mobile = page.get_by_test_id("site-header").get_by_test_id("nav-mobile")
    expect(nav_mobile).to_be_visible()
    open_mobile_menu(page, nav_mobile)
    problems = page.evaluate(JS_CLIPPED_CONTROLS, MOBILE["width"])
    assert not problems, f"{address} (menu open):\n" + "\n".join(dict.fromkeys(problems))
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )
