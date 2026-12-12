"""Audit finding P2 (AC-A1): the history paragraphs on "O drustvu" keep a readable line length.

At 1280 px the paragraph is at most 72ch wide and the real average line holds at most 80
characters; at 360 px it fills its section and the page does not scroll sideways.
"""

import pytest
from playwright.sync_api import expect

from pages.society_pages import AboutPage

MOBILE = {"width": 360, "height": 780}
DESKTOP = {"width": 1280, "height": 900}
MAX_CH = 72
MAX_AVERAGE_CHARS_PER_LINE = 80

# One entry per paragraph: long enough to wrap into several lines at any width.
SENTENCE_SR = (
    "Астрономско друштво основано је 1934. године у Београду као место где љубитељи неба "
    "могу да уче, посматрају и деле знање са свима који желе да виде звезде изблиза. "
)
SENTENCE_EN = (
    "The astronomical society was founded in Belgrade in 1934 as a place where friends of the "
    "sky can learn, observe and share what they know with everyone who wants to see the stars. "
)

JS_MEASURE = """el => {
  const style = getComputedStyle(el);
  const probe = document.createElement('span');
  probe.style.cssText = 'position:absolute;visibility:hidden;white-space:pre;font:' + style.font;
  probe.textContent = '0'.repeat(100);
  el.appendChild(probe);
  const zero = probe.getBoundingClientRect().width / 100;
  probe.remove();
  const box = el.getBoundingClientRect();
  const lineHeight = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.2;
  const text = el.innerText.replace(/\\s+/g, ' ').trim();
  const lines = Math.round(box.height / lineHeight);
  return {width: box.width, ch: box.width / zero, lines, chars: text.length,
          section: el.closest('section.history-section').getBoundingClientRect().width};
}"""


@pytest.fixture
def long_history(site_settings) -> None:
    from apps.society.models import HistorySection

    for index in range(1, 4):
        HistorySection.objects.create(
            title_sr=f"Раздобље {index}",
            title_en=f"Period {index}",
            body_sr="\n\n".join([SENTENCE_SR * 3] * 3),
            body_en="\n\n".join([SENTENCE_EN * 3] * 3),
            order=index,
        )


def measure_paragraphs(page, lang: str, size: dict[str, int]) -> list[dict]:
    page.set_viewport_size(size)
    about = AboutPage(page).open(lang)
    paragraphs = about.root.locator("section.history-section p")
    expect(paragraphs.first).to_be_visible()
    assert paragraphs.count() >= 3, "the fixture must give several history paragraphs"
    return [paragraph.evaluate(JS_MEASURE) for paragraph in paragraphs.all()]


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_history_paragraphs_keep_a_readable_measure_at_1280(page, long_history, lang):
    measures = measure_paragraphs(page, lang, DESKTOP)
    for m in measures:
        assert m["ch"] <= MAX_CH, f"paragraph is {m['ch']:.1f}ch wide, max {MAX_CH}: {m}"
    multiline = [m for m in measures if m["lines"] >= 2]
    assert multiline, "no paragraph wrapped into 2+ lines; the test data is too short"
    for m in multiline:
        average = m["chars"] / m["lines"]
        assert average <= MAX_AVERAGE_CHARS_PER_LINE, f"{average:.1f} chars per line: {m}"


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_history_paragraphs_fill_their_section_at_360(page, long_history, lang):
    measures = measure_paragraphs(page, lang, MOBILE)
    for m in measures:
        assert abs(m["width"] - m["section"]) <= 1, m
    assert AboutPage(page).scroll_width() <= MOBILE["width"]
