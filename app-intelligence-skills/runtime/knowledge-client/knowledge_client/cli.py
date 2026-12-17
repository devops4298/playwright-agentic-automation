"""aik: deterministic CLI used by agents. All output is JSON on stdout."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .compare import compare_snapshot
from .ingest import ingest_snapshot
from .queries import search_elements, state_info
from .recover import find_candidate
from .results import build_report, record_result
from .locators import render_selector
from .store import KnowledgeStore, now

DEFAULT_DB = "knowledge/knowledge.db"
GOLDEN_DEFAULT = os.path.join(os.environ.get("AIK_ROOT", "."), "evals", "golden")


def _out(obj):
    print(json.dumps(obj, indent=2, sort_keys=True))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="aik")
    ap.add_argument("--db", default=os.environ.get("AIK_DB", DEFAULT_DB))
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init-app"); s.add_argument("--app", required=True); s.add_argument("--name", required=True)
    s.add_argument("--env", required=True); s.add_argument("--base-url", required=True)

    s = sub.add_parser("ingest", help="record a snapshot file as an observation and extract elements")
    for a in ("app", "env", "page", "state", "url", "id-prefix", "snapshot"):
        s.add_argument(f"--{a}", required=True)
    s.add_argument("--state-kind", default="default")
    s.add_argument("--overrides", help="JSON file: {'role|accessible name': 'element.id'}")

    s = sub.add_parser("lookup", help="exact element lookup by stable ID, with active locator and selector")
    s.add_argument("--app", required=True); s.add_argument("--element-id", required=True)

    s = sub.add_parser("list-elements"); s.add_argument("--app", required=True); s.add_argument("--page")

    s = sub.add_parser("mark-locator", help="record a live validation result for a locator version")
    s.add_argument("--app", required=True); s.add_argument("--element-id", required=True)
    s.add_argument("--version", type=int, required=True)
    s.add_argument("--status", required=True, choices=["validated", "ambiguous", "failed", "stale"])
    s.add_argument("--match-count", type=int, required=True); s.add_argument("--visible", action="store_true")
    s.add_argument("--enabled", action="store_true")

    s = sub.add_parser("compare", help="diff a fresh snapshot against canonical knowledge (read-only; records an observation)")
    for x in ("app", "env", "page", "state", "url", "snapshot"):
        s.add_argument(f"--{x}", required=True)
    s.add_argument("--run-id")

    s = sub.add_parser("dream", help="consolidate history into pending proposals"); s.add_argument("--app", required=True)
    s = sub.add_parser("proposals"); s.add_argument("--app", required=True); s.add_argument("--status")
    s = sub.add_parser("apply", help="apply a pending proposal"); s.add_argument("--proposal", required=True)
    s.add_argument("--approved-by", required=True); s.add_argument("--reason", default="")
    s = sub.add_parser("apply-eligible", help="apply only auto-eligible proposals under an explicit policy name")
    s.add_argument("--app", required=True); s.add_argument("--policy", required=True)
    s = sub.add_parser("reject"); s.add_argument("--proposal", required=True)
    s.add_argument("--rejected-by", required=True); s.add_argument("--reason", required=True)
    s = sub.add_parser("rollback"); s.add_argument("--proposal", required=True)
    s.add_argument("--by", required=True); s.add_argument("--reason", default="")
    s = sub.add_parser("history", help="all versions of an entity")
    s.add_argument("--app", required=True); s.add_argument("--kind", required=True, choices=["application", "page", "element", "locator"])
    s.add_argument("--key", required=True)
    s = sub.add_parser("set-active-locator", help="point an element at a specific locator version (rollback)")
    s.add_argument("--app", required=True); s.add_argument("--element-id", required=True); s.add_argument("--version", type=int, required=True)

    s = sub.add_parser("search", help="shortlist elements for a business description (agent picks)")
    s.add_argument("--app", required=True); s.add_argument("--query", required=True)
    s.add_argument("--page"); s.add_argument("--role"); s.add_argument("--limit", type=int, default=5)
    s = sub.add_parser("state-info", help="signature probes to establish the current state without a snapshot")
    s.add_argument("--app", required=True); s.add_argument("--page", required=True); s.add_argument("--state")
    s = sub.add_parser("record-result", help="record an action or assertion result for a test step")
    for x in ("app", "env", "run-id", "outcome"):
        s.add_argument(f"--{x}", required=True)
    s.add_argument("--step", type=int, required=True)
    s.add_argument("--kind", default="action-result", choices=["action-result", "assertion-result"])
    s.add_argument("--element-id"); s.add_argument("--locator-version", type=int); s.add_argument("--failure-reason")
    s.add_argument("--snapshot-required", action="store_true"); s.add_argument("--source", default="execution", choices=["execution", "recovery"])
    s.add_argument("--page"); s.add_argument("--state"); s.add_argument("--step-text"); s.add_argument("--expects", action="store_true")
    s.add_argument("--expected"); s.add_argument("--actual"); s.add_argument("--evidence", action="append")
    s = sub.add_parser("recover", help="find an element in ONE fresh snapshot and optionally save a new locator version")
    for x in ("app", "env", "element-id", "snapshot"):
        s.add_argument(f"--{x}", required=True)
    s.add_argument("--run-id"); s.add_argument("--save", action="store_true")
    s = sub.add_parser("report"); s.add_argument("--app", required=True); s.add_argument("--run-id", required=True)
    s.add_argument("--test-name", default="")

    s = sub.add_parser("eval", help="run the golden evaluation; exit 1 if any threshold is violated")
    s.add_argument("--golden", default=GOLDEN_DEFAULT); s.add_argument("--live-summary")

    s = sub.add_parser("export"); s.add_argument("--app", required=True); s.add_argument("--out", required=True)

    a = ap.parse_args(argv)
    st = KnowledgeStore(a.db)
    try:
        if a.cmd == "init-app":
            doc, _ = st.put("application", a.app, a.app, {
                "schema_version": "1.0", "application_id": a.app, "name": a.name, "created_at": now(),
                "environments": [{"environment_id": a.env, "name": a.env, "base_url": a.base_url}]})
            _out(doc)
        elif a.cmd == "ingest":
            ov = json.load(open(a.overrides)) if a.overrides else None
            _out(ingest_snapshot(st, app=a.app, env=a.env, page_id=a.page, state_id=a.state, state_kind=a.state_kind,
                                 url=a.url, id_prefix=a.id_prefix, snapshot_text=open(a.snapshot).read(), overrides=ov))
        elif a.cmd == "lookup":
            el = st.latest("element", a.app, a.element_id)
            if not el:
                _out({"found": False, "element_id": a.element_id, "reason": "knowledge-missing"}); return 2
            loc = st.get("locator", a.app, a.element_id, el["active_locator_version"])
            _out({"found": True, "element": el, "locator": loc, "selector": render_selector(loc["recipe"]) if loc else None})
        elif a.cmd == "list-elements":
            els = [e for e in st.list_latest("element", a.app) if not a.page or e["page_id"] == a.page]
            _out([{k: e[k] for k in ("element_id", "role", "name", "page_id", "state_ids", "status")} for e in els])
        elif a.cmd == "mark-locator":
            doc = st.update_lifecycle("locator", a.app, a.element_id, a.version, status=a.status,
                                      validation={"match_count": a.match_count, "visible": a.visible,
                                                  "enabled": a.enabled, "last_validated_at": now()})
            _out(doc)
        elif a.cmd == "compare":
            _out(compare_snapshot(st, app=a.app, env=a.env, page_id=a.page, state_id=a.state, url=a.url,
                                  snapshot_text=open(a.snapshot).read(), run_id=a.run_id))
        elif a.cmd == "dream":
            from dreaming_engine import dream
            _out(dream(st, a.app))
        elif a.cmd == "proposals":
            _out([{k: p[k] for k in ("proposal_id", "type", "status", "element_id", "confidence", "auto_apply_eligible", "summary")}
                  for p in st.proposals(a.app, a.status)])
        elif a.cmd == "apply":
            from dreaming_engine import apply_proposal
            _out(apply_proposal(st, a.proposal, a.approved_by, a.reason))
        elif a.cmd == "apply-eligible":
            from dreaming_engine import apply_proposal
            _out([apply_proposal(st, p["proposal_id"], f"policy:{a.policy}", "auto_apply_eligible")["proposal_id"]
                  for p in st.proposals(a.app, "pending") if p.get("auto_apply_eligible")])
        elif a.cmd == "reject":
            from dreaming_engine import reject_proposal
            _out(reject_proposal(st, a.proposal, a.rejected_by, a.reason))
        elif a.cmd == "rollback":
            from dreaming_engine import rollback_proposal
            _out(rollback_proposal(st, a.proposal, a.by, a.reason))
        elif a.cmd == "history":
            _out(st.history(a.kind, a.app, a.key))
        elif a.cmd == "set-active-locator":
            el = st.latest("element", a.app, a.element_id)
            if el is None or st.get("locator", a.app, a.element_id, a.version) is None:
                raise KeyError("element or locator version not found")
            _out(st.put("element", a.app, a.element_id, {**el, "active_locator_version": a.version})[0])
        elif a.cmd == "search":
            _out(search_elements(st, a.app, a.query, a.page, a.role, a.limit))
        elif a.cmd == "state-info":
            _out(state_info(st, a.app, a.page, a.state))
        elif a.cmd == "record-result":
            o = record_result(st, app=a.app, env=a.env, run_id=a.run_id, step=a.step, outcome=a.outcome, kind=a.kind,
                              element_id=a.element_id, locator_version=a.locator_version, failure_reason=a.failure_reason,
                              snapshot_required=a.snapshot_required, source=a.source, page_id=a.page, state_id=a.state,
                              step_text=a.step_text, expects=a.expects, expected=a.expected, actual=a.actual, evidence=a.evidence)
            _out({"recorded": o["observation_id"]})
        elif a.cmd == "recover":
            _out(find_candidate(st, app=a.app, env=a.env, element_id=a.element_id, snapshot_text=open(a.snapshot).read(),
                                run_id=a.run_id, save=a.save))
        elif a.cmd == "report":
            _out(build_report(st, a.app, a.run_id, a.test_name))
        elif a.cmd == "eval":
            from evaluation_runner import run_all
            res = run_all(a.golden, a.live_summary)
            _out(res)
            return 0 if res["passed"] else 1
        elif a.cmd == "export":
            st.export_json(a.app, a.out); _out({"exported_to": a.out})
    except (ValueError, KeyError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
