"""Tiny HTML tree for view tests: find elements by data-testid and read their text.

Regexes cannot scope assertions to a block ("inside the footer", "inside this table"),
so views tests parse the response into a minimal tree.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from html.parser import HTMLParser

VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
)
SKIP_TEXT_TAGS = frozenset({"script", "style"})
CYRILLIC = re.compile(r"[Ѐ-ӿ]+")


class Node:
    def __init__(self, tag: str, attrs: dict[str, str | None], parent: Node | None = None):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Node | str] = []

    def get(self, name: str) -> str | None:
        return self.attrs.get(name)

    @property
    def text(self) -> str:
        """Visible text with whitespace collapsed (script/style content excluded)."""
        if self.tag in SKIP_TEXT_TAGS:
            return ""
        parts: list[str] = []
        for child in self.children:
            parts.append(child if isinstance(child, str) else child.text)
        return re.sub(r"\s+", " ", " ".join(parts).replace("\xa0", " ")).strip()

    def descendants(self) -> Iterator[Node]:
        for child in self.children:
            if isinstance(child, Node):
                yield child
                yield from child.descendants()

    def find_all(self, testid: str | None = None, tag: str | None = None) -> list[Node]:
        return [
            n
            for n in self.descendants()
            if (testid is None or n.attrs.get("data-testid") == testid)
            and (tag is None or n.tag == tag)
        ]

    def one(self, testid: str) -> Node:
        found = self.find_all(testid)
        assert len(found) == 1, f"expected exactly one data-testid={testid!r}, got {len(found)}"
        return found[0]


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {})
        self._open: list[Node] = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, dict(attrs), self._open[-1])
        self._open[-1].children.append(node)
        if tag not in VOID_TAGS:
            self._open.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open[-1].children.append(Node(tag, dict(attrs), self._open[-1]))

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self._open) - 1, 0, -1):
            if self._open[i].tag == tag:
                del self._open[i:]
                return

    def handle_data(self, data: str) -> None:
        self._open[-1].children.append(data)


def parse(html: str) -> Node:
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return builder.root


def visible_text(html: str) -> str:
    return parse(html).text


def page_title(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.S)
    assert match, "page has no <title>"
    return re.sub(r"\s+", " ", match.group(1)).strip()
