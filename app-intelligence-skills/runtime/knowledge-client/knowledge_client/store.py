"""SQLite knowledge store: schema-validated, versioned canonical docs + append-only observations."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

SCHEMA_DIR = Path(__file__).resolve().parents[3] / "schemas"
KINDS = ("application", "page", "element", "locator")
# Fields that do not constitute a new version of an entity (lifecycle, evidence, bookkeeping).
_COMMON_VOLATILE = {"version", "created_at", "knowledge_version", "stats"}
_VOLATILE = {
    "application": _COMMON_VOLATILE,
    "page": _COMMON_VOLATILE,
    "element": _COMMON_VOLATILE | {"observation_refs"},
    # a locator version is its recipe; status/validation are lifecycle updated in place
    "locator": _COMMON_VOLATILE | {"status", "validation", "evidence_observation_ids", "created_by", "supersedes_version"},
}

_DDL = """
CREATE TABLE IF NOT EXISTS docs(
  kind TEXT NOT NULL, app TEXT NOT NULL, key TEXT NOT NULL, version INTEGER NOT NULL,
  doc TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(kind, app, key, version));
CREATE TABLE IF NOT EXISTS observations(
  observation_id TEXT PRIMARY KEY, app TEXT NOT NULL, doc TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS proposals(
  proposal_id TEXT PRIMARY KEY, app TEXT NOT NULL, doc TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _canon(kind: str, doc: dict) -> str:
    return json.dumps({k: v for k, v in doc.items() if k not in _VOLATILE[kind]}, sort_keys=True)


class KnowledgeStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(_DDL)
        self._validators = {
            k: Draft202012Validator(json.loads((SCHEMA_DIR / f"{k}.schema.json").read_text()))
            for k in (*KINDS, "observation", "proposal")
        }

    def _validate(self, kind: str, doc: dict) -> None:
        errs = sorted(self._validators[kind].iter_errors(doc), key=lambda e: list(e.path))
        if errs:
            raise ValueError(f"invalid {kind}: " + "; ".join(f"{'/'.join(map(str, e.path))}: {e.message}" for e in errs))

    # ---- versioned canonical docs -------------------------------------------------------
    def latest(self, kind: str, app: str, key: str) -> dict | None:
        row = self.db.execute("SELECT doc FROM docs WHERE kind=? AND app=? AND key=? ORDER BY version DESC LIMIT 1",
                              (kind, app, key)).fetchone()
        return json.loads(row[0]) if row else None

    def get(self, kind: str, app: str, key: str, version: int) -> dict | None:
        row = self.db.execute("SELECT doc FROM docs WHERE kind=? AND app=? AND key=? AND version=?",
                              (kind, app, key, version)).fetchone()
        return json.loads(row[0]) if row else None

    def history(self, kind: str, app: str, key: str) -> list[dict]:
        rows = self.db.execute("SELECT doc FROM docs WHERE kind=? AND app=? AND key=? ORDER BY version",
                               (kind, app, key)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def put(self, kind: str, app: str, key: str, doc: dict) -> tuple[dict, bool]:
        """Append a new version if content changed. Returns (stored doc, created_new_version)."""
        doc = dict(doc)
        cur = self.latest(kind, app, key)
        if cur is not None and _canon(kind, cur) == _canon(kind, doc):
            return cur, False
        version = (cur.get("version") or cur.get("knowledge_version") or 0) + 1 if cur else 1
        if kind == "application":            # application schema versions via knowledge_version
            doc["knowledge_version"] = version
            doc.pop("version", None)
        else:
            doc["version"] = version
        self._validate(kind, doc)
        self.db.execute("INSERT INTO docs VALUES(?,?,?,?,?,?)",
                        (kind, app, key, version, json.dumps(doc, sort_keys=True), now()))
        self.db.commit()
        return doc, True

    def update_lifecycle(self, kind: str, app: str, key: str, version: int, **fields: Any) -> dict:
        """Update lifecycle fields (status, validation, stats) of an existing version in place."""
        doc = self.get(kind, app, key, version)
        if doc is None:
            raise KeyError(f"{kind} {key} v{version} not found")
        doc.update(fields)
        self._validate(kind, doc)
        self.db.execute("UPDATE docs SET doc=? WHERE kind=? AND app=? AND key=? AND version=?",
                        (json.dumps(doc, sort_keys=True), kind, app, key, version))
        self.db.commit()
        return doc

    def list_latest(self, kind: str, app: str) -> list[dict]:
        rows = self.db.execute(
            "SELECT d.doc FROM docs d JOIN (SELECT key, MAX(version) v FROM docs WHERE kind=? AND app=? GROUP BY key) m "
            "ON d.key=m.key AND d.version=m.v WHERE d.kind=? AND d.app=? ORDER BY d.key", (kind, app, kind, app)).fetchall()
        return [json.loads(r[0]) for r in rows]

    # ---- observations (append-only) ------------------------------------------------------
    def add_observation(self, doc: dict) -> dict:
        self._validate("observation", doc)
        self.db.execute("INSERT INTO observations VALUES(?,?,?,?)",
                        (doc["observation_id"], doc["application_id"], json.dumps(doc, sort_keys=True), now()))
        self.db.commit()
        return doc

    def observations(self, app: str) -> list[dict]:
        return [json.loads(r[0]) for r in self.db.execute(
            "SELECT doc FROM observations WHERE app=? ORDER BY rowid", (app,))]

    # ---- proposals -----------------------------------------------------------------------
    def save_proposal(self, doc: dict) -> dict:
        self._validate("proposal", doc)
        self.db.execute("INSERT OR REPLACE INTO proposals VALUES(?,?,?,COALESCE((SELECT created_at FROM proposals WHERE proposal_id=?),?))",
                        (doc["proposal_id"], doc["application_id"], json.dumps(doc, sort_keys=True), doc["proposal_id"], now()))
        self.db.commit()
        return doc

    def get_proposal(self, proposal_id: str) -> dict | None:
        row = self.db.execute("SELECT doc FROM proposals WHERE proposal_id=?", (proposal_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def proposals(self, app: str, status: str | None = None) -> list[dict]:
        docs = [json.loads(r[0]) for r in self.db.execute(
            "SELECT doc FROM proposals WHERE app=? ORDER BY created_at, proposal_id", (app,))]
        return [d for d in docs if status is None or d["status"] == status]

    # ---- helpers -------------------------------------------------------------------------
    def known_identities(self, app: str, page_id: str) -> dict[str, str]:
        """identity_key -> element_id for elements previously recorded on a page."""
        out = {}
        for el in self.list_latest("element", app):
            if el["page_id"] == page_id and el.get("identity_key"):
                out[el["identity_key"]] = el["element_id"]
        return out

    def export_json(self, app: str, out_dir: str | Path) -> None:
        out = Path(out_dir)
        for kind in KINDS:
            for doc in self.list_latest(kind, app):
                key = doc.get("element_id") or doc.get("page_id") or doc.get("application_id")
                p = out / f"{kind}s" / f"{key}.json"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
