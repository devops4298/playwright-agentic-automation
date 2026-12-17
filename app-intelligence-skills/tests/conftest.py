from pathlib import Path

import pytest

from knowledge_client.ingest import ingest_snapshot
from knowledge_client.store import KnowledgeStore

FIX = Path(__file__).parent / "fixtures" / "snapshots"
URL = "https://demo.playwright.dev/todomvc/#/"


def edit(text, old, new):
    """Replace exactly-present text; fail loudly instead of silently testing an unchanged snapshot."""
    assert old in text, f"test setup error: {old!r} not in snapshot"
    return text.replace(old, new)


def snap(name="todomvc-two-items.yml", **replace):
    text = (FIX / name).read_text()
    for old, new in replace.items():
        assert old.replace("__", " ") in text, old
        text = text.replace(old.replace("__", " "), new)
    return text


@pytest.fixture
def kb(tmp_path):
    s = KnowledgeStore(tmp_path / "k.db")
    s.put("application", "todomvc", "todomvc", {
        "schema_version": "1.0", "application_id": "todomvc", "name": "TodoMVC",
        "environments": [{"environment_id": "demo", "name": "demo", "base_url": "https://demo.playwright.dev/todomvc"}]})
    ingest_snapshot(s, app="todomvc", env="demo", page_id="todo-list", state_id="todo-list-populated", state_kind="other",
                    url=URL, id_prefix="todo", snapshot_text=snap())
    return s
