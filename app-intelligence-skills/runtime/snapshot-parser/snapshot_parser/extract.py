"""Turn a parsed snapshot into element candidates with component context (no identities yet)."""
from __future__ import annotations

from dataclasses import dataclass, field

from .parser import Node

INTERACTIVE = {
    "button", "link", "textbox", "searchbox", "checkbox", "radio", "combobox", "listbox",
    "option", "menuitem", "menuitemcheckbox", "menuitemradio", "tab", "switch", "slider",
    "spinbutton", "treeitem",
}
# Roles that form a UI component (context for an element).
COMPONENT_ROLES = {
    "form", "navigation", "dialog", "alertdialog", "table", "grid", "list", "region", "banner",
    "contentinfo", "main", "complementary", "toolbar", "tablist", "menu", "menubar", "search",
    "row", "listitem", "article", "group", "tabpanel", "tree",
}
# Container roles that are meaningful as locator scope even when the container has no name.
SCOPE_ROLES = COMPONENT_ROLES - {"group", "article", "region"}
ROW_LIKE = {"row", "listitem"}


@dataclass
class Candidate:
    role: str
    name: str | None
    order: int
    component: tuple[str, str | None]                      # nearest (role, name) container, or ("page", None)
    scope: list[dict[str, str]] = field(default_factory=list)  # ancestor containers, outermost first
    url: str | None = None
    states: dict[str, str | bool] = field(default_factory=dict)
    temp_ref: str | None = None                            # EPHEMERAL; observation evidence only
    options: list[str] = field(default_factory=list)       # values of a native select (combobox)


def _ctx(node: Node):
    chain = [a for a in node.ancestors() if a.role in COMPONENT_ROLES]
    chain.reverse()                                        # outermost first
    return chain


def extract_candidates(root: Node) -> list[Candidate]:
    out: list[Candidate] = []
    for n in root.walk():
        if n.role not in INTERACTIVE:
            continue
        if n.role == "option" and any(a.role == "combobox" for a in n.ancestors()):
            continue            # values of a select, not independent controls
        chain = _ctx(n)
        comp_chain = [a for a in chain if a.role not in ROW_LIKE]   # rows are instances, not components
        comp = (comp_chain[-1].role, comp_chain[-1].name) if comp_chain else ("page", None)
        scope = [{"role": a.role, **({"name": a.name} if a.name else {})}
                 for a in chain if a.role in SCOPE_ROLES]
        out.append(Candidate(
            role=n.role, name=n.name, order=n.order, component=comp, scope=scope,
            url=n.props.get("/url"),
            states={k: v for k, v in n.attrs.items() if k in
                    {"checked", "disabled", "expanded", "selected", "pressed", "required", "readonly"}},
            temp_ref=n.ref,
            options=[c.name for c in n.children if c.role == "option" and c.name] if n.role == "combobox" else [],
        ))
    return out
