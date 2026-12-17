import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SP = ROOT / "runtime/snapshot-parser"
spec = importlib.util.spec_from_file_location("snapshot_parser", SP / "snapshot_parser.py")
sp = importlib.util.module_from_spec(spec)
sys.modules["snapshot_parser"] = sp
spec.loader.exec_module(sp)

EMPTY = SP / "fixtures/todomvc-empty.snapshot.yml"
FULL = SP / "fixtures/todomvc-one-completed.snapshot.yml"


def by(els, role, name):
    return [e for e in els if e["role"] == role and e["name"] == name]


def test_empty_page_elements():
    els = sp.elements(sp.parse_file(EMPTY))
    tb = by(els, "textbox", "What needs to be done?")
    assert len(tb) == 1 and tb[0]["role_name_count"] == 1
    assert [e["name"] for e in els if e["role"] == "link"] == [
        "real TodoMVC app.", "Remo H. Jansen", "TodoMVC"]


def test_state_flags_and_glyph_names():
    els = sp.elements(sp.parse_file(FULL))
    toggle = by(els, "checkbox", "Toggle Todo")[0]
    assert toggle["state"] == {"checked": True}
    assert by(els, "checkbox", "❯Mark all as complete")


def test_url_props_and_context_collapse():
    els = sp.elements(sp.parse_file(FULL))
    active = by(els, "link", "Active")[0]
    assert active["href"] == "/todomvc/#/active"
    assert "generic" not in " ".join(active["context"])
    assert active["context"][-1] == "listitem" and "list" in active["context"]
    assert by(els, "button", "Delete")[0]["context"][-2:] == ["list", "listitem"]


def test_inline_text_and_heading_level():
    root = sp.parse_file(FULL)
    h = next(n for n in root.walk() if n.role == "heading")
    assert h.name == "todos" and h.attrs["level"] == "1"
    strong = next(n for n in root.walk() if n.role == "strong")
    assert strong.text == "0"
    assert next(n for n in root.walk() if n.role == "button" and n.name == "Delete").text == "×"


def test_refs_never_leak_into_dict_tree():
    root = sp.parse_file(FULL)
    assert "ref" not in str(root.to_dict())
    assert all(e["ref"] for e in sp.elements(root))
    assert all("ref" not in e["locator_hint"] for e in sp.elements(root))


def test_escaped_names_and_bad_input():
    n = sp.parse('- button "Say \\"hi\\"" [ref=e1]').children[0]
    assert n.name == 'Say "hi"' and n.ref == "e1"
    import pytest
    with pytest.raises(ValueError):
        sp.parse("garbage")
