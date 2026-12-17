import json

from conftest import URL, edit, snap

from knowledge_client.cli import main
from knowledge_client.queries import search_elements, state_info
from knowledge_client.recover import find_candidate
from knowledge_client.results import build_report, record_result

TB = "todo.what-needs-to-be-done-input"
R = dict(app="todomvc", env="demo")


def act(kb, run, step, outcome="success", eid=TB, ver=1, **kw):
    return record_result(kb, run_id=run, step=step, outcome=outcome, element_id=eid, locator_version=ver, **R, **kw)


def assertion(kb, run, step, outcome, **kw):
    return record_result(kb, run_id=run, step=step, outcome=outcome, kind="assertion-result", expected="x", actual="y", **R, **kw)


# --- recording ---------------------------------------------------------------------------------
def test_success_validates_candidate_and_counts(kb):
    assert kb.get("locator", "todomvc", TB, 1)["status"] == "candidate"
    act(kb, "r", 1)
    loc = kb.get("locator", "todomvc", TB, 1)
    assert loc["status"] == "validated" and loc["stats"]["success_count"] == 1 and loc["validation"]["match_count"] == 1
    assert kb.latest("element", "todomvc", TB)["stats"]["success_count"] == 1


def test_failure_records_evidence_but_does_not_change_status_alone(kb):
    act(kb, "r", 1)
    act(kb, "r", 2, outcome="not-found", failure_reason="not-found")
    loc = kb.get("locator", "todomvc", TB, 1)
    assert loc["status"] == "validated" and loc["stats"]["failure_count"] == 1 and loc["stats"]["last_failure_reason"] == "not-found"


def test_ambiguous_failure_marks_locator_ambiguous(kb):
    act(kb, "r", 1, outcome="ambiguous", failure_reason="strict mode violation: 4 elements")
    assert kb.get("locator", "todomvc", TB, 1)["status"] == "ambiguous"


# --- reporting: a click is not a pass ------------------------------------------------------------
def test_actions_without_any_assertion_are_incomplete_not_passed(kb):
    act(kb, "r1", 1); act(kb, "r1", 2)
    assert build_report(kb, "todomvc", "r1")["status"] == "incomplete"


def test_step_that_expects_a_result_is_unverified_without_assertion(kb):
    act(kb, "r2", 1, expects=True)
    rep = build_report(kb, "todomvc", "r2")
    assert rep["steps"][0]["status"] == "unverified" and rep["status"] == "incomplete"


def test_passes_only_with_successful_assertion(kb):
    act(kb, "r3", 1, expects=True); assertion(kb, "r3", 1, "success", expects=True)
    rep = build_report(kb, "todomvc", "r3")
    assert rep["status"] == "passed" and rep["metrics"]["memory_hit_rate"] == 1.0 and rep["metrics"]["snapshot_fallback_steps"] == 0


def test_failed_assertion_fails_the_test_even_if_action_succeeded(kb):
    act(kb, "r4", 1, expects=True); assertion(kb, "r4", 1, "failure", expects=True)
    assert build_report(kb, "todomvc", "r4")["status"] == "failed"


def test_recovered_step_metrics(kb):
    act(kb, "r5", 1, outcome="not-found", failure_reason="not-found")
    act(kb, "r5", 1, snapshot_required=True, source="recovery", ver=2, expects=True)
    assertion(kb, "r5", 1, "success", expects=True)
    rep = build_report(kb, "todomvc", "r5")
    s = rep["steps"][0]
    assert rep["status"] == "passed" and s["recovered"] and s["snapshot_required"] and s["attempts"] == 2
    assert rep["metrics"]["recovery_success_rate"] == 1.0 and rep["metrics"]["memory_hit_rate"] == 0.0
    assert rep["metrics"]["snapshot_fallback_rate"] == 1.0


