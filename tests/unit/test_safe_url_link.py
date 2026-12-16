"""`apps.core.admin_base.safe_url_link` (stage 9 rest, AC-21)."""

from __future__ import annotations

import pytest
from django.utils.html import escape
from django.utils.safestring import SafeString

from apps.core.admin_base import safe_url_link

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "url",
    [
        "https://mars.nasa.gov/raw/1",
        "http://example.org/a?b=1&c=2",
        "HTTPS://EXAMPLE.ORG/UP",
        "HtTp://example.org/mixed",
    ],
    ids=["https", "http", "upper-case-scheme", "mixed-case-scheme"],
)
def test_safe_url_link_http_and_https_any_case_become_a_link(url):
    result = safe_url_link(url)

    assert isinstance(result, SafeString)
    assert str(result).startswith('<a href="')
    assert 'rel="noopener noreferrer"' in result
    assert 'target="_blank"' in result
    assert str(result).endswith("</a>")


def test_safe_url_link_https_has_the_exact_markup():
    assert safe_url_link("https://mars.nasa.gov/raw/1") == (
        '<a href="https://mars.nasa.gov/raw/1" rel="noopener noreferrer" target="_blank">'
        "https://mars.nasa.gov/raw/1</a>"
    )


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "JaVaScRiPt:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "//evil.example/x",
        "ftp://example.org/file",
    ],
    ids=["javascript", "javascript-mixed", "data", "vbscript", "scheme-relative", "ftp"],
)
def test_safe_url_link_other_schemes_stay_plain_escaped_text(url):
    result = safe_url_link(url)

    assert "<a" not in result
    assert "href" not in result
    assert result == escape(url)


def test_safe_url_link_empty_value_is_a_dash():
    assert safe_url_link("") == "—"


def test_safe_url_link_non_link_text_is_escaped():
    result = safe_url_link("data:text/html,<b>x</b>")

    assert result == "data:text/html,&lt;b&gt;x&lt;/b&gt;"


def test_safe_url_link_quote_in_a_link_cannot_break_out_of_the_attribute():
    result = safe_url_link('https://example.org/"onmouseover="alert(1)')

    assert '"onmouseover=' not in result
    assert "&quot;" in result
