"""R5 page weight: the subset fonts load, really draw Cyrillic and Latin, stay light and keep the
Serbian italic forms (docs/proposals/2026-12-11-r5-weight.md, AC-4, AC-5, AC-6).
"""

import re

import pytest
from playwright.sync_api import Page

LANGS = ["sr", "sr-latn", "en"]
FONT_URL = re.compile(r"/static/fonts/[\w.-]+\.woff2(\?|$)")


FALLBACKS = {"Unbounded Fallback", "Alegreya Sans Fallback"}

# Tag every element that holds its own text node and return the tags' indexes.
JS_MARK_TEXT_ELEMENTS = """() => {
  const marked = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    el.setAttribute('data-font-probe', String(marked.length));
    marked.push(marked.length);
  }
  return marked;
}"""


def platform_fonts(page: Page, selector: str) -> dict[str, int]:
    """Fonts Chromium actually used to draw the text of the element: family -> glyph count."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
    assert node, f"no element for {selector!r}"
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
    cdp.detach()
    return {f["familyName"]: f["glyphCount"] for f in fonts}


def open_ready(page: Page, path: str) -> None:
    page.goto(path)
    page.evaluate("document.fonts.ready.then(() => true)")


# --- AC-4: the web fonts draw the text ----------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_heading_and_text_are_drawn_by_unbounded_and_alegreya(page, society_content, lang):
    """Klub uzivo AC-5: h1 in Unbounded, body text in Alegreya Sans, both really loaded."""
    open_ready(page, f"/{lang}/")
    heading_family = page.locator("main h1").first.evaluate("e => getComputedStyle(e).fontFamily")
    assert heading_family.replace('"', "").startswith("Unbounded"), heading_family
    body_family = page.locator("body").evaluate("e => getComputedStyle(e).fontFamily")
    assert body_family.replace('"', "").startswith("Alegreya Sans"), body_family
    heading = platform_fonts(page, "main h1")
    assert list(heading) == ["Unbounded"], heading
    # Round 2 (2026-12-15): the first ``main p`` is ``hero-eyebrow``, hidden from 720 px (it draws
    # nothing there), so the probe is the first paragraph that is on screen.
    page.evaluate(
        "document.querySelector('main').querySelectorAll('p').forEach((p) => {"
        " if (!document.querySelector('[data-font-text]') && p.getClientRects().length)"
        " p.setAttribute('data-font-text', '');})"
    )
    text = platform_fonts(page, "[data-font-text]")
    assert list(text) == ["Alegreya Sans"], text
    loaded = page.evaluate(
        "[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family)"
    )
    assert {"Unbounded", "Alegreya Sans"} <= set(loaded), loaded
    # The metric-compatible "... Fallback" faces are local() system fonts: the browser marks
    # them loaded once the stack is resolved, whether or not a glyph uses them. What matters is
    # that no text is drawn with them (below), so only the web fonts and these are allowed.
    assert set(loaded) <= {"Unbounded", "Alegreya Sans"} | FALLBACKS, loaded
    # No element draws a single glyph with a fallback: every character is in the font subsets.
    drawn_with_fallback = []
    for index in page.evaluate(JS_MARK_TEXT_ELEMENTS):
        fonts = platform_fonts(page, f'[data-font-probe="{index}"]')
        if FALLBACKS & set(fonts):
            drawn_with_fallback.append((index, fonts))
    assert not drawn_with_fallback, drawn_with_fallback


# --- AC-5: weight of an ordinary page -----------------------------------------------------------


@pytest.mark.parametrize("path", ["/sr/", "/sr/kontakt/"])
def test_ordinary_page_loads_only_the_new_fonts_under_250_kb(page, society_content, path):
    fonts: list[tuple[str, int, int]] = []

    def record(response) -> None:
        if FONT_URL.search(response.url):
            fonts.append((response.url.rsplit("/", 1)[-1], response.status, len(response.body())))

    page.on("response", record)
    open_ready(page, path)
    page.wait_for_load_state("networkidle")
    names = {name.split("?")[0] for name, _status, _size in fonts}
    allowed = {
        "unbounded.woff2",
        "alegreya-sans-regular.woff2",
        "alegreya-sans-medium.woff2",
        "alegreya-sans-bold.woff2",
        "alegreya-sans-italic.woff2",
    }
    assert {"unbounded.woff2", "alegreya-sans-regular.woff2"} <= names, fonts
    assert names <= allowed, fonts
    assert all(status == 200 for _name, status, _size in fonts), fonts
    assert sum(size for _name, _status, size in fonts) <= 250_000, fonts
    unbounded = [size for name, _s, size in fonts if name.startswith("unbounded")]
    assert unbounded and all(size < 117_132 for size in unbounded), unbounded


# --- AC-6: Serbian italic forms survive the subset ----------------------------------------------

# г д п т differ between the Serbian and the Russian italic only in the italic files (the upright
# files have a Serbian б as well), so each of them is compared on its own and б is left out.
SERBIAN_LETTERS = ["г", "д", "п", "т"]

JS_ADD_LETTER_SAMPLES = """
([style, letters]) => {
  const box = document.createElement('div');
  for (const letter of letters) {
    for (const [kind, fontStyle] of [['quote', style], ['upright', 'normal']]) {
      const s = document.createElement('span');
      s.lang = 'sr';
      s.dataset.sample = letter + '-' + kind;
      s.textContent = letter;
      s.style.cssText = 'display:inline-block;width:80px;height:90px;'
        + `font:${fontStyle} 400 64px/90px "Alegreya Sans";`
        + 'font-synthesis:none;color:#000;background:#fff;overflow:hidden';
      box.append(s);
    }
  }
  document.body.prepend(box);
  return document.fonts.ready.then(() => true);
}
"""

JS_ADD_QUOTE_LETTERS = """
(letters) => {
  // Three copies of each letter inside the real blockquote, so they inherit everything the quote
  // has (family, features, rendering). Only font-style differs: as the quote has it / upright /
  // italic. Fixed at whole-pixel positions so anti-aliasing is identical.
  const quote = document.querySelector('.rich-text blockquote');
  const base = 'position:fixed;z-index:9;display:block;width:80px;height:90px;font-size:64px;'
    + 'line-height:90px;font-weight:400;color:#000;background:#fff;overflow:hidden;';
  [...letters].forEach((letter, index) => {
    [['real', ''], ['upright', 'font-style:normal;'], ['italic', 'font-style:italic;']]
      .forEach(([kind, style], row) => {
        const s = document.createElement('span');
        s.dataset.sample = letter + '-' + kind;
        s.style.cssText = base + style + `left:${index * 90}px;top:${row * 100}px;`;
        s.textContent = letter;
        quote.append(s);
      });
  });
  return document.fonts.ready.then(() => true);
}
"""

JS_ITALIC_ELEMENTS = """
() => [...document.querySelectorAll('main *, footer *, header *')]
  .filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
  .filter(e => getComputedStyle(e).fontStyle !== 'normal')
  .map(e => e.tagName.toLowerCase() + '.' + e.className)
