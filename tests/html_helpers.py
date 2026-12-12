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
WBR_MARK = "﷐"  # a noncharacter that stands for <wbr> while the text is being joined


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
            if isinstance(child, str):
                parts.append(child)
            elif child.tag == "wbr":  # a break opportunity inside a word is not a space
                parts.append(WBR_MARK)
            else:
                parts.append(child.text)
        text = re.sub(r"\s+", " ", " ".join(parts).replace("\xa0", " ")).strip()
        return re.sub(f" ?{WBR_MARK} ?", "", text)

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


# --- helpers for <head>, JSON-LD and links (stage 3) -------------------------------------------


def find_by_id(root: Node, element_id: str) -> Node:
    found = [n for n in root.descendants() if n.get("id") == element_id]
    assert len(found) == 1, f"expected exactly one id={element_id!r}, got {len(found)}"
    return found[0]


def href_of(node: Node) -> str:
    """The href of a link node, or of the single link inside a wrapper node."""
    if node.get("href") is not None:
        return node.get("href") or ""
    links = [n for n in node.find_all(tag="a") if n.get("href") is not None]
    assert len(links) == 1, f"expected one link inside <{node.tag}>, got {len(links)}"
    return links[0].get("href") or ""


def link_tags(root: Node, rel: str) -> list[Node]:
    return [n for n in root.find_all(tag="link") if rel in (n.get("rel") or "").split()]


def meta_content(root: Node, key: str) -> list[str]:
    """Contents of <meta name=key> or <meta property=key>."""
    return [
        n.get("content") or ""
        for n in root.find_all(tag="meta")
        if n.get("name") == key or n.get("property") == key
    ]


def jsonld_blocks(root: Node) -> list[str]:
    """Raw text of every <script type="application/ld+json"> as the HTML parser sees it."""
    blocks = []
    for node in root.find_all(tag="script"):
        if node.get("type") == "application/ld+json":
            blocks.append("".join(c for c in node.children if isinstance(c, str)))
    return blocks


def jsonld_of_type(root: Node, ld_type: str | list[str]) -> list[dict]:
    import json

    wanted = {ld_type} if isinstance(ld_type, str) else set(ld_type)
    found = []
    for raw in jsonld_blocks(root):
        data = json.loads(raw)
        if data.get("@type") in wanted:
            found.append(data)
    return found


# --- helpers for the "forecast truth" tests (classes, icons) -------------------------------------


def classes(node: Node) -> list[str]:
    return (node.get("class") or "").split()


def by_class(node: Node, name: str, tag: str | None = None) -> list[Node]:
    """Descendants of `node` that carry the CSS class `name` (and are `tag`, if given)."""
    return [n for n in node.descendants() if name in classes(n) and (tag is None or n.tag == tag)]


def icon_refs(node: Node) -> list[str]:
    """The `href` of every `<use>` inside `node` (the sprite symbols drawn there)."""
    return [n.get("href") or "" for n in node.descendants() if n.tag == "use"]


def raw_text(node: Node) -> str:
    """Text of `node` exactly as parsed: no whitespace folding, no-break spaces kept."""
    if node.tag in SKIP_TEXT_TAGS:
        return ""
    return "".join(c if isinstance(c, str) else raw_text(c) for c in node.children)


def document_order(root: Node) -> list[Node]:
    """Every element below `root` in document order (to assert "A comes before B")."""
    return list(root.descendants())
