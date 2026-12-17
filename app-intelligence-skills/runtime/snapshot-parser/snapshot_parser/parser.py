"""Deterministic parser for Playwright MCP accessibility snapshots.

Input is the YAML-like text emitted by `browser_snapshot`, e.g.

    - heading "todos" [level=1] [ref=e7]
    - link "All" [ref=e32] [cursor=pointer]:
      - /url: /todomvc/#/

Refs (e7, e32) are captured in `Node.ref` as TEMPORARY values. Nothing downstream may persist them
as identities or locators.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_LINE = re.compile(
    r'^(?P<indent> *)- (?P<role>/?[\w-]+)'
    r'(?: "(?P<name>(?:[^"\\]|\\.)*)")?'
    r'(?P<attrs>(?: \[[^\]]*\])*)'
    r'(?P<tail>:(?: (?P<inline>.*))?)?$'
)
_ATTR = re.compile(r'\[([^\]=]+)(?:=([^\]]*))?\]')
_FENCE = re.compile(r"```ya?ml\n(.*?)```", re.S)


@dataclass
class Node:
    role: str
    name: str | None = None
    attrs: dict[str, str | bool] = field(default_factory=dict)
    ref: str | None = None          # TEMPORARY snapshot ref
    text: str | None = None         # inline content after the colon
    props: dict[str, str] = field(default_factory=dict)  # e.g. {"/url": "/x"}
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = field(default=None, repr=False, compare=False)
    depth: int = 0
    order: int = 0                  # document order

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def ancestors(self):
        n = self.parent
        while n is not None and n.role != "<root>":
            yield n
            n = n.parent


def extract_yaml(response_text: str) -> str:
    """Return the snapshot body from a raw tool response (fenced) or the text unchanged."""
    m = _FENCE.search(response_text)
    return m.group(1) if m else response_text


def _unquote(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        return s[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return s


def parse_snapshot(text: str) -> Node:
    """Parse snapshot text into a tree under a synthetic '<root>' node."""
    root = Node(role="<root>", depth=-1)
    stack: list[Node] = [root]
    order = 0
    for raw in extract_yaml(text).splitlines():
        if not raw.strip():
            continue
        m = _LINE.match(raw)
        if not m:
            raise ValueError(f"Unparseable snapshot line: {raw!r}")
        depth = len(m["indent"]) // 2
        role = m["role"]
        inline = _unquote(m["inline"]) if m["inline"] is not None else None
        while stack[-1].depth >= depth:
            stack.pop()
        parent = stack[-1]
        if role.startswith("/"):                     # property line, e.g. /url
            parent.props[role] = inline or ""
            continue
        attrs: dict[str, str | bool] = {}
        ref = None
        for k, v in _ATTR.findall(m["attrs"]):
            if k == "ref":
                ref = v
            else:
                attrs[k] = v if v != "" else True
        name = m["name"].replace('\\"', '"') if m["name"] is not None else None
        node = Node(role=role, name=name, attrs=attrs, ref=ref, text=inline,
                    parent=parent, depth=depth, order=order)
        order += 1
        parent.children.append(node)
        stack.append(node)
    return root
