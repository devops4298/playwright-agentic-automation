"""Execution recording and reporting. Observations feed Knowledge Management and Dreaming."""
from __future__ import annotations

import uuid
from collections import defaultdict

from .store import KnowledgeStore, now


def record_result(store: KnowledgeStore, *, app: str, env: str, run_id: str, step: int, outcome: str,
                  kind: str = "action-result", element_id: str | None = None, locator_version: int | None = None,
                  failure_reason: str | None = None, snapshot_required: bool = False, source: str = "execution",
                  page_id: str | None = None, state_id: str | None = None, step_text: str | None = None,
                  expects: bool = False, expected: str | None = None, actual: str | None = None,
                  evidence: list[str] | None = None) -> dict:
    obs = {
        "schema_version": "1.0", "observation_id": f"obs-{uuid.uuid4().hex[:12]}", "application_id": app,
        "environment_id": env, "kind": kind, "source": source, "captured_at": now(), "run_id": run_id,
        "outcome": outcome, "snapshot_required": snapshot_required, "redacted": True,
        "payload": {"step": step, "step_text": step_text, "expects": expects, "expected": expected, "actual": actual},
        **({"element_id": element_id} if element_id else {}), **({"locator_version": locator_version} if locator_version else {}),
        **({"failure_reason": failure_reason} if failure_reason else {}),
        **({"page_id": page_id} if page_id else {}), **({"state_id": state_id} if state_id else {}),
        **({"evidence_paths": evidence} if evidence else {}),
    }
    store.add_observation(obs)
    if kind == "action-result" and element_id and locator_version:
        loc = store.get("locator", app, element_id, locator_version)
        el = store.latest("element", app, element_id)
        if loc:
            st = dict(loc.get("stats", {}))
            fields: dict = {}
            if outcome == "success":
                st["success_count"] = st.get("success_count", 0) + 1; st["last_success_at"] = now()
                if loc["status"] in ("candidate", "stale", "ambiguous", "failed"):
                    fields.update(status="validated", validation={"match_count": 1, "visible": True, "last_validated_at": now()})
            else:
                st["failure_count"] = st.get("failure_count", 0) + 1; st["last_failure_at"] = now()
                st["last_failure_reason"] = failure_reason or outcome
                # Failures only add evidence. A locator becomes `stale` through recovery (new version saved)
                # or an approved stale-locator proposal, never from a single failed attempt.
                if outcome == "ambiguous":
                    fields["status"] = "ambiguous"
            store.update_lifecycle("locator", app, element_id, locator_version, stats=st, **fields)
        if el:
            es = dict(el.get("stats", {}))
            es["success_count" if outcome == "success" else "failure_count"] = es.get(
                "success_count" if outcome == "success" else "failure_count", 0) + 1
            es["last_seen_at"] = now()
            store.update_lifecycle("element", app, element_id, el["version"], stats=es)
    return obs


def build_report(store: KnowledgeStore, app: str, run_id: str, test_name: str = "") -> dict:
    obs = [o for o in store.observations(app) if o.get("run_id") == run_id]
    by_step: dict[int, list[dict]] = defaultdict(list)
    for o in obs:
        if "step" in o.get("payload", {}):
            by_step[o["payload"]["step"]].append(o)
    steps, first_try_hits, snapshot_steps, recovered, first_failed, asserts, asserts_ok = [], 0, 0, 0, 0, 0, 0
    action_steps = 0
    for n in sorted(by_step):
        acts = [o for o in by_step[n] if o["kind"] == "action-result"]
        ass = [o for o in by_step[n] if o["kind"] == "assertion-result"]
        expects = any(o["payload"].get("expects") for o in by_step[n])
        snap = any(o.get("snapshot_required") for o in acts)
        final = acts[-1] if acts else None
        if acts:
            action_steps += 1
            if acts[0]["outcome"] == "success" and not acts[0].get("snapshot_required"):
                first_try_hits += 1
            if acts[0]["outcome"] != "success":
                first_failed += 1
                if final["outcome"] == "success":
                    recovered += 1
        snapshot_steps += snap
        asserts += len(ass); asserts_ok += sum(a["outcome"] == "success" for a in ass)
        if not acts and not ass:
            status = "not-executed"
        elif final and final["outcome"] != "success":
            status = "blocked" if final["outcome"] in ("not-found", "ambiguous") else "failed"
        elif ass:
            status = "passed" if ass[-1]["outcome"] == "success" else "failed"
        elif expects:
            status = "unverified"
        else:
            status = "passed"
        steps.append({"step": n, "text": next((o["payload"].get("step_text") for o in by_step[n] if o["payload"].get("step_text")), None),
                      "status": status, "element_id": final.get("element_id") if final else None,
                      "locator_version_used": final.get("locator_version") if final else None,
                      "attempts": len(acts), "snapshot_required": snap, "recovered": bool(acts) and acts[0]["outcome"] != "success" and final["outcome"] == "success",
                      "failure_reasons": [o["failure_reason"] for o in acts if o.get("failure_reason")],
                      "assertions": [{"expected": a["payload"].get("expected"), "actual": a["payload"].get("actual"), "outcome": a["outcome"]} for a in ass],
                      "evidence": [p for o in by_step[n] for p in o.get("evidence_paths", [])]})
    statuses = [s["status"] for s in steps]
    if not steps:
        overall = "not-executed"
    elif "failed" in statuses:
        overall = "failed"
    elif "blocked" in statuses:
        overall = "blocked"
    elif "unverified" in statuses or asserts_ok == 0:
        overall = "incomplete"          # actions succeeded but nothing verified the outcome
    else:
        overall = "passed"
    rate = lambda a, b: round(a / b, 3) if b else None
    return {"schema_version": "1.0", "run_id": run_id, "application_id": app, "test_name": test_name, "status": overall,
            "steps": steps, "generated_at": now(),
            "metrics": {"action_steps": action_steps, "memory_hit_rate": rate(first_try_hits, action_steps),
                        "snapshot_fallback_steps": snapshot_steps, "snapshot_fallback_rate": rate(snapshot_steps, action_steps),
                        "recoveries": recovered, "recovery_success_rate": rate(recovered, first_failed),
                        "assertions": asserts, "assertions_passed": asserts_ok}}
