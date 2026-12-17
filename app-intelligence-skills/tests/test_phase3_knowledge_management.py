import pytest
from conftest import URL, snap

from dreaming_engine import apply_proposal, dream, reject_proposal, rollback_proposal
from knowledge_client.compare import compare_snapshot
from knowledge_client.results import record_result

TB = "todo.what-needs-to-be-done-input"
RENAMED = snap(**{'What__needs__to__be__done?': "What needs doing?"})


def cmp(kb, text):
    return compare_snapshot(kb, app="todomvc", env="demo", page_id="todo-list", state_id="todo-list-populated", url=URL, snapshot_text=text)


def test_compare_reports_no_drift_on_identical_snapshot(kb):
    r = cmp(kb, snap())
    assert not r["drift_detected"] and r["unchanged"] >= 5


def test_compare_detects_new_and_missing_without_touching_canonical(kb):
    before = kb.latest("element", "todomvc", TB)
    r = cmp(kb, RENAMED)
    assert r["drift_detected"] and TB in r["missing"] and r["new"][0]["name"] == "What needs doing?"
    assert kb.latest("element", "todomvc", TB) == before                      # observation memory only
    assert not [e for e in kb.list_latest("element", "todomvc") if e["name"] == "What needs doing?"]


def test_dreaming_proposes_locator_update_with_evidence(kb):
    cmp(kb, RENAMED)
    res = dream(kb, "todomvc")
    p = next(x for x in res["new_proposals"] if x["type"] == "locator-update")
    assert p["element_id"] == TB and p["status"] == "pending"
    assert p["change"]["old_name"] == "What needs to be done?" and p["change"]["new_name"] == "What needs doing?"
    assert p["evidence"]["observation_ids"] and p["evidence"]["similarity"] >= 0.7
    assert p["auto_apply_eligible"] is False        # 0.73 similarity: a human must approve
    assert kb.latest("element", "todomvc", TB)["name"] == "What needs to be done?"   # NOT applied


def test_dreaming_is_idempotent(kb):
    cmp(kb, RENAMED)
    assert dream(kb, "todomvc")["new_proposals"]
    assert dream(kb, "todomvc")["new_proposals"] == []


def test_apply_versions_and_rollback_restores(kb):
    cmp(kb, RENAMED)
    p = next(x for x in dream(kb, "todomvc")["new_proposals"] if x["type"] == "locator-update")
    applied = apply_proposal(kb, p["proposal_id"], "qa-lead", "looks right")
    el = kb.latest("element", "todomvc", TB)
    assert applied["status"] == "applied" and el["name"] == "What needs doing?" and "What needs to be done?" in el["aliases"]
    assert el["active_locator_version"] == 2 and kb.get("locator", "todomvc", TB, 1)["status"] == "deprecated"
    assert kb.get("locator", "todomvc", TB, 2)["recipe"]["name"] == "What needs doing?"
    assert len(kb.history("element", "todomvc", TB)) == 2
    # after applying, the renamed snapshot no longer shows drift for this element
    assert TB not in cmp(kb, RENAMED)["missing"]
    rolled = rollback_proposal(kb, p["proposal_id"], "qa-lead")
    el = kb.latest("element", "todomvc", TB)
    assert rolled["status"] == "rolled-back" and el["name"] == "What needs to be done?" and el["active_locator_version"] == 1
    assert kb.get("locator", "todomvc", TB, 1)["status"] == "candidate" and kb.get("locator", "todomvc", TB, 2)["status"] == "deprecated"
    assert len(kb.history("element", "todomvc", TB)) == 3                    # nothing erased


def test_cannot_apply_twice_and_reject_path(kb):
    cmp(kb, RENAMED)
    p = dream(kb, "todomvc")["new_proposals"][0]
    reject_proposal(kb, p["proposal_id"], "qa-lead", "not the same control")
    with pytest.raises(ValueError):
        apply_proposal(kb, p["proposal_id"], "qa-lead")
    assert kb.latest("element", "todomvc", p["element_id"])["version"] == 1


