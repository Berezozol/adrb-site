"""sanitize_html and the white list (spec stage-3, 6.3.6; AC-4). No database, no network.

Results are compared after parsing (tags, attributes, text): the attribute order in the output
of nh3 is not part of the contract.
"""

from html.parser import HTMLParser

import pytest

from apps.core.html import (
    ALLOWED_ATTRIBUTES,
    ALLOWED_TAGS,
    ALLOWED_URL_SCHEMES,
    sanitize_html,
)

pytestmark = pytest.mark.unit

NOREF = 'rel="noopener noreferrer"'


class _Canonical(HTMLParser):
    """Flatten HTML into ("<", tag, sorted attrs) / (">", tag) / ("text", data) events."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[tuple] = []

    def handle_starttag(self, tag, attrs):
        self.events.append(("<", tag, tuple(sorted(attrs))))

    def handle_endtag(self, tag):
        self.events.append((">", tag))

    def handle_data(self, data):
        if self.events and self.events[-1][0] == "text":
            self.events[-1] = ("text", self.events[-1][1] + data)
        else:
            self.events.append(("text", data))


def canonical(html: str) -> list[tuple]:
    parser = _Canonical()
    parser.feed(html)
    parser.close()
    return parser.events


CASES = [
    (
        "<p>Текст <strong>јак</strong> и <em>нагнут</em></p>",
        "<p>Текст <strong>јак</strong> и <em>нагнут</em></p>",
    ),
    ("<script>alert(1)</script><p>x</p>", "<p>x</p>"),
    ("<style>p{}</style><p>x</p>", "<p>x</p>"),
    ('<p onclick="x()" style="color:red" class="c">a</p>', "<p>a</p>"),
    ('<a href="javascript:alert(1)">x</a>', f"<a {NOREF}>x</a>"),
    (
        '<a href="https://example.org" target="_blank">x</a>',
        f'<a href="https://example.org" {NOREF}>x</a>',
    ),
    ('<a href="mailto:adrb@adrb.org">m</a>', f'<a href="mailto:adrb@adrb.org" {NOREF}>m</a>'),
    ('<a href="/sr/cene/">c</a>', f'<a href="/sr/cene/" {NOREF}>c</a>'),
    ('<a href="tel:+381113032133">t</a>', f'<a href="tel:+381113032133" {NOREF}>t</a>'),
    ('<a href="http://example.org/a">h</a>', f'<a href="http://example.org/a" {NOREF}>h</a>'),
    ('<img src="x" onerror="alert(1)">', ""),
    ("<h1>Наслов</h1><h2>Део</h2>", "Наслов<h2>Део</h2>"),
    ("<h3>Под</h3>", "<h3>Под</h3>"),
    ('<iframe src="https://example.org"></iframe>', ""),
    (
        "<ul><li>а</li></ul><blockquote>ц</blockquote>",
        "<ul><li>а</li></ul><blockquote>ц</blockquote>",
    ),
    ("<ol><li>1</li></ol>", "<ol><li>1</li></ol>"),
    ("<p>a<br>b</p>", "<p>a<br>b</p>"),
    ('<a href="JaVaScRiPt:alert(1)">x</a>', f"<a {NOREF}>x</a>"),
    ('<a href="data:text/html;base64,PHNjcmlwdD4=">x</a>', f"<a {NOREF}>x</a>"),
    ('<a href="ftp://example.org/f">x</a>', f"<a {NOREF}>x</a>"),
    ("<div><span>в</span></div>", "в"),
    ("<p>a &lt;script&gt;b&lt;/script&gt;</p>", "<p>a &lt;script&gt;b&lt;/script&gt;</p>"),
    ("<p>незатворен", "<p>незатворен</p>"),
    ("", ""),
]
CASE_IDS = [
    "unchanged-inline-markup",
    "script-dropped-with-content",
    "style-dropped-with-content",
    "attributes-stripped-from-p",
    "javascript-href-dropped",
    "target-dropped-href-kept",
    "mailto-kept",
    "relative-url-kept",
    "tel-kept",
    "http-kept",
    "img-removed",
    "h1-unwrapped-h2-kept",
    "h3-kept",
    "iframe-removed",
    "lists-and-quote-unchanged",
    "ordered-list-kept",
    "br-kept",
    "javascript-scheme-mixed-case",
    "data-scheme-dropped",
    "ftp-scheme-dropped",
    "unknown-tags-unwrapped-text-kept",
    "escaped-markup-stays-text",
    "unclosed-tag-is-closed",
    "empty-string",
]


@pytest.mark.parametrize(("raw", "expected"), CASES, ids=CASE_IDS)
def test_sanitize_html_table_input_returns_expected_markup(raw, expected):
    assert canonical(sanitize_html(raw)) == canonical(expected)


@pytest.mark.parametrize(("raw", "_expected"), CASES, ids=CASE_IDS)
def test_sanitize_html_is_idempotent(raw, _expected):
    once = sanitize_html(raw)
    assert canonical(sanitize_html(once)) == canonical(once)


def test_sanitize_html_dangerous_payloads_leave_no_executable_markup():
    dirty = (
        '<p onmouseover="x()">a</p><script>alert(1)</script>'
        '<a href="javascript:alert(1)">b</a><img src=x onerror=alert(1)>'
        "<style>*{}</style><iframe></iframe>"
    )
    clean = sanitize_html(dirty).lower()
    for fragment in (
        "<script",
        "javascript:",
        "onerror",
        "onmouseover",
        "<img",
        "<iframe",
        "<style",
    ):
        assert fragment not in clean


def test_allowed_tags_are_exactly_the_editor_toolbar():
    assert set(ALLOWED_TAGS) == {
        "p",
        "br",
        "strong",
        "em",
        "a",
        "ul",
        "ol",
        "li",
        "h2",
        "h3",
        "blockquote",
    }


def test_allowed_attributes_are_only_href_on_links():
    assert {tag: set(attrs) for tag, attrs in ALLOWED_ATTRIBUTES.items()} == {"a": {"href"}}


def test_allowed_url_schemes_are_http_https_mailto_tel():
    assert set(ALLOWED_URL_SCHEMES) == {"http", "https", "mailto", "tel"}


ATTACK_ATTRIBUTES = [
    'x-init="steal()"',
    'x-data="{a: 1}"',
    'hx-on:click="steal()"',
    'hx-get="/admin/"',
    'onclick="steal()"',
    'style="position:fixed"',
]


@pytest.mark.parametrize("tag", ["p", "strong", "li", "blockquote", "a", "div", "span", "img"])
@pytest.mark.parametrize("attribute", ATTACK_ATTRIBUTES, ids=lambda a: a.split("=")[0])
def test_sanitize_html_strips_alpine_htmx_and_inline_attributes(tag, attribute):
    result = sanitize_html(f"<{tag} {attribute}>text</{tag}>")

    name = attribute.split("=")[0]
    assert name not in result
    assert "steal" not in result
    assert "text" in result


def test_sanitize_html_keeps_href_and_drops_attack_attributes_on_the_same_link():
    result = sanitize_html(
        '<a href="https://example.org/" x-init="steal()" hx-get="/a" onclick="x()">t</a>'
    )

    assert canonical(result) == [
        ("<", "a", (("href", "https://example.org/"), ("rel", "noopener noreferrer"))),
        ("text", "t"),
        (">", "a"),
    ]


def test_sanitize_html_drops_javascript_href():
    result = sanitize_html('<a href="javascript:steal()">t</a>')

    assert "javascript" not in result
    assert "href" not in result
