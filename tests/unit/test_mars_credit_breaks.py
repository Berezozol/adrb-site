"""The template filter `credit_breaks` (N11, AC-91): a line break may follow every "/" of a credit.

The credit comes from NASA ("NASA/JPL-Caltech/LANL/CNES/IRAP"). The filter escapes the text and
inserts `<wbr>` after each slash, so a narrow screen breaks the line at a slash and never inside
a word.
"""

from __future__ import annotations

import pytest
from django.template import Context, Template

from apps.mars.templatetags.mars_tags import credit_breaks

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("credit", "expected"),
    [
        ("NASA/JPL-Caltech/CAB", "NASA/<wbr>JPL-Caltech/<wbr>CAB"),
        (
            "NASA/JPL-Caltech/LANL/CNES/IRAP",
            "NASA/<wbr>JPL-Caltech/<wbr>LANL/<wbr>CNES/<wbr>IRAP",
        ),
        ("A/B", "A/<wbr>B"),
        ("/", "/<wbr>"),
        ("a//b", "a/<wbr>/<wbr>b"),
        ("trailing/", "trailing/<wbr>"),
    ],
    ids=[
        "three-parts",
        "five-parts",
        "one-slash",
        "only-a-slash",
        "double-slash",
        "trailing-slash",
    ],
)
def test_credit_breaks_slash_gets_a_wbr_after_it(credit, expected):
    assert str(credit_breaks(credit)) == expected


@pytest.mark.parametrize(
    "credit", ["NASA", "Marko Marković", "JPL-Caltech", "", "Задужбина Илије Коларца"]
)
def test_credit_breaks_text_without_a_slash_is_unchanged(credit):
    assert str(credit_breaks(credit)) == credit


def test_credit_breaks_script_is_escaped_and_not_executable():
    result = str(credit_breaks("<script>alert(1)</script>/NASA"))
    assert "<script" not in result
    assert "</script" not in result
    assert result.startswith("&lt;script&gt;alert(1)&lt;/")
    assert result.endswith("/<wbr>NASA")


def test_credit_breaks_only_the_inserted_wbr_is_markup():
    result = str(credit_breaks("A<b>x</b>/B & C"))
    assert "<b>" not in result
    assert "&lt;b&gt;x&lt;/" in result
    assert "&amp; C" in result
    assert result.count("<wbr>") == 2  # the slash of "</b>" counts like any other slash


def test_credit_breaks_result_is_marked_safe_so_that_the_template_keeps_the_wbr():
    template = Template("{% load mars_tags %}{{ credit|credit_breaks }}")
    rendered = template.render(Context({"credit": "NASA/JPL-Caltech"}))
    assert rendered == "NASA/<wbr>JPL-Caltech"


def test_credit_breaks_in_a_template_escapes_markup_in_the_credit():
    template = Template("{% load mars_tags %}{{ credit|credit_breaks }}")
    rendered = template.render(Context({"credit": "<img src=x onerror=alert(1)>"}))
    assert "<img" not in rendered
    assert "&lt;img src=x onerror=alert(1)&gt;" in rendered


def test_credit_breaks_none_is_an_empty_string():
    assert str(credit_breaks(None)) == ""
