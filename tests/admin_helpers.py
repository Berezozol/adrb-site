"""Helpers for admin tests that must not depend on the admin theme (spec unfold, 6.3, decision 12).

The theme (Unfold) changes markup and icons between releases; these helpers read only what the
project controls: the value of a list column, the stable `td.field-<column>` cell and the page text.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from django.contrib.admin.utils import lookup_field

from tests.html_helpers import SKIP_TEXT_TAGS, Node, parse

# Attributes that carry user-visible text (placeholders, tooltips, accessible names).
TEXT_ATTRS = ("placeholder", "title", "aria-label", "alt", "aria-description")


def has_class(node: Node, name: str) -> bool:
    return name in (node.get("class") or "").split()


def visible_strings(root: Node) -> Iterator[str]:
    """Every visible text node and every text-carrying attribute value, whitespace collapsed."""
    import re

    for node in root.descendants():
        if node.tag in SKIP_TEXT_TAGS:
            continue
        for child in node.children:
            if isinstance(child, str):
                text = re.sub(r"\s+", " ", child.replace("\xa0", " ")).strip()
                if text:
                    yield text
        for attr in TEXT_ATTRS:
            value = node.get(attr)
            if value and value.strip():
                yield re.sub(r"\s+", " ", value).strip()


def _signature(node: Node) -> tuple[Any, ...]:
    """Structure of a cell: tags, attributes (except the translated `title`) and text."""
    parts: list[Any] = []
    for child in node.children:
        if isinstance(child, str):
            text = " ".join(child.split())
            if text:
                parts.append(text)
        else:
            attrs = tuple(sorted((k, v) for k, v in child.attrs.items() if k != "title"))
            parts.append((child.tag, attrs, _signature(child)))
    return tuple(parts)


def boolean_column(response: Any, column: str) -> list[tuple[Any, Any, Node]]:
    """(object, value of the column, its `td.field-<column>` cell) for every changelist row.

    The value comes from the admin itself (`lookup_field`), the cell from the rendered HTML.
    Asserts that every row has exactly one such cell.
    """
    cl = response.context["cl"]
    root = parse(response.content.decode())
    rows = []
    for tr in root.find_all(tag="tr"):
        cells = [td for td in tr.find_all(tag="td") if has_class(td, f"field-{column}")]
        if cells:
            assert len(cells) == 1, f"row has {len(cells)} cells field-{column}"
            rows.append(cells[0])
    objects = list(cl.result_list)
    assert len(rows) == len(objects), f"{len(rows)} cells field-{column} for {len(objects)} rows"
    return [
        (obj, lookup_field(column, obj, cl.model_admin)[2], cell)
        for obj, cell in zip(objects, rows, strict=True)
    ]


def assert_yes_no_cells(
    response: Any, column: str, label_attr: str, expected: dict[str, bool]
) -> None:
    """Each row's column value equals `expected[label]` and the yes/no cells differ in markup."""
    found = boolean_column(response, column)
    assert {getattr(obj, label_attr): value for obj, value, _ in found} == expected
    yes = {_signature(cell) for _, value, cell in found if value is True}
    no = {_signature(cell) for _, value, cell in found if value is False}
    assert yes and no, "need at least one yes row and one no row"
    assert yes.isdisjoint(no), f"{column}: markup of True and False cells is identical"
