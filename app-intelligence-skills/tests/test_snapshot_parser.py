from pathlib import Path

from snapshot_parser import extract_candidates, parse_snapshot

FIX = Path(__file__).parent / "fixtures" / "snapshots"


def load(name):
    return parse_snapshot((FIX / name).read_text())


def test_parses_all_fixtures():
    for f in FIX.glob("*.yml"):
        assert parse_snapshot(f.read_text()).children


def test_node_fields_and_temp_ref():
    root = load("todomvc-empty.yml")
    tb = next(n for n in root.walk() if n.role == "textbox")
    assert tb.name == "What needs to be done?"
    assert tb.ref and tb.ref.startswith("e")
    h = next(n for n in root.walk() if n.role == "heading")
    assert h.attrs["level"] == "1"


def test_link_url_property_and_flags():
    root = load("todomvc-empty.yml")
    link = next(n for n in root.walk() if n.role == "link" and n.name == "TodoMVC")
    assert link.props["/url"].startswith("http")
    assert link.attrs.get("cursor") == "pointer"


def test_inline_text_and_quoted_values():
    root = load("todomvc-two-items.yml")
    strong = next(n for n in root.walk() if n.role == "strong")
    assert strong.text == "2"
    p = next(n for n in root.walk() if n.role == "paragraph")
    assert p.text == "Double-click to edit a todo"


def test_candidates_have_component_context():
    cands = extract_candidates(load("todomvc-two-items.yml"))
    toggles = [c for c in cands if c.name == "Toggle Todo"]
    assert len(toggles) == 2
    assert toggles[0].component == ("list", None)   # rows are scope, not component
    assert [x["role"] for x in toggles[0].scope] == ["list", "listitem"]
    clear = [c for c in cands if c.name == "All"][0]
    assert clear.component[0] == "list"


def test_escaped_quotes_in_names():
    root = parse_snapshot('- button "Say \\"hi\\"" [ref=e1]\n')
    assert root.children[0].name == 'Say "hi"'


def test_bad_line_raises():
    import pytest
    with pytest.raises(ValueError):
        parse_snapshot("this is not a snapshot\n")


def test_select_options_are_values_not_elements():
    snap = ('- combobox "Claim type" [ref=e1]:\n  - option "Select" [selected]\n  - option "Auto"\n  - option "Home"\n')
    cands = extract_candidates(parse_snapshot(snap))
    assert [c.role for c in cands] == ["combobox"] and cands[0].options == ["Select", "Auto", "Home"]
