"""R5 page weight: the subset fonts load, really draw Cyrillic and Latin, stay light and keep the
Serbian italic forms (docs/proposals/2026-12-11-r5-weight.md, AC-4, AC-5, AC-6).
"""

import re

import pytest
from playwright.sync_api import Page

LANGS = ["sr", "sr-latn", "en"]
FONT_URL = re.compile(r"/static/fonts/[\w.-]+\.woff2(\?|$)")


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
def test_heading_and_text_are_drawn_by_the_adrb_fonts(page, society_content, lang):
    open_ready(page, f"/{lang}/")
    heading = platform_fonts(page, "main h1")
    assert list(heading) == ["ADRB Serif"], heading
    text = platform_fonts(page, "main p")
    assert list(text) == ["ADRB Sans"], text
    loaded = page.evaluate(
        "[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family + ' ' + f.style)"
    )
    assert sorted(loaded) == ["ADRB Sans normal", "ADRB Serif normal"], loaded


# --- AC-5: weight of an ordinary page -----------------------------------------------------------


@pytest.mark.parametrize("path", ["/sr/", "/sr/kontakt/"])
def test_ordinary_page_loads_two_font_files_under_250_kb(page, society_content, path):
    fonts: list[tuple[str, int, int]] = []

    def record(response) -> None:
        if FONT_URL.search(response.url):
            fonts.append((response.url.rsplit("/", 1)[-1], response.status, len(response.body())))

    page.on("response", record)
    open_ready(page, path)
    page.wait_for_load_state("networkidle")
    names = sorted(name.split("?")[0] for name, _status, _size in fonts)
    assert names == ["adrb-sans-upright.woff2", "adrb-serif-roman.woff2"], fonts
    assert all(status == 200 for _name, status, _size in fonts), fonts
    assert sum(size for _name, _status, size in fonts) <= 250_000, fonts


# --- AC-6: Serbian italic forms survive the subset ----------------------------------------------

# г д п т differ between the Serbian and the Russian italic only in the italic files (the upright
# files have a Serbian б as well), so each of them is compared on its own and б is left out.
SERBIAN_ITALIC_LETTERS = ["г", "д", "п", "т"]

JS_ADD_SAMPLES = """
([family, letters]) => {
  const box = document.createElement('div');
  for (const letter of letters) {
    for (const lang of ['sr', 'ru']) {
      const s = document.createElement('span');
      s.lang = lang;
      s.dataset.sample = letter + '-' + lang;
      s.textContent = letter;
      s.style.cssText = 'display:inline-block;width:80px;height:90px;'
        + `font:italic 400 64px/90px "${family}";`
        + 'color:#000;background:#fff;overflow:hidden';
      box.append(s);
    }
  }
  document.body.prepend(box);
  return document.fonts.ready.then(() => true);
}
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


@pytest.mark.parametrize("family", ["ADRB Serif", "ADRB Sans"])
def test_serbian_italic_forms_differ_from_russian(page, society_content, family):
    open_ready(page, "/sr/")
    page.evaluate(JS_ADD_SAMPLES, [family, SERBIAN_ITALIC_LETTERS])
    loaded = page.evaluate(
        "(f) => [...document.fonts].some(x => x.family === f && x.style === 'italic'"
        " && x.status === 'loaded')",
        family,
    )
    assert loaded, f"the {family} italic file was not loaded: the slant would be synthetic"
    for letter in SERBIAN_ITALIC_LETTERS:
        selector = f'[data-sample="{letter}-sr"]'
        names = italic_postscript_names(page, selector)
        assert len(names) == 1 and "Italic" in names[0], (letter, names)
        serbian = page.locator(selector).screenshot()
        russian = page.locator(f'[data-sample="{letter}-ru"]').screenshot()
        assert serbian != russian, f"locl cyrl/SRB lost: the Serbian italic {letter} looks Russian"


def test_blog_quote_is_drawn_by_the_serif_italic_file(page, events_blog_content):
    """A real page: the quote in a post body uses the italic subset, not a synthetic slant."""
    italic: list[str] = []

    def record(response) -> None:
        if FONT_URL.search(response.url) and "italic" in response.url:
            italic.append(response.url.rsplit("/", 1)[-1])

    page.on("response", record)
    open_ready(page, f"/sr/blog/{events_blog_content.post_slug}/")
    quote = page.locator(".rich-text blockquote")
    letters = len(quote.inner_text().strip())  # spaces are glyphs too
    glyphs = platform_glyph_counts(page, ".rich-text blockquote")
    # The decorative opening mark (::before) is upright by design: one roman glyph.
    assert glyphs == {"ADRBSerif-Italic": letters, "ADRBSerif-Roman": 1}, glyphs
    assert italic == ["adrb-serif-italic.woff2"], italic


def platform_glyph_counts(page: Page, selector: str) -> dict[str, int]:
    cdp = page.context.new_cdp_session(page)
    cdp.send("DOM.enable")
    cdp.send("CSS.enable")
    root = cdp.send("DOM.getDocument", {"depth": -1})["root"]["nodeId"]
    node = cdp.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
    fonts = cdp.send("CSS.getPlatformFontsForNode", {"nodeId": node})["fonts"]
    cdp.detach()
    return {f["postScriptName"]: f["glyphCount"] for f in fonts}
