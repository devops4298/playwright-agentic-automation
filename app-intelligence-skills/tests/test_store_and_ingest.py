import json
from pathlib import Path

import pytest

from knowledge_client.cli import main
from knowledge_client.ingest import ingest_snapshot, sanitize_url
from knowledge_client.store import KnowledgeStore

FIX = Path(__file__).parent / "fixtures" / "snapshots"
URL = "https://demo.playwright.dev/todomvc/#/"


@pytest.fixture
def store(tmp_path):
    s = KnowledgeStore(tmp_path / "k.db")
    s.put("application", "todomvc", "todomvc", {
        "schema_version": "1.0", "application_id": "todomvc", "name": "TodoMVC",
        "environments": [{"environment_id": "demo", "name": "demo", "base_url": "https://demo.playwright.dev/todomvc"}]})
    return s


def ingest(store, fixture, state="todo-list-default", kind="default", **kw):
    return ingest_snapshot(store, app="todomvc", env="demo", page_id="todo-list", state_id=state, state_kind=kind,
                           url=URL, id_prefix="todo", snapshot_text=(FIX / fixture).read_text(), **kw)


def test_ingest_creates_validated_schema_docs(store):
    r = ingest(store, "todomvc-two-items.yml")
    ids = {e["element_id"] for e in r["elements"]}
    assert "todo.what-needs-to-be-done-input" in ids
    assert store.latest("page", "todomvc", "todo-list")["states"][0]["signature"]["signature_elements"]
    obs = store.observations("todomvc")[0]
    assert obs["temp_refs"]                      # refs live ONLY in the observation
    temp_refs = set(obs["temp_refs"])             # e.g. {"e8", "e25", ...}
    for kind in ("element", "locator", "page"):
        for doc in store.list_latest(kind, "todomvc"):
            blob = json.dumps(doc)
            assert not any(f'"{r}"' in blob for r in temp_refs), (kind, doc)
    for loc in store.list_latest("locator", "todomvc"):
        assert "ref" not in loc["recipe"] and loc["status"] == "candidate"


def test_reingest_is_idempotent_for_knowledge_but_appends_observations(store):
    ingest(store, "todomvc-two-items.yml")
    n_elements = len(store.list_latest("element", "todomvc"))
    ingest(store, "todomvc-two-items.yml")
    assert len(store.list_latest("element", "todomvc")) == n_elements
    assert store.history("element", "todomvc", "todo.what-needs-to-be-done-input")[-1]["version"] == 1
    assert len(store.observations("todomvc")) == 2


def test_second_state_extends_state_ids_and_versions_element(store):
    ingest(store, "todomvc-two-items.yml")
    ingest(store, "todomvc-one-completed.yml", state="todo-list-filtered", kind="other")
    el = store.latest("element", "todomvc", "todo.what-needs-to-be-done-input")
    assert set(el["state_ids"]) == {"todo-list-default", "todo-list-filtered"} and el["version"] == 2
    assert len(store.history("element", "todomvc", el["element_id"])) == 2     # history preserved
    assert len(store.latest("page", "todomvc", "todo-list")["states"]) == 2


def test_repeating_element_flagged_and_scoped(store):
    r = ingest(store, "todomvc-two-items.yml")
    t = next(e for e in r["elements"] if e["element_id"] == "todo.toggle-todo-checkbox")
    assert t["repeating"] and t["instances"] == 2


def test_known_identity_survives_override_then_reingest(store):
    ov = {"textbox|What needs to be done?": "todo.new-todo-input"}
    ingest(store, "todomvc-empty.yml", overrides=ov)
    r = ingest(store, "todomvc-two-items.yml")             # no overrides this time
    ids = {e["element_id"] for e in r["elements"]}
    assert "todo.new-todo-input" in ids and "todo.what-needs-to-be-done-input" not in ids


def test_requires_initialised_app(tmp_path):
    with pytest.raises(ValueError):
        ingest_snapshot(KnowledgeStore(tmp_path / "x.db"), app="nope", env="e", page_id="p", state_id="s",
                        state_kind="default", url=URL, id_prefix="x", snapshot_text="- button \"A\" [ref=e1]\n")


def test_sanitize_url_strips_secrets():
    assert sanitize_url("https://u:p@h.com:8443/a/b?token=abc&x=1#/route") == \
        "https://h.com:8443/a/b?token=<redacted>&x=<redacted>#/route"


def test_cli_end_to_end(tmp_path, capsys):
    db = str(tmp_path / "c.db")
    assert main(["--db", db, "init-app", "--app", "todomvc", "--name", "TodoMVC", "--env", "demo",
                 "--base-url", "https://demo.playwright.dev/todomvc"]) == 0
    capsys.readouterr()
    assert main(["--db", db, "ingest", "--app", "todomvc", "--env", "demo", "--page", "todo-list", "--state", "todo-list-default",
                 "--url", URL, "--id-prefix", "todo", "--snapshot", str(FIX / "todomvc-empty.yml")]) == 0
    capsys.readouterr()
    assert main(["--db", db, "lookup", "--app", "todomvc", "--element-id", "todo.what-needs-to-be-done-input"]) == 0
    got = json.loads(capsys.readouterr().out)
    assert got["selector"] == 'internal:role=textbox[name="What needs to be done?"s]'
    assert main(["--db", db, "mark-locator", "--app", "todomvc", "--element-id", "todo.what-needs-to-be-done-input",
                 "--version", "1", "--status", "validated", "--match-count", "1", "--visible", "--enabled"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "validated"
    assert main(["--db", db, "lookup", "--app", "todomvc", "--element-id", "missing.thing"]) == 2


def test_mark_validated_rejects_non_unique(tmp_path, capsys):
    db = str(tmp_path / "d.db")
    main(["--db", db, "init-app", "--app", "todomvc", "--name", "T", "--env", "demo", "--base-url", "https://x.y"])
    main(["--db", db, "ingest", "--app", "todomvc", "--env", "demo", "--page", "p", "--state", "s", "--url", URL,
          "--id-prefix", "t", "--snapshot", str(FIX / "todomvc-empty.yml")])
    capsys.readouterr()
    rc = main(["--db", db, "mark-locator", "--app", "todomvc", "--element-id", "t.what-needs-to-be-done-input",
               "--version", "1", "--status", "validated", "--match-count", "2"])
    assert rc == 1                                    # schema: validated requires match_count == 1


def test_state_signature_prefers_form_controls_over_footer_links(store):
    r = ingest(store, "todomvc-empty.yml")
    assert r["state_signature"][0] == "todo.what-needs-to-be-done-input"
