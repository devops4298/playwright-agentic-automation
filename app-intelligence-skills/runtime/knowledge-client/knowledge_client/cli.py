"""aik: deterministic CLI used by agents. All output is JSON on stdout."""
from __future__ import annotations

import argparse
import json
import os
import sys

from .ingest import ingest_snapshot
from .locators import render_selector
from .store import KnowledgeStore, now

DEFAULT_DB = "knowledge/knowledge.db"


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
        elif a.cmd == "export":
            st.export_json(a.app, a.out); _out({"exported_to": a.out})
    except (ValueError, KeyError) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
