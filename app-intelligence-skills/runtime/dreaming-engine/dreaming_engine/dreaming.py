"""Dreaming: consolidate observation memory + execution outcomes into reviewable proposals.

Deterministic candidate generation with explicit evidence. It NEVER writes operational knowledge;
it only creates `pending` proposals. Ambiguous matches are reported as `unresolved`, not guessed.
"""
from __future__ import annotations

import json
import uuid
from collections import defaultdict
from itertools import combinations

from identity_resolver import char_similarity, name_similarity, rekey

MIN_MATCH_SIM = 0.5          # below this a missing/new pair is not considered related
MARGIN = 0.2                 # best match must beat the runner-up by this much, else ambiguous
AUTO_CONF, AUTO_SIM = 0.85, 0.75
STALE_FAILURES = 2
MISSING_STREAK = 2
DUP_SIM = 0.92


def _pid() -> str:
    return f"prp-{uuid.uuid4().hex[:12]}"


def _pkey(p: dict) -> str:
    return f"{p['type']}|{p['element_id']}|{json.dumps(p['change'], sort_keys=True)}"


def _now() -> str:
    from knowledge_client.store import now
    return now()


def _proposal(app, type_, element_id, confidence, summary, reasoning, obs_ids, change, similarity=None,
              details=None, eligible=False) -> dict:
    return {"schema_version": "1.0", "proposal_id": _pid(), "application_id": app, "type": type_, "status": "pending",
            "element_id": element_id, "confidence": round(confidence, 3), "auto_apply_eligible": eligible,
            "summary": summary, "reasoning": reasoning,
            "evidence": {"observation_ids": obs_ids, **({"similarity": similarity} if similarity is not None else {}),
                         "details": details or {}},
            "change": change, "created_at": _now()}


def _match_changes(store, app, obs, elements, unresolved) -> list[dict]:
    comp = obs["payload"]["comparison"]
    missing = [elements[i] for i in comp["missing"] if i in elements and elements[i]["status"] == "active"]
    live_keys = {e.get("identity_key") for e in elements.values() if e["status"] == "active"}
    new = [n for n in comp["new"] if n["key"] not in live_keys]          # skip already-consolidated
    pairs = []
    for m in missing:
        active = store.get("locator", app, m["element_id"], m.get("active_locator_version") or 0)
        for n in new:
            if active and active["recipe"].get("name") == n["name"]:
                continue        # recovery already switched the locator; metadata catch-up is an alias-update
            if m["role"] != n["role"] or m["identity_key"].rsplit("|", 2)[1] != n["component"][0]:
                continue
            names = [m["name"], *m.get("aliases", [])]
            sim = max(name_similarity(x, n["name"]) for x in names)
            if sim >= MIN_MATCH_SIM:
                pairs.append((sim, m, n))
    pairs.sort(key=lambda t: (-t[0], t[1]["element_id"], t[2]["name"]))
    used_m, used_n, out = set(), set(), []
    for sim, m, n in pairs:
        if m["element_id"] in used_m or id(n) in used_n:
            continue
        rival_n = max([s for s, mm, nn in pairs if mm is m and nn is not n] or [0.0])
        rival_m = max([s for s, mm, nn in pairs if nn is n and mm is not m] or [0.0])
        margin_ok = (sim - max(rival_n, rival_m)) >= MARGIN
        if not margin_ok:
            unresolved.append({"element_id": m["element_id"], "candidate_name": n["name"], "similarity": sim,
                               "reason": "ambiguous: another candidate scores within margin", "observation_id": obs["observation_id"]})
            continue
        same_comp_name = (n["component"][1] or "").casefold() == (m["identity_key"].rsplit("|", 1)[1])
        conf = 0.6 * sim + 0.25 + 0.15 * same_comp_name
        out.append(_proposal(
            app, "locator-update", m["element_id"], conf,
            f"{m['element_id']}: accessible name '{m['name']}' -> '{n['name']}'",
            f"'{m['name']}' disappeared from state '{obs['state_id']}' and a same-role control in the same component "
            f"appeared as '{n['name']}' (name similarity {sim}, unique best match by margin >= {MARGIN}). "
            f"Likely the same logical element with a renamed accessible name.",
            [obs["observation_id"]],
            {"old_name": m["name"], "new_name": n["name"], "new_identity_key": n["key"], "new_scope": n["scope"]},
            similarity=sim, details={"state_id": obs["state_id"], "component": n["component"]},
            eligible=(conf >= AUTO_CONF and sim >= AUTO_SIM)))
        used_m.add(m["element_id"]); used_n.add(id(n))
    return out


