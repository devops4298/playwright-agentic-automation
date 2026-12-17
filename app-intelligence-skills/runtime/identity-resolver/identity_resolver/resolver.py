"""Deterministic stable-identity assignment.

Guarantees:
- IDs never derive from snapshot refs, document order, or counters.
- Same logical element -> same ID across snapshots (identity key = page|role|name|component).
- Previously assigned IDs (`known`) always win, so renaming rules can't churn identities.
- Collisions are never merged silently: they are disambiguated deterministically AND flagged.
- The same control repeated N times in one component (e.g. a checkbox per row) is ONE identity
  marked `repeating`; callers scope to an instance.
"""
from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field

from snapshot_parser import Candidate

ROLE_SUFFIX = {
    "textbox": "input", "searchbox": "search", "button": "button", "link": "link",
    "checkbox": "checkbox", "radio": "radio", "combobox": "select", "listbox": "listbox",
    "option": "option", "tab": "tab", "menuitem": "menu-item", "menuitemcheckbox": "menu-item",
    "menuitemradio": "menu-item", "switch": "switch", "slider": "slider",
    "spinbutton": "spinner", "treeitem": "tree-item",
}
_DYNAMIC = re.compile(r"\d{3,}")


def slugify(text: str | None) -> str:
    t = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    t = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return t


def _norm(text: str | None) -> str:
    return " ".join((text or "").split()).casefold()


def identity_key(page_id: str, c: Candidate) -> str:
    return "|".join([page_id, c.role, _norm(c.name), c.component[0], _norm(c.component[1])])


@dataclass
class ResolvedElement:
    element_id: str
    candidate: Candidate               # first instance in document order
    instance_count: int = 1
    repeating: bool = False
    review_flags: list[str] = field(default_factory=list)
    key: str = ""
    reused: bool = False               # ID came from `known`/`overrides`


def resolve_identities(
    candidates: list[Candidate],
    page_id: str,
    id_prefix: str,
    known: dict[str, str] | None = None,
    overrides: dict[str, str] | None = None,
) -> tuple[list[ResolvedElement], list[Candidate]]:
    """Return (resolved elements in document order, skipped unnamed candidates).

    known:     identity_key -> element_id already in the knowledge base.
    overrides: identity_key or "role|name" -> element_id chosen by the agent (business naming).
    """
    known, overrides = known or {}, overrides or {}
    groups: dict[str, list[Candidate]] = {}
    skipped: list[Candidate] = []
    for c in candidates:
        if not (c.name and c.name.strip()):
            skipped.append(c)
            continue
        groups.setdefault(identity_key(page_id, c), []).append(c)

    resolved: list[ResolvedElement] = []
    taken: dict[str, str] = {}                     # element_id -> key that owns it
    # known IDs are claimed first so new elements can never steal them
    for key, members in groups.items():
        first = members[0]
        eid = overrides.get(key) or overrides.get(f"{first.role}|{first.name}") or known.get(key)
        if eid:
            taken[eid] = key
            resolved.append(ResolvedElement(eid, first, len(members), len(members) > 1,
                                            key=key, reused=True))
    reused = {r.key for r in resolved}
    for key, members in groups.items():
        if key in reused:
            continue
        first = members[0]
        suffix = ROLE_SUFFIX.get(first.role, slugify(first.role))
        base = f"{id_prefix}.{slugify(first.name) or 'unnamed'}-{suffix}"
        flags: list[str] = []
        eid = base
        if eid in taken:                           # same name+role elsewhere: qualify by component
            flags.append("id-collision")
            comp = slugify(f"{first.component[0]} {first.component[1] or ''}")
            eid = f"{base}-in-{comp}"
            n = 2
            while eid in taken:
                eid = f"{base}-in-{comp}-{n}"
                n += 1
        if _DYNAMIC.search(first.name or ""):
            flags.append("dynamic-name")
        taken[eid] = key
        resolved.append(ResolvedElement(eid, first, len(members), len(members) > 1, flags, key))
    resolved.sort(key=lambda r: r.candidate.order)
    return resolved, skipped


def name_similarity(a: str | None, b: str | None) -> float:
    """Deterministic name similarity in [0,1]: blend of character ratio and token containment."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(re.findall(r"\w+", na)), set(re.findall(r"\w+", nb))
    overlap = len(ta & tb) / min(len(ta), len(tb)) if ta and tb else 0.0
    return round(0.6 * ratio + 0.4 * overlap, 4)


def rekey(key: str, new_name: str) -> str:
    """Replace the name component of an identity key (page|role|name|comp_role|comp_name)."""
    head, comp_role, comp_name = key.rsplit("|", 2)
    page, role, _ = head.split("|", 2)
    return "|".join([page, role, _norm(new_name), comp_role, comp_name])


def char_similarity(a: str | None, b: str | None) -> float:
    """Pure character-level ratio (used for near-duplicate detection, where plurals/typos matter)."""
    na, nb = _norm(a), _norm(b)
    return round(difflib.SequenceMatcher(None, na, nb).ratio(), 4) if na and nb else 0.0