"""


def italic_postscript_names(page: Page, selector: str) -> list[str]:
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
    assert node, f"no element for {selector!r}"
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
    cdp.detach()
    return [f["postScriptName"] for f in fonts]


def test_serbian_cyrillic_quote_is_upright_alegreya_with_serbian_glyphs(page, events_blog_content):
    """Owner decision 2026-12-13: Alegreya Sans Italic has no Serbian г д п т, so on /sr/ the
    quote is set upright (no slant, no synthetic oblique) and its glyphs equal the upright ones.
    """
    open_ready(page, f"/sr/blog/{events_blog_content.post_slug}/")
    quote = page.locator(".rich-text blockquote")
    look = quote.evaluate("e => [getComputedStyle(e).fontStyle, getComputedStyle(e).fontFamily]")
    assert look[0] == "normal", look
    assert look[1].replace('"', "").startswith("Alegreya Sans"), look
    names = italic_postscript_names(page, ".rich-text blockquote")
    assert names and not any("Italic" in name for name in names), names
    # Letters set inside the real blockquote must look like the upright probe and unlike the
    # italic probe (which has the Russian forms), so a slanted quote cannot pass.
    page.evaluate(JS_ADD_QUOTE_LETTERS, SERBIAN_LETTERS)
    for letter in SERBIAN_LETTERS:
        drawn = page.locator(f'[data-sample="{letter}-real"]').screenshot()
        upright = page.locator(f'[data-sample="{letter}-upright"]').screenshot()
        italic = page.locator(f'[data-sample="{letter}-italic"]').screenshot()
        assert drawn == upright, f"the quote draws {letter} unlike the upright Serbian form"
        assert drawn != italic, f"the quote draws {letter} like the italic form"


@pytest.mark.parametrize("path", ["/sr/", "/sr/kontakt/", "/sr/blog/"])
def test_no_italic_text_on_serbian_cyrillic_pages(page, events_blog_content, path):
    """No text element on a public /sr/ page is italic: Russian italic forms never show."""
    open_ready(page, path)
    assert page.evaluate(JS_ITALIC_ELEMENTS) == []


@pytest.mark.parametrize("lang", ["sr-latn", "en"])
def test_quote_stays_italic_alegreya_on_latin_pages(page, events_blog_content, lang):
    open_ready(page, f"/{lang}/blog/{events_blog_content.post_slug}/")
    quote = page.locator(".rich-text blockquote")
    look = quote.evaluate("e => [getComputedStyle(e).fontStyle, getComputedStyle(e).fontFamily]")
    assert look[0] == "italic", look
    assert look[1].replace('"', "").startswith("Alegreya Sans"), look
    names = italic_postscript_names(page, ".rich-text blockquote")
    alegreya = [name for name in names if name.startswith("AlegreyaSans")]
    assert alegreya == ["AlegreyaSans-Italic"], names


JS_ADD_UPRIGHT_SAMPLES = """
() => {
  const box = document.createElement('div');
  for (const lang of ['sr', 'ru']) {
    const s = document.createElement('span');
    s.lang = lang;
    s.dataset.sample = 'upright-' + lang;
    s.textContent = 'б';
    s.style.cssText = 'display:inline-block;width:90px;height:90px;'
      + 'font:normal 500 64px/90px "Unbounded";color:#000;background:#fff;overflow:hidden';
    box.append(s);
  }
  document.body.prepend(box);
  return document.fonts.ready.then(() => true);
}
"""


def test_unbounded_upright_serbian_b_differs_from_russian(page, society_content):
    """AC-6: locl cyrl/SRB survives in Unbounded (if the font lacks it, report; do not loosen)."""
    open_ready(page, "/sr/")
    page.evaluate(JS_ADD_UPRIGHT_SAMPLES)
    serbian = page.locator('[data-sample="upright-sr"]').screenshot()
    russian = page.locator('[data-sample="upright-ru"]').screenshot()
    assert serbian != russian, "locl cyrl/SRB lost in Unbounded: the Serbian б looks Russian"


def test_latin_blog_quote_is_drawn_by_the_alegreya_italic_file(page, events_blog_content):
    """The quote on /en/ uses the Alegreya Sans italic file, not a synthetic slant."""
    italic: list[str] = []

    def record(response) -> None:
        if FONT_URL.search(response.url) and "italic" in response.url:
            italic.append(response.url.rsplit("/", 1)[-1])

    page.on("response", record)
    open_ready(page, f"/en/blog/{events_blog_content.post_slug}/")
    quote = page.locator(".rich-text blockquote")
    letters = len(quote.inner_text().strip())  # spaces are glyphs too
    glyphs = platform_fonts(page, ".rich-text blockquote")
    assert glyphs.get("Alegreya Sans", 0) >= letters, glyphs
    assert set(glyphs) <= {"Alegreya Sans", "Unbounded"}, glyphs
    assert italic == ["alegreya-sans-italic.woff2"], italic


def platform_glyph_counts(page: Page, selector: str) -> dict[str, int]:
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
    cdp.detach()
    return {f["postScriptName"]: f["glyphCount"] for f in fonts}