def dream(store, app: str) -> dict:
    """Review all history for `app`; persist and return new pending proposals plus unresolved items."""
    elements = {e["element_id"]: e for e in store.list_latest("element", app)}
    observations = store.observations(app)
    existing = {_pkey(p) for p in store.proposals(app) if p["status"] in ("pending", "applied")}
    proposals: list[dict] = []
    unresolved: list[dict] = []

    comps = [o for o in observations if o.get("payload", {}).get("comparison")]
    matched_ids: set[str] = set()
    for obs in comps:
        found = _match_changes(store, app, obs, elements, unresolved)
        matched_ids |= {p["element_id"] for p in found}
        proposals += found

    # consolidation across history: consecutive missing observations of the same element
    by_scope: dict[tuple, list[dict]] = defaultdict(list)
    for o in comps:
        by_scope[(o["page_id"], o["state_id"])].append(o)
    for (_, _), obs_list in by_scope.items():
        streak: dict[str, list[str]] = defaultdict(list)
        for o in obs_list:
            miss = set(o["payload"]["comparison"]["missing"])
            for eid in list(streak):
                if eid not in miss:
                    del streak[eid]
            for eid in miss:
                streak[eid].append(o["observation_id"])
        for eid, ids in streak.items():
            el = elements.get(eid)
            if len(ids) >= MISSING_STREAK and el and el["status"] == "active" and eid not in matched_ids:
                proposals.append(_proposal(
                    app, "mark-missing", eid, min(0.9, 0.5 + 0.2 * (len(ids) - 1)),
                    f"{eid} absent in {len(ids)} consecutive observations",
                    f"No same-role replacement was found and the element was missing in the last {len(ids)} "
                    f"comparisons of this state. Proposing to mark it missing (history is preserved).",
                    ids, {"status": "missing"}))

    # execution evidence: repeated failures of the active locator, no success since
    fails: dict[tuple, list[str]] = defaultdict(list)
    for o in observations:
        if o["kind"] != "action-result" or not o.get("element_id") or not o.get("locator_version"):
            continue
        k = (o["element_id"], o["locator_version"])
        if o["outcome"] == "success":
            fails[k] = []
        elif o["outcome"] in ("failure", "not-found", "ambiguous"):
            fails[k].append(o["observation_id"])
    for (eid, ver), ids in fails.items():
        el = elements.get(eid)
        loc = store.get("locator", app, eid, ver)
        if el and loc and len(ids) >= STALE_FAILURES and el.get("active_locator_version") == ver \
                and loc["status"] not in ("stale", "deprecated"):
            proposals.append(_proposal(
                app, "stale-locator", eid, min(0.95, 0.6 + 0.1 * len(ids)),
                f"{eid} locator v{ver} failed {len(ids)} times without a success",
                "Repeated execution failures with no intervening success indicate locator drift.",
                ids, {"locator_version": ver}))

    # a recovered locator whose name differs from the element metadata -> keep metadata consistent
    for eid, el in elements.items():
        if el["status"] != "active" or not el.get("active_locator_version"):
            continue
        loc = store.get("locator", app, eid, el["active_locator_version"])
        nm = (loc or {}).get("recipe", {}).get("name")
        if loc and nm and loc["status"] == "validated" and el.get("accessible_name") and nm != el["accessible_name"] \
                and loc.get("created_by") in ("execution-recovery", "dreaming"):
            proposals.append(_proposal(
                app, "alias-update", eid, 0.8,
                f"{eid}: record renamed accessible name '{el['accessible_name']}' -> '{nm}'",
                "A recovered locator was validated live and used successfully with a new accessible name, "
                "but the element metadata and identity key still carry the old name.",
                loc.get("evidence_observation_ids", []),
                {"old_name": el["accessible_name"], "new_name": nm,
                 "new_identity_key": rekey(el["identity_key"], nm)}, eligible=False))

    # near-duplicate identities
    act = [e for e in elements.values() if e["status"] == "active" and not e.get("repeating")]
    for a, b in combinations(sorted(act, key=lambda e: e["element_id"]), 2):
        if a["page_id"] == b["page_id"] and a["role"] == b["role"] and a["component_id"] == b["component_id"]:
            sim = char_similarity(a["name"], b["name"])
            if sim >= DUP_SIM:
                proposals.append(_proposal(
                    app, "merge-duplicates", b["element_id"], sim,
                    f"{b['element_id']} looks like a duplicate of {a['element_id']}",
                    f"Same page, role and component with near-identical names ({a['name']!r} vs {b['name']!r}). "
                    f"Merging requires approval; the two may be distinct controls.",
                    [], {"merge_into": a["element_id"]}, similarity=sim))

    fresh = []
    for p in proposals:
        if _pkey(p) in existing:
            continue
        existing.add(_pkey(p))
        store.save_proposal(p)
        fresh.append(p)
    return {"new_proposals": fresh, "unresolved": unresolved,
            "observations_reviewed": len(observations), "comparisons_reviewed": len(comps)}
