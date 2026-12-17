"""Deterministic parser for Playwright MCP accessibility snapshots (YAML-ish).

Format verified live 2026-12-17 (see integrations/playwright-mcp.md, "Snapshot format").
Pure stdlib. Output is a role/name/context tree; refs are kept only as ephemeral
`ref` values and are never part of `Element.locator_hint`.

CLI: python snapshot_parser.py <snapshot.yml>   -> JSON of interactive elements
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

INTERACTIVE_ROLES = {
    "button", "link", "textbox", "checkbox", "radio", "combobox", "listbox",
    "option", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "switch",
    "slider", "spinbutton", "searchbox", "treeitem", "cell", "gridcell",
}
LANDMARK_ROLES = {
    "banner", "navigation", "main", "contentinfo", "complementary", "region",
    "form", "search", "dialog", "alertdialog", "heading", "table", "list", "tablist",
}
# Pure wrappers dropped from context paths.
WRAPPER_ROLES = {"generic", "group", "none", "presentation"}

_LINE = re.compile(r"^(?P<indent> *)- (?P<body>.*)$")
_QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
_ATTR = re.compile(r"\[([^\]]+)\]")
_ROLE = re.compile(r"[A-Za-z][\w-]*")


@dataclass
class Node:
    role: str
    name: str | None = None
    ref: str | None = None
    attrs: dict = field(default_factory=dict)  # flags -> True, key=value -> str
    text: str | None = None                    # inline text after ':'
    props: dict = field(default_factory=dict)  # e.g. {'url': '/x'}
    children: list["Node"] = field(default_factory=list)
    parent: "Node | None" = field(default=None, repr=False)

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def to_dict(self) -> dict:
        d = {"role": self.role}
        for k in ("name", "text"):
            if getattr(self, k) is not None:
                d[k] = getattr(self, k)
        if self.attrs:
            d["attrs"] = self.attrs
        if self.props:
            d["props"] = self.props
        if self.children:
            d["children"] = [c.to_dict() for c in self.children]
        return d  # ref intentionally omitted


def _unquote(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            return s[1:-1]
    if len(s) >= 2 and s[0] == s[-1] == "'":
        return s[1:-1].replace("''", "'")
    return s


def _parse_body(body: str) -> Node:
    if body.startswith("text:"):
        return Node(role="text", text=_unquote(body[5:]))
    if body.startswith("/"):
        key, _, val = body[1:].partition(":")
        return Node(role="prop", name=key, text=_unquote(val))
    m = _ROLE.match(body)
    if not m:
        raise ValueError(f"unparseable snapshot line: {body!r}")
    node = Node(role=m.group(0))
    rest = body[m.end():]
    q = re.match(r"\s+" + _QUOTED.pattern, rest)
    if q:
        node.name = json.loads(f'"{q.group(1)}"')
        rest = rest[q.end():]
    while True:
        a = re.match(r"\s*" + _ATTR.pattern, rest)
        if not a:
            break
        tok = a.group(1)
        if tok.startswith("ref="):
            node.ref = tok[4:]
        elif "=" in tok:
            k, v = tok.split("=", 1)
            node.attrs[k] = v
        else:
            node.attrs[tok] = True
        rest = rest[a.end():]
    rest = rest.strip()
    if rest.startswith(":"):
        inline = rest[1:].strip()
        if inline:
            node.text = _unquote(inline)
    elif rest:
        raise ValueError(f"trailing content in snapshot line: {body!r}")
    return node


def parse(text: str) -> Node:
    """Parse snapshot text into a synthetic root node (role='root')."""
    root = Node(role="root")
    stack: list[tuple[int, Node]] = [(-1, root)]
    for raw in text.splitlines():
        if not raw.strip():
            continue
        m = _LINE.match(raw)
        if not m:
            raise ValueError(f"unexpected snapshot line: {raw!r}")
        depth = len(m["indent"]) // 2
        node = _parse_body(m["body"])
        while stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1]
        if node.role == "prop":
            parent.props[node.name] = node.text
            continue
        node.parent = parent
        parent.children.append(node)
        stack.append((depth, node))
    return root


def parse_file(path) -> Node:
    return parse(Path(path).read_text())


def context_path(node: Node) -> list[str]:
    """Ancestors with wrappers collapsed, as 'role' or 'role:name' strings."""
    out = []
    p = node.parent
    while p is not None and p.role != "root":
        if p.role not in WRAPPER_ROLES:
            out.append(f"{p.role}:{p.name}" if p.name else p.role)
        p = p.parent
    return list(reversed(out))


def elements(root: Node) -> list[dict]:
    """Interactive elements with locator hints and uniqueness counts."""
    found = [n for n in root.walk() if n.role in INTERACTIVE_ROLES]
    counts: dict[tuple, int] = {}
    for n in found:
        counts[(n.role, n.name)] = counts.get((n.role, n.name), 0) + 1
    result = []
    for n in found:
        result.append({
            "role": n.role,
            "name": n.name,
            "state": {k: v for k, v in n.attrs.items() if k in
                      {"checked", "disabled", "expanded", "selected", "pressed", "required"}},
            "href": n.props.get("url"),
            "context": context_path(n),
            "locator_hint": {"role": n.role, "name": n.name, "name_match": "exact"},
            "role_name_count": counts[(n.role, n.name)],
            "ref": n.ref,  # ephemeral: allowed only in observation.temp_refs
        })
    return result


if __name__ == "__main__":
    print(json.dumps(elements(parse_file(sys.argv[1])), indent=2, ensure_ascii=False))
