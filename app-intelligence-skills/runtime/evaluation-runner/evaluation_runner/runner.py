"""Offline golden evaluation of the deterministic parts of all three capabilities.

Metrics that need a live browser and an agent (page/state discovery against a real app, autonomous
completion rate, snapshot fallback frequency) come from the live lifecycle eval's summary file
(`--live-summary`). Nothing here is optimised for autonomy at the expense of correctness: refusal
cases (ambiguous / not found) count as failures if the runtime guesses.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from dreaming_engine import dream
from knowledge_client.compare import compare_snapshot
from knowledge_client.ingest import ingest_snapshot
from knowledge_client.queries import search_elements
from knowledge_client.recover import find_candidate
from knowledge_client.results import build_report, record_result
from knowledge_client.store import KnowledgeStore

URL = "http://eval.local/page"


def _store(app: str) -> KnowledgeStore:
    s = KnowledgeStore(Path(tempfile.mkdtemp()) / "eval.db")
    s.put("application", app, app, {"schema_version": "1.0", "application_id": app, "name": app,
          "environments": [{"environment_id": "e", "name": "e", "base_url": "http://eval.local"}]})
    return s


def _edit(text: str, edits: list[list[str]]) -> str:
    lines = text.splitlines()
    for e in edits:
        op = e[0]
        if op == "replace":
            assert e[1] in text, f"edit target not in snapshot: {e[1]!r}"
            lines = [l.replace(e[1], e[2]) for l in lines]
        elif op == "delete_line":
            assert any(e[1] in l for l in lines), f"edit target not in snapshot: {e[1]!r}"
            lines = [l for l in lines if e[1] not in l]
        elif op == "insert_after":
            i = next(i for i, l in enumerate(lines) if e[1] in l)
            lines.insert(i + 1, " " * (len(lines[i]) - len(lines[i].lstrip())) + e[2])
        else:
            raise ValueError(op)
        text = "\n".join(lines)
    return text + "\n"


def _ingest(s, g: Path, c: dict, snapshot: str | None = None):
    return ingest_snapshot(s, app=c["app"], env="e", page_id=c["page"], state_id=c["state"], state_kind="default", url=URL,
                           id_prefix=c["prefix"], snapshot_text=snapshot or (g / c["snapshot"]).read_text(),
                           overrides=c.get("overrides"))


def _ratio(a: int, b: int):
    return round(a / b, 4) if b else None


def eval_discovery(g: Path) -> tuple[dict, list]:
    tp = fp = fn = dups = total = leaks = no_selector = 0
    fails = []
    for c in json.loads((g / "discovery.json").read_text())["cases"]:
        s = _store(c["app"])
        r = _ingest(s, g, c)
        got = {e["element_id"] for e in r["elements"]}
        exp = set(c["expected_elements"])
        tp += len(got & exp); fp += len(got - exp); fn += len(exp - got)
        keys = [e["identity_key"] for e in s.list_latest("element", c["app"])]
        dups += len(keys) - len(set(keys)); total += len(keys)
        no_selector += sum(1 for e in r["elements"] if not e["selector"])
        obs = s.observations(c["app"])[0]["temp_refs"]
        blob = json.dumps([s.list_latest(k, c["app"]) for k in ("element", "locator", "page")])
        leaks += sum(1 for ref in obs if f'"{ref}"' in blob)
        if got != exp:
            fails.append({"case": c["id"], "missing": sorted(exp - got), "unexpected": sorted(got - exp)})
        for eid in c.get("expect_repeating", []):
            if not next(e for e in r["elements"] if e["element_id"] == eid)["repeating"]:
                fails.append({"case": c["id"], "not_repeating": eid})
    return {"element_identity_precision": _ratio(tp, tp + fp), "element_identity_recall": _ratio(tp, tp + fn),
            "duplicate_identity_rate": _ratio(dups, total), "snapshot_ref_leaks": leaks,
            "elements_without_selector": no_selector}, fails


def eval_knowledge(g: Path) -> tuple[dict, list]:
    cases = json.loads((g / "change_detection.json").read_text())["cases"]
    cd_ok = tp = fp = fn = amb_ok = amb_n = dup_ok = dup_n = stale_ok = stale_n = 0
    fails = []
    for c in cases:
        s = _store(c["app"])
        _ingest(s, g, c)
        drifted = _edit((g / c["snapshot"]).read_text(), c.get("edits", []))
        rep = None
        for _ in range(c.get("compares", 1)):
            rep = compare_snapshot(s, app=c["app"], env="e", page_id=c["page"], state_id=c["state"], url=URL, snapshot_text=drifted)
        for f in c.get("failures", []):
            for i in range(f["count"]):
                record_result(s, app=c["app"], env="e", run_id=f"r{i}", step=1, outcome="not-found", element_id=f["element"], locator_version=1)
        res = dream(s, c["app"])
        exp = c["expect"]
        ok_cd = sorted(rep["missing"]) == sorted(exp["missing"]) and sorted(n["name"] for n in rep["new"]) == sorted(exp["new"])
        cd_ok += ok_cd
        got = {(p["type"], p["element_id"]) for p in res["new_proposals"]}
        want = {tuple(x) for x in exp["proposals"]}
        tp += len(got & want); fp += len(got - want); fn += len(want - got)
        if "unresolved_min" in exp:
            amb_n += 1; amb_ok += (len(res["unresolved"]) >= exp["unresolved_min"] and not (got - want))
        if any(t == "merge-duplicates" for t, _ in want) or c.get("kind") == "duplicate":
            dup_n += 1; dup_ok += got == want
        if any(t == "stale-locator" for t, _ in want) or c.get("kind") == "stale":
            stale_n += 1; stale_ok += got == want
        if not ok_cd or got != want or ("unresolved_min" in exp and len(res["unresolved"]) < exp["unresolved_min"]):
            fails.append({"case": c["id"], "missing": rep["missing"], "new": [n["name"] for n in rep["new"]],
                          "proposals": sorted(got), "expected": sorted(want), "unresolved": len(res["unresolved"])})
    return {"change_detection_accuracy": _ratio(cd_ok, len(cases)), "proposal_precision": _ratio(tp, tp + fp),
            "proposal_recall": _ratio(tp, tp + fn), "ambiguity_refusal_accuracy": _ratio(amb_ok, amb_n),
            "duplicate_consolidation_accuracy": _ratio(dup_ok, dup_n), "locator_drift_detection": _ratio(stale_ok, stale_n)}, fails


def eval_execution(g: Path) -> tuple[dict, list]:
    d = json.loads((g / "execution.json").read_text())
    fails = []
    # retrieval hit rate (top-3)
    hits = n = 0
    for grp in d["retrieval"]:
        s = _store(grp["app"]); _ingest(s, g, grp)
        for q in grp["queries"]:
            n += 1
            top = [r["element_id"] for r in search_elements(s, grp["app"], q["query"], limit=3)]
            ok = q["expect"] in top; hits += ok
            if not ok: fails.append({"retrieval": q["query"], "got": top, "expected": q["expect"]})
    # recovery: unique -> correct name found; refusal cases must not guess
    rec_ok = rec_n = guess = refuse_n = 0
    for c in d["recovery"]:
        s = _store(c["app"]); _ingest(s, g, c)
        text = _edit((g / c["snapshot"]).read_text(), c["edits"])
        r = find_candidate(s, app=c["app"], env="e", element_id=c["element"], snapshot_text=text)
        if c["expect_verdict"] == "unique":
            rec_n += 1; ok = r["verdict"] == "unique" and r["name"] == c["expect_name"]; rec_ok += ok
        else:
            refuse_n += 1; ok = r["verdict"] == c["expect_verdict"]; guess += r["verdict"] == "unique"
        if not ok: fails.append({"recovery": c["id"], "got": r["verdict"], "expected": c["expect_verdict"]})
    # report verdicts
    a_ok = 0
    for c in d["reports"]:
        s = _store("t"); _ingest(s, g, d["report_kb"])
        for i, st in enumerate(c["results"]):
            record_result(s, app="t", env="e", run_id="r", step=st["step"], outcome=st["outcome"], kind=st["kind"],
                          element_id=st.get("element") , locator_version=1 if st.get("element") else None,
                          expects=st.get("expects", False), snapshot_required=st.get("snapshot", False))
        got = build_report(s, "t", "r")["status"]
        ok = got == c["expect"]; a_ok += ok
        if not ok: fails.append({"report": c["id"], "got": got, "expected": c["expect"]})
    return {"retrieval_hit_rate_top3": _ratio(hits, n), "recovery_success_rate": _ratio(rec_ok, rec_n),
            "wrong_guess_rate": _ratio(guess, refuse_n), "assertion_accuracy": _ratio(a_ok, len(d["reports"]))}, fails


def eval_live(path: Path) -> dict:
    runs = json.loads(path.read_text())["runs"]
    done = [r for r in runs if r["status"] == "passed"]
    steps = sum(r["metrics"]["action_steps"] for r in runs)
    hit = sum(round(r["metrics"]["memory_hit_rate"] * r["metrics"]["action_steps"]) for r in runs)
    return {"autonomous_completion_rate": _ratio(len(done), len(runs)), "locator_execution_success_rate": _ratio(hit, steps),
            "snapshot_fallback_frequency": _ratio(sum(r["snapshot_calls"] for r in runs), steps),
            "live_runs": len(runs)}


def run_all(golden: str | Path, live_summary: str | Path | None = None) -> dict:
    g = Path(golden)
    out: dict = {"discovery": {}, "knowledge_management": {}, "execution": {}, "failures": {}, "violations": []}
    for key, fn in (("discovery", eval_discovery), ("knowledge_management", eval_knowledge), ("execution", eval_execution)):
        m, f = fn(g)
        out[key], out["failures"][key] = m, f
    if live_summary and Path(live_summary).exists():
        out["live"] = eval_live(Path(live_summary))
    th = json.loads((g / "thresholds.json").read_text())
    flat = {**out["discovery"], **out["knowledge_management"], **out["execution"], **out.get("live", {})}
    for k, rule in th.items():
        if k not in flat or flat[k] is None:
            continue            # metric not measured in this run (e.g. live metrics without --live-summary)
        v = flat[k]
        if ("min" in rule and v < rule["min"]) or ("max" in rule and v > rule["max"]):
            out["violations"].append({"metric": k, "value": v, **rule})
    out["passed"] = not out["violations"] and not any(out["failures"].values())
    return out