def test_unrecovered_not_found_is_blocked(kb):
    act(kb, "r6", 1, outcome="not-found", failure_reason="not-found")
    assert build_report(kb, "todomvc", "r6")["status"] == "blocked"


# --- recovery ---------------------------------------------------------------------------------
def test_recover_finds_renamed_element_uniquely_and_saves_version(kb):
    text = snap(**{'What__needs__to__be__done?': "What needs doing?"})
    r = find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=text, save=True)
    assert r["verdict"] == "unique" and r["name"] == "What needs doing?"
    assert r["selector"] == 'internal:role=textbox[name="What needs doing?"s]' and r["locator_version"] == 2
    assert kb.get("locator", "todomvc", TB, 1)["status"] == "stale"                  # old version preserved
    new = kb.get("locator", "todomvc", TB, 2)
    assert new["created_by"] == "execution-recovery" and new["supersedes_version"] == 1
    assert kb.latest("element", "todomvc", TB)["active_locator_version"] == 2
    assert "ref" not in new["recipe"]


def test_recover_without_save_changes_nothing(kb):
    text = snap(**{'What__needs__to__be__done?': "What needs doing?"})
    r = find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=text)
    assert r["verdict"] == "unique" and not r["saved"] and kb.get("locator", "todomvc", TB, 2) is None


def test_recover_refuses_to_guess_when_ambiguous(kb):
    text = edit(snap(), 'textbox "What needs to be done?" [active] [ref=e8]',
                'textbox "What needs doing" [ref=e8]\n      - textbox "What needs doing?" [ref=e90]')
    assert find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=text)["verdict"] == "ambiguous"


def test_recover_reports_not_found_when_element_is_gone(kb):
    text = edit(snap(), 'textbox "What needs to be done?" [active] [ref=e8]', 'button "Totally Different" [ref=e8]')
    assert find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=text)["verdict"] == "not-found"


def test_locator_rollback_via_set_active(kb, tmp_path, capsys):
    text = snap(**{'What__needs__to__be__done?': "What needs doing?"})
    find_candidate(kb, app="todomvc", env="demo", element_id=TB, snapshot_text=text, save=True)
    from knowledge_client.store import KnowledgeStore
    db = str(kb.path)
    assert main(["--db", db, "set-active-locator", "--app", "todomvc", "--element-id", TB, "--version", "1"]) == 0
    assert KnowledgeStore(db).latest("element", "todomvc", TB)["active_locator_version"] == 1


# --- retrieval ---------------------------------------------------------------------------------
def test_search_shortlists_by_business_description(kb):
    hits = search_elements(kb, "todomvc", "new todo input")
    assert hits[0]["element_id"] == TB or any(h["element_id"] == TB for h in hits[:2])
    assert search_elements(kb, "todomvc", "zzz nothing")  == []


def test_state_info_gives_probe_selectors(kb):
    info = state_info(kb, "todomvc", "todo-list", "todo-list-populated")
    probes = info["states"][0]["signature_probes"]
    assert probes and all(p["selector"].startswith("internal:") for p in probes)
    assert state_info(kb, "todomvc", "nope")["found"] is False


def test_cli_record_and_report_roundtrip(kb, capsys):
    db = str(kb.path)
    base = ["--db", db]
    assert main(base + ["record-result", "--app", "todomvc", "--env", "demo", "--run-id", "c1", "--step", "1", "--outcome", "success",
                        "--element-id", TB, "--locator-version", "1", "--expects", "--step-text", "enter a todo"]) == 0
    assert main(base + ["record-result", "--app", "todomvc", "--env", "demo", "--run-id", "c1", "--step", "1", "--outcome", "success",
                        "--kind", "assertion-result", "--expects", "--expected", "item listed", "--actual", "item listed"]) == 0
    capsys.readouterr()
    assert main(base + ["report", "--app", "todomvc", "--run-id", "c1", "--test-name", "add todo"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["status"] == "passed" and rep["steps"][0]["text"] == "enter a todo"
