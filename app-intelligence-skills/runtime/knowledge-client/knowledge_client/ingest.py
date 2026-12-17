"""Deterministic discovery ingest: snapshot text -> observation + elements + candidate locators."""
from __future__ import annotations

import hashlib
import uuid
from collections import Counter
from urllib.parse import urlsplit

from identity_resolver import resolve_identities, slugify
from snapshot_parser import extract_candidates, parse_snapshot

from .locators import recipe_for, render_selector
from .store import KnowledgeStore, now

_COMPONENT_KIND = {"form": "form", "table": "table", "grid": "table", "navigation": "navigation",
                   "menu": "menu", "menubar": "menu", "toolbar": "toolbar", "dialog": "dialog",
                   "alertdialog": "dialog", "tablist": "tabs", "list": "list"}


def sanitize_url(url: str) -> str:
    """Keep scheme/host/path/fragment-route; drop userinfo and query values (may hold tokens)."""
    u = urlsplit(url)
    host = u.hostname or ""
    if u.port:
        host += f":{u.port}"
    query = "?" + "&".join(p.split("=")[0] + "=<redacted>" for p in u.query.split("&")) if u.query else ""
    frag = f"#{u.fragment}" if u.fragment.startswith("/") else ""
    return f"{u.scheme}://{host}{u.path}{query}{frag}"


def _component_id(role: str, name: str | None) -> str:
    return "page" if role == "page" else (slugify(f"{role} {name or ''}") or "page")


def ingest_snapshot(store: KnowledgeStore, *, app: str, env: str, page_id: str, state_id: str,
                    state_kind: str, url: str, id_prefix: str, snapshot_text: str,
                    overrides: dict[str, str] | None = None, source: str = "discovery",
                    run_id: str | None = None) -> dict:
    if store.latest("application", app, app) is None:
        raise ValueError(f"application '{app}' not initialised; run init-app first")
    cands = extract_candidates(parse_snapshot(snapshot_text))
    resolved, skipped = resolve_identities(cands, page_id, id_prefix,
                                           known=store.known_identities(app, page_id), overrides=overrides)
    # Any role+name that exists in more than one component must be scoped to stay unique.
    rn_groups = Counter((r.candidate.role, r.candidate.name) for r in resolved)

    captured = now()
    snap_hash = hashlib.sha1(snapshot_text.encode()).hexdigest()[:12]
    obs_id = f"obs-{uuid.uuid4().hex[:12]}"       # observations are unique events, even for identical content
    store.add_observation({
        "schema_version": "1.0", "observation_id": obs_id, "application_id": app, "environment_id": env,
        "kind": "snapshot", "source": source, "captured_at": captured, "page_id": page_id, "state_id": state_id,
        "url": sanitize_url(url),
        "temp_refs": {r.candidate.temp_ref: f"{r.candidate.role} '{r.candidate.name}'" for r in resolved if r.candidate.temp_ref},
        "payload": {"snapshot_sha1": snap_hash, "element_ids": [r.element_id for r in resolved],
                    "skipped_unnamed": len(skipped)},
        **({"run_id": run_id} if run_id else {}), "redacted": True,
    })

    # state membership across the page, used for distinguishing signatures
    existing = [e for e in store.list_latest("element", app) if e["page_id"] == page_id]
    in_other_states = {e["element_id"] for e in existing if set(e.get("state_ids", [])) - {state_id}}
    out_elements, components = [], {}
    for r in resolved:
        c = r.candidate
        comp_id = _component_id(*c.component)
        if c.component[0] != "page":
            components[comp_id] = {"component_id": comp_id, "name": c.component[1] or c.component[0],
                                   "kind": _COMPONENT_KIND.get(c.component[0], "section"), "role": c.component[0]}
        needs_scope = rn_groups[(c.role, c.name)] > 1 or "id-collision" in r.review_flags
        scope = [s for s in c.scope if s["role"] not in ("listitem", "row")] if r.repeating else c.scope
        strategy, recipe = recipe_for(c.role, c.name, scope if (needs_scope or r.repeating) else None)
        prev = store.latest("element", app, r.element_id)
        loc, _ = store.put("locator", app, r.element_id, {
            "schema_version": "1.0", "element_id": r.element_id, "version": 1, "strategy": strategy,
            "recipe": recipe, "status": "candidate", "created_by": "discovery",
            "evidence_observation_ids": [obs_id], "created_at": captured,
        })
        states = sorted(set((prev or {}).get("state_ids", [])) | {state_id})
        el, _ = store.put("element", app, r.element_id, {
            "schema_version": "1.0", "application_id": app, "element_id": r.element_id, "page_id": page_id,
            "state_ids": states, "component_id": comp_id, "name": c.name, "role": c.role,
            "accessible_name": c.name, "active_locator_version": (prev or {}).get("active_locator_version") or loc["version"],
            "status": "active", "repeating": r.repeating, **({"options": c.options} if c.options else {}), "review_flags": r.review_flags, "identity_key": r.key,
            "observation_refs": sorted(set((prev or {}).get("observation_refs", [])) | {obs_id}),
        })
        active = store.get("locator", app, r.element_id, el["active_locator_version"]) or loc
        out_elements.append({"element_id": r.element_id, "role": c.role, "name": c.name, "repeating": r.repeating,
                             "instances": r.instance_count, "review_flags": r.review_flags,
                             "locator_version": active["version"], "locator_status": active["status"],
                             "selector": render_selector(active["recipe"])})

    # page + state record
    # Prefer stable form controls over links, and main content over footer/banner chrome.
    comp_of = {r.element_id: r.candidate.component[0] for r in resolved}
    rank = lambda e: (comp_of[e["element_id"]] in ("contentinfo", "banner"), e["role"] == "link")
    sig_pool = sorted((e for e in out_elements if not e["repeating"]), key=rank)   # stable: keeps doc order within a rank
    distinct = [e["element_id"] for e in sig_pool if e["element_id"] not in in_other_states]
    signature = (distinct or [e["element_id"] for e in sig_pool])[:3]
    page = store.latest("page", app, page_id) or {
        "schema_version": "1.0", "application_id": app, "page_id": page_id,
        "name": page_id.replace("-", " ").title(), "route_pattern": urlsplit(url).path or "/", "states": [], "components": []}
    page["states"] = [s for s in page["states"] if s["state_id"] != state_id] + [{
        "state_id": state_id, "name": state_id.replace("-", " ").title(), "kind": state_kind,
        "signature": {"url_pattern": urlsplit(url).path or "/", "signature_elements": signature}}]
    merged = {c["component_id"]: c for c in page.get("components", [])} | components
    page["components"] = [merged[k] for k in sorted(merged)]
    store.put("page", app, page_id, page)
    return {"observation_id": obs_id, "elements": out_elements,
            "skipped_unnamed": len(skipped), "state_signature": signature,
            "needs_review": [e["element_id"] for e in out_elements if e["review_flags"]]}
