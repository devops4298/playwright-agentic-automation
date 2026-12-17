"""Snapshot-on-failure recovery: find the intended element in ONE fresh snapshot, deterministically."""
from __future__ import annotations

import uuid

from identity_resolver import name_similarity
from snapshot_parser import extract_candidates, parse_snapshot

from .locators import recipe_for, render_selector
from .store import KnowledgeStore, now

MIN_SIM, MARGIN = 0.6, 0.15


def find_candidate(store: KnowledgeStore, *, app: str, env: str, element_id: str, snapshot_text: str,
                   run_id: str | None = None, save: bool = False) -> dict:
    el = store.latest("element", app, element_id)
    if el is None:
        raise KeyError(f"element {element_id} not found")
    old = store.get("locator", app, element_id, el["active_locator_version"])
    names = [el["name"], *el.get("aliases", [])]
    cands = [c for c in extract_candidates(parse_snapshot(snapshot_text)) if c.name and c.role == el["role"]]
    comp_role = el["identity_key"].rsplit("|", 2)[1] if el.get("identity_key") else None
    scored = sorted(((max(name_similarity(n, c.name) for n in names) + (0.05 if c.component[0] == comp_role else 0.0), c)
                     for c in cands), key=lambda t: -t[0])
    top = [{"name": c.name, "similarity": round(s, 3), "component": list(c.component)} for s, c in scored[:3]]
    obs_id = f"obs-{uuid.uuid4().hex[:12]}"
    store.add_observation({
        "schema_version": "1.0", "observation_id": obs_id, "application_id": app, "environment_id": env,
        "kind": "snapshot", "source": "recovery", "captured_at": now(), "page_id": el["page_id"], "element_id": element_id,
        "temp_refs": {c.temp_ref: f"{c.role} '{c.name}'" for _, c in scored if c.temp_ref},
        "payload": {"recovery_for": element_id, "candidates": top}, "redacted": True, **({"run_id": run_id} if run_id else {})})
    if not scored or scored[0][0] < MIN_SIM:
        return {"verdict": "not-found", "candidates": top, "observation_id": obs_id}
    if len(scored) > 1 and scored[0][0] - scored[1][0] < MARGIN:
        return {"verdict": "ambiguous", "candidates": top, "observation_id": obs_id}
    best = scored[0][1]
    clash = sum(1 for c in cands if c.name == best.name) > 1
    scope = (old["recipe"].get("scope") if old and old["strategy"] == "scoped-chain" else None) or (best.scope if clash else None)
    strategy, recipe = recipe_for(best.role, best.name, scope)
    out = {"verdict": "unique", "candidates": top, "observation_id": obs_id, "name": best.name,
           "similarity": round(scored[0][0], 3), "recipe": recipe, "selector": render_selector(recipe), "saved": False}
    if save:
        new_doc = {"schema_version": "1.0", "element_id": element_id, "version": 1, "strategy": strategy, "recipe": recipe,
                   "status": "candidate", "created_by": "execution-recovery",
                   "evidence_observation_ids": [obs_id], "created_at": now()}
        if old:
            new_doc["supersedes_version"] = old["version"]
        loc, _ = store.put("locator", app, element_id, new_doc)
        if old and old["status"] != "deprecated":
            store.update_lifecycle("locator", app, element_id, old["version"], status="stale")
        store.put("element", app, element_id, {**el, "active_locator_version": loc["version"]})
        out.update(saved=True, locator_version=loc["version"], selector=render_selector(loc["recipe"]))
    return out
