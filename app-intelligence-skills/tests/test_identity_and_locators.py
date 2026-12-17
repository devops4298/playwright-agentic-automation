from pathlib import Path

from identity_resolver import resolve_identities, slugify
from knowledge_client.locators import recipe_for, render_selector
from snapshot_parser import extract_candidates, parse_snapshot

FIX = Path(__file__).parent / "fixtures" / "snapshots"


def cands(name):
    return extract_candidates(parse_snapshot((FIX / name).read_text()))


def ids(name, **kw):
    res, _ = resolve_identities(cands(name), "todo-list", "todo", **kw)
    return {r.element_id: r for r in res}


def test_ids_are_stable_across_snapshots_with_different_refs():
    a, b = ids("todomvc-two-items.yml"), ids("todomvc-one-completed.yml")
    # refs differ between these snapshots, shared elements must keep identical IDs
    refs_a = {r.candidate.temp_ref for r in a.values()}
    refs_b = {r.candidate.temp_ref for r in b.values()}
    assert refs_a != refs_b
    shared = set(a) & set(b)
    assert "todo.what-needs-to-be-done-input" in shared
    assert "todo.all-link" in shared and "todo.active-link" in shared


def test_no_id_contains_a_ref():
    for r in ids("todomvc-two-items.yml").values():
        assert r.candidate.temp_ref not in r.element_id.split(".")[-1].split("-")


def test_repeating_control_is_one_identity():
    r = ids("todomvc-two-items.yml")["todo.toggle-todo-checkbox"]
    assert r.repeating and r.instance_count == 2


def test_known_ids_win_over_generated():
    first, _ = resolve_identities(cands("todomvc-two-items.yml"), "todo-list", "todo")
    key = next(r.key for r in first if r.candidate.name == "What needs to be done?")
    res, _ = resolve_identities(cands("todomvc-empty.yml"), "todo-list", "todo", known={key: "todo.new-todo-input"})
    assert "todo.new-todo-input" in {r.element_id for r in res}
    assert "todo.what-needs-to-be-done-input" not in {r.element_id for r in res}


def test_overrides_by_role_and_name():
    res, _ = resolve_identities(cands("todomvc-empty.yml"), "todo-list", "todo",
                                overrides={"textbox|What needs to be done?": "todo.new-todo-input"})
    tb = next(r for r in res if r.candidate.role == "textbox")
    assert tb.element_id == "todo.new-todo-input" and tb.reused


def test_collision_is_disambiguated_and_flagged_not_merged():
    from snapshot_parser import parse_snapshot as p
    snap = ('- navigation "Top" [ref=e1]:\n  - link "Home" [ref=e2]\n'
            '- contentinfo [ref=e3]:\n  - link "Home" [ref=e4]\n')
    res, _ = resolve_identities(extract_candidates(p(snap)), "pg", "x")
    assert len({r.element_id for r in res}) == 2
    assert any("id-collision" in r.review_flags for r in res)


def test_unnamed_elements_are_skipped_not_invented():
    from snapshot_parser import parse_snapshot as p
    res, skipped = resolve_identities(extract_candidates(p("- button [ref=e1]\n")), "pg", "x")
    assert not res and len(skipped) == 1


def test_slugify():
    assert slugify("❯Mark all as complete") == "mark-all-as-complete"
    assert slugify("Submit Claim!") == "submit-claim"


def test_render_selector_role_name():
    s, r = recipe_for("link", "All")
    assert render_selector(r) == 'internal:role=link[name="All"s]'


def test_render_selector_scoped_and_escaped():
    s, r = recipe_for("button", 'Say "hi"', scope=[{"role": "dialog", "name": "Confirm"}, {"role": "form"}])
    assert s == "scoped-chain"
    assert render_selector(r) == ('internal:role=dialog[name="Confirm"s] >> internal:role=form >> '
                                  'internal:role=button[name="Say \\"hi\\""s]')


def test_render_rejects_refs():
    import pytest
    with pytest.raises(ValueError):
        render_selector({"role": "button", "name": "x", "ref": "e5"})