def test_ambiguous_rename_is_unresolved_not_guessed(tmp_path):
    from conftest import KnowledgeStore
    from knowledge_client.ingest import ingest_snapshot
    s = KnowledgeStore(tmp_path / "a.db")
    s.put("application", "a", "a", {"schema_version": "1.0", "application_id": "a", "name": "A",
          "environments": [{"environment_id": "e", "name": "e", "base_url": "https://x.y"}]})
    base = '- link "Report One" [ref=e1]\n- link "Report Two" [ref=e2]\n'
    ingest_snapshot(s, app="a", env="e", page_id="p", state_id="p-d", state_kind="default", url=URL, id_prefix="x", snapshot_text=base)
    drift = '- link "Report Three" [ref=e1]\n- link "Report Four" [ref=e2]\n'
    compare_snapshot(s, app="a", env="e", page_id="p", state_id="p-d", url=URL, snapshot_text=drift)
    res = dream(s, "a")
    assert not [p for p in res["new_proposals"] if p["type"] == "locator-update"]
    assert res["unresolved"] and "ambiguous" in res["unresolved"][0]["reason"]


def test_mark_missing_requires_consecutive_observations(kb):
    text = "\n".join(l for l in snap().splitlines() if "Remo H. Jansen" not in l and "github.com/remojansen" not in l)
    cmp(kb, text)
    assert not [p for p in dream(kb, "todomvc")["new_proposals"] if p["type"] == "mark-missing"]   # one miss is noise
    cmp(kb, text)
    mm = [p for p in dream(kb, "todomvc")["new_proposals"] if p["type"] == "mark-missing"]
    assert [p["element_id"] for p in mm] == ["todo.remo-h-jansen-link"] and len(mm[0]["evidence"]["observation_ids"]) == 2
    apply_proposal(kb, mm[0]["proposal_id"], "qa")
    assert kb.latest("element", "todomvc", "todo.remo-h-jansen-link")["status"] == "missing"


def test_repeated_failures_propose_stale_locator(kb):
    for step in (1, 2):
        record_result(kb, app="todomvc", env="demo", run_id="r1", step=step, outcome="not-found", element_id=TB,
                      locator_version=1, failure_reason="not-found")
    p = [x for x in dream(kb, "todomvc")["new_proposals"] if x["type"] == "stale-locator"]
    assert p and p[0]["change"]["locator_version"] == 1
    # one success in between resets the evidence
    record_result(kb, app="todomvc", env="demo", run_id="r2", step=1, outcome="success", element_id=TB, locator_version=1)
    record_result(kb, app="todomvc", env="demo", run_id="r2", step=2, outcome="not-found", element_id=TB, locator_version=1)
    kb.db.execute("DELETE FROM proposals"); kb.db.commit()
    assert not [x for x in dream(kb, "todomvc")["new_proposals"] if x["type"] == "stale-locator"]


def test_duplicate_identities_flagged_and_merge_is_reversible(tmp_path):
    from conftest import KnowledgeStore
    from knowledge_client.ingest import ingest_snapshot
    s = KnowledgeStore(tmp_path / "d.db")
    s.put("application", "a", "a", {"schema_version": "1.0", "application_id": "a", "name": "A",
          "environments": [{"environment_id": "e", "name": "e", "base_url": "https://x.y"}]})
    ingest_snapshot(s, app="a", env="e", page_id="p", state_id="p-d", state_kind="default", url=URL, id_prefix="x",
                    snapshot_text='- button "Submit Claim" [ref=e1]\n- button "Submit Claims" [ref=e2]\n')
    p = [x for x in dream(s, "a")["new_proposals"] if x["type"] == "merge-duplicates"][0]
    apply_proposal(s, p["proposal_id"], "qa")
    assert s.latest("element", "a", p["element_id"])["status"] == "merged"
    rollback_proposal(s, p["proposal_id"], "qa")
    assert s.latest("element", "a", p["element_id"])["status"] == "active"


def test_apply_eligible_only_applies_high_confidence(kb):
    from dreaming_engine.dreaming import AUTO_CONF
    cmp(kb, RENAMED)
    p = next(x for x in dream(kb, "todomvc")["new_proposals"] if x["type"] == "locator-update")
    assert p["auto_apply_eligible"] == (p["confidence"] >= AUTO_CONF)


def test_recovered_rename_yields_alias_update_not_duplicate_locator_update(kb):
    from knowledge_client.recover import find_candidate
    from knowledge_client.results import record_result
    find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=RENAMED, save=True)
    record_result(kb, app="todomvc", env="demo", run_id="r", step=1, outcome="success", element_id=TB, locator_version=2)
    cmp(kb, RENAMED)
    types = [p["type"] for p in dream(kb, "todomvc")["new_proposals"] if p["element_id"] == TB]
    assert types == ["alias-update"]
    p = kb.proposals("todomvc")[0]
    apply_proposal(kb, p["proposal_id"], "qa")
    el = kb.latest("element", "todomvc", TB)
    assert el["name"] == "What needs doing?" and el["active_locator_version"] == 2 and not cmp(kb, RENAMED)["missing"]
