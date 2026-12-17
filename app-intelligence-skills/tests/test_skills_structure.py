"""Portability and consistency rules from COMPATIBILITY.md, enforced."""
import re
from pathlib import Path

import pytest

from knowledge_client.cli import main

ROOT = Path(__file__).resolve().parent.parent
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
EXPECTED = {"app-discovery", "app-knowledge-management", "autonomous-test-execution", "application-identity-resolution",
            "locator-intelligence", "knowledge-evaluation", "browser-safety-and-governance"}


def test_all_seven_skills_exist():
    assert {s.name for s in SKILLS} == EXPECTED


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.name)
def test_frontmatter_has_only_name_and_description(skill):
    text = (skill / "SKILL.md").read_text()
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert m, "missing frontmatter"
    keys = re.findall(r"^([a-z-]+):", m.group(1), re.M)
    assert keys == ["name", "description"]
    assert re.search(r"^name: (.+)$", m.group(1), re.M).group(1) == skill.name
    assert len(re.search(r"^description: (.+)$", m.group(1), re.M).group(1)) > 60


@pytest.mark.parametrize("skill", SKILLS, ids=lambda s: s.name)
def test_skill_bodies_are_harness_neutral(skill):
    body = (skill / "SKILL.md").read_text()
    for banned in ("mcp__", "/mcp", "slash command", "subagent", "claude mcp", "CLAUDE.md", "GEMINI.md", "AGENTS.md"):
        assert banned not in body, f"{skill.name} mentions harness-specific {banned!r}"


def test_referenced_files_exist():
    for skill in SKILLS:
        text = (skill / "SKILL.md").read_text()
        for ref in re.findall(r"`((?:references|templates)/[\w./-]+)`", text):
            assert (skill / ref).is_file(), f"{skill.name}: missing {ref}"
        for ref in re.findall(r"`((?:skills|integrations)/[\w./-]+\.md)`", text):
            assert (ROOT / ref).is_file(), f"{skill.name}: missing {ref}"


def test_every_aik_command_named_in_skills_exists():
    import argparse
    import knowledge_client.cli as cli
    parser_cmds = set(re.findall(r'sub\.add_parser\("([\w-]+)"', Path(cli.__file__).read_text()))
    used = set()
    for md in list((ROOT / "skills").rglob("*.md")) + [ROOT / "README.md", *(ROOT / "integrations").glob("*.md")]:
        used |= set(re.findall(r"aik (?:--db \S+ )?([a-z][a-z-]+)", md.read_text()))
    ignore = {"is", "on", "and", "the", "cli", "or", "to", "that", "for", "in", "a", "with", "then", "if", "as", "can", "calls", "launcher"}
    unknown = {u for u in used - ignore if u not in parser_cmds and not u.startswith("-")}
    assert not unknown, f"skills mention aik commands that do not exist: {sorted(unknown)}"


def test_json_templates_parse():
    import json
    for p in (ROOT / "skills").rglob("templates/*.json"):
        json.loads(p.read_text())


def test_mandatory_policy_text_is_in_both_required_skills():
    for name in ("autonomous-test-execution", "locator-intelligence"):
        t = (ROOT / "skills" / name / "SKILL.md").read_text()
        assert "ALWAYS TRY EXISTING VALIDATED APPLICATION KNOWLEDGE FIRST" in t, name
