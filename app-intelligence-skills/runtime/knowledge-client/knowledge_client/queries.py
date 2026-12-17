"""Deterministic retrieval helpers for execution. Exact lookup first; token scoring only to shortlist."""
from __future__ import annotations

import re

from identity_resolver import name_similarity

from .locators import render_selector
from .store import KnowledgeStore


def search_elements(store: KnowledgeStore, app: str, query: str, page_id: str | None = None,
                    role: str | None = None, limit: int = 5) -> list[dict]:
    q = re.findall(r"\w+", query.casefold())
    out = []
    for e in store.list_latest("element", app):
        if e["status"] != "active" or (page_id and e["page_id"] != page_id) or (role and e["role"] != role):
            continue
        id_tokens = set(re.findall(r"\w+", e["element_id"].casefold()))
        tok = len(set(q) & id_tokens) / len(set(q)) if q else 0.0
        names = [e["name"], *e.get("aliases", [])]
        score = max(max(name_similarity(query, n) for n in names), tok)
        if score > 0.3:
            out.append({"element_id": e["element_id"], "role": e["role"], "name": e["name"], "page_id": e["page_id"],
                        "state_ids": e.get("state_ids", []), "repeating": e.get("repeating", False), "score": round(score, 3)})
    return sorted(out, key=lambda r: (-r["score"], r["element_id"]))[:limit]


def state_info(store: KnowledgeStore, app: str, page_id: str, state_id: str | None = None) -> dict:
    page = store.latest("page", app, page_id)
    if page is None:
        return {"found": False, "reason": "knowledge-missing"}
    states = [s for s in page["states"] if not state_id or s["state_id"] == state_id]
    out = []
    for s in states:
        probes = []
        for eid in s["signature"]["signature_elements"]:
            el = store.latest("element", app, eid)
            loc = store.get("locator", app, eid, el["active_locator_version"]) if el else None
            if loc:
                probes.append({"element_id": eid, "selector": render_selector(loc["recipe"])})
        out.append({"state_id": s["state_id"], "kind": s["kind"], "url_pattern": s["signature"].get("url_pattern"),
                    "signature_probes": probes, "entered_from": s.get("entered_from", [])})
    return {"found": True, "page_id": page_id, "route_pattern": page["route_pattern"], "states": out}
