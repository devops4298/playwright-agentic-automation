from pathlib import Path

from evaluation_runner import run_all

GOLDEN = Path(__file__).resolve().parent.parent / "evals" / "golden"


def test_golden_evaluation_meets_thresholds():
    res = run_all(GOLDEN)
    assert res["passed"], (res["violations"], res["failures"])


def test_eval_covers_every_metric_in_the_requirements():
    res = run_all(GOLDEN)
    measured = {k for sec in ("discovery", "knowledge_management", "execution") for k in res[sec]}
    assert {"element_identity_precision", "duplicate_identity_rate", "change_detection_accuracy", "locator_drift_detection",
            "proposal_precision", "duplicate_consolidation_accuracy", "retrieval_hit_rate_top3", "recovery_success_rate",
            "assertion_accuracy"} <= measured


def test_eval_detects_a_runtime_that_guesses(monkeypatch):
    """Mutation check: remove the ambiguity safeguards and the eval must go red."""
    import dreaming_engine.dreaming as dr
    import knowledge_client.recover as rc
    monkeypatch.setattr(rc, "MARGIN", -1.0)
    monkeypatch.setattr(dr, "MARGIN", -1.0)
    res = run_all(GOLDEN)
    assert not res["passed"]
    assert {v["metric"] for v in res["violations"]} & {"wrong_guess_rate", "ambiguity_refusal_accuracy", "proposal_precision"}


def test_eval_detects_a_runtime_that_passes_unverified_tests(monkeypatch):
    import knowledge_client.results as rs
    orig = rs.build_report
    def lenient(*a, **k):
        rep = orig(*a, **k)
        if rep["status"] == "incomplete":
            rep["status"] = "passed"          # the bug: treating "no failure" as a pass
        return rep
    import evaluation_runner.runner as rn
    monkeypatch.setattr(rn, "build_report", lenient)
    res = run_all(GOLDEN)
    assert not res["passed"] and any(v["metric"] == "assertion_accuracy" for v in res["violations"])
