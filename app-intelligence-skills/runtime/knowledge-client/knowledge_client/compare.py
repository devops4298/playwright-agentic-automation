"""Change detection: compare a fresh snapshot against canonical knowledge WITHOUT modifying it.

The result is stored as an observation (observation memory). Consolidation into operational
knowledge happens only through Dreaming proposals.
"""
from __future__ import annotations

import uuid

from identity_resolver import identity_key
from snapshot_parser import extract_candidates, parse_snapshot

from .ingest import sanitize_url
from .store import KnowledgeStore, now


def compare_snapshot(store: KnowledgeStore, *, app: str, env: str, page_id: str, state_id: str, url: str,
                     snapshot_text: str, source: str = "discovery", run_id: str | None = None) -> dict:
    cands = extract_candidates(parse_snapshot(snapshot_text))
    stored = [e for e in store.list_latest("element", app)
              if e["page_id"] == page_id and state_id in e.get("state_ids", []) and e["status"] == "active"
              and e.get("identity_key")]
    by_key = {e["identity_key"]: e for e in stored}
    seen: dict[str, object] = {}
    for c in cands:
        if c.name and c.name.strip():
            seen.setdefault(identity_key(page_id, c), c)
    unchanged = sorted(by_key[k]["element_id"] for k in seen if k in by_key)
    new = [{"key": k, "role": c.role, "name": c.name, "component": list(c.component), "scope": c.scope}
           for k, c in seen.items() if k not in by_key]
    missing = sorted(e["element_id"] for k, e in by_key.items() if k not in seen)
    obs_id = f"obs-{uuid.uuid4().hex[:12]}"
    store.add_observation({
        "schema_version": "1.0", "observation_id": obs_id, "application_id": app, "environment_id": env,
        "kind": "snapshot", "source": source, "captured_at": now(), "page_id": page_id, "state_id": state_id,
        "url": sanitize_url(url), "temp_refs": {c.temp_ref: f"{c.role} '{c.name}'" for c in seen.values() if c.temp_ref},
        "payload": {"comparison": {"unchanged": unchanged, "new": new, "missing": missing}},
        "redacted": True, **({"run_id": run_id} if run_id else {}),
    })
    return {"observation_id": obs_id, "unchanged": len(unchanged), "new": new, "missing": missing,
            "drift_detected": bool(new or missing)}
