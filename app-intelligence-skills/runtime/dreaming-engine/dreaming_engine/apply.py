"""Apply / reject / roll back proposals. Every apply is versioned; rollback restores prior state."""
from __future__ import annotations

import copy

from knowledge_client.store import now


def _restore_element(store, app: str, before: dict) -> None:
    doc = copy.deepcopy(before)
    doc.pop("version", None)
    store.put("element", app, doc["element_id"], doc)


def apply_proposal(store, proposal_id: str, decided_by: str, reason: str = "") -> dict:
    p = store.get_proposal(proposal_id)
    if p is None:
        raise KeyError(f"proposal {proposal_id} not found")
    if p["status"] != "pending":
        raise ValueError(f"proposal {proposal_id} is {p['status']}, not pending")
    app, eid, ch = p["application_id"], p["element_id"], p["change"]
    el = store.latest("element", app, eid)
    if el is None:
        raise KeyError(f"element {eid} not found")
    before = {"element": copy.deepcopy(el)}
    t = p["type"]

    if t == "locator-update":
        old = store.get("locator", app, eid, el["active_locator_version"])
        recipe = copy.deepcopy(old["recipe"]); recipe["name"] = ch["new_name"]
        loc, _ = store.put("locator", app, eid, {
            "schema_version": "1.0", "element_id": eid, "version": 1, "strategy": old["strategy"], "recipe": recipe,
            "status": "candidate", "created_by": "dreaming", "supersedes_version": old["version"],
            "evidence_observation_ids": p["evidence"]["observation_ids"], "created_at": now()})
        before["old_locator"] = {"version": old["version"], "status": old["status"]}
        before["new_locator_version"] = loc["version"]
        store.update_lifecycle("locator", app, eid, old["version"], status="deprecated")
        new_el = copy.deepcopy(el)
        new_el.update(name=ch["new_name"], accessible_name=ch["new_name"], identity_key=ch["new_identity_key"],
                      aliases=sorted(set(el.get("aliases", [])) | {ch["old_name"]}), active_locator_version=loc["version"])
        store.put("element", app, eid, new_el)
    elif t == "alias-update":
        new_el = copy.deepcopy(el)
        new_el.update(name=ch["new_name"], accessible_name=ch["new_name"], identity_key=ch["new_identity_key"],
                      aliases=sorted(set(el.get("aliases", [])) | {ch["old_name"]}))
        store.put("element", app, eid, new_el)
    elif t == "mark-missing":
        store.put("element", app, eid, {**el, "status": "missing"})
    elif t == "merge-duplicates":
        target = store.latest("element", app, ch["merge_into"])
        if target is None:
            raise KeyError(f"merge target {ch['merge_into']} not found")
        before["target"] = copy.deepcopy(target)
        store.put("element", app, eid, {**el, "status": "merged", "merged_into": target["element_id"]})
        store.put("element", app, target["element_id"], {
            **target, "aliases": sorted(set(target.get("aliases", [])) | {el["name"], *el.get("aliases", [])})})
    elif t == "stale-locator":
        loc = store.get("locator", app, eid, ch["locator_version"])
        before["locator"] = {"version": loc["version"], "status": loc["status"]}
        store.update_lifecycle("locator", app, eid, loc["version"], status="stale")
    else:
        raise ValueError(f"unknown proposal type {t}")

    p.update(status="applied", before=before, decided_by=decided_by, decided_at=now(), decision_reason=reason)
    return store.save_proposal(p)


def reject_proposal(store, proposal_id: str, decided_by: str, reason: str) -> dict:
    p = store.get_proposal(proposal_id)
    if p is None or p["status"] != "pending":
        raise ValueError(f"proposal {proposal_id} is not pending")
    p.update(status="rejected", decided_by=decided_by, decided_at=now(), decision_reason=reason)
    return store.save_proposal(p)


def rollback_proposal(store, proposal_id: str, decided_by: str, reason: str = "") -> dict:
    p = store.get_proposal(proposal_id)
    if p is None or p["status"] != "applied":
        raise ValueError(f"proposal {proposal_id} is not applied")
    app, eid, b = p["application_id"], p["element_id"], p["before"]
    _restore_element(store, app, b["element"])
    if "target" in b:
        _restore_element(store, app, b["target"])
    if p["type"] == "locator-update":
        store.update_lifecycle("locator", app, eid, b["new_locator_version"], status="deprecated")
        store.update_lifecycle("locator", app, eid, b["old_locator"]["version"], status=b["old_locator"]["status"])
    if p["type"] == "stale-locator":
        store.update_lifecycle("locator", app, eid, b["locator"]["version"], status=b["locator"]["status"])
    p.update(status="rolled-back", decided_by=decided_by, decided_at=now(), decision_reason=reason or p.get("decision_reason", ""))
    return store.save_proposal(p)
