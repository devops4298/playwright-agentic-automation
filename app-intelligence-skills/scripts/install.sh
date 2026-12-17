#!/usr/bin/env bash
# Install the skills for a harness. Never overwrites existing files.
#   scripts/install.sh claude-code (--project DIR | --user)
#   scripts/install.sh gemini-cli --project DIR     (prints a GEMINI.md snippet)
#   scripts/install.sh codex --project DIR          (prints an AGENTS.md snippet)
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
harness="${1:-}"; shift || true
mode=""; dir=""
while [ $# -gt 0 ]; do case "$1" in --project) mode=project; dir="$2"; shift 2;; --user) mode=user; shift;; *) echo "unknown arg $1"; exit 2;; esac; done
skills=(app-discovery app-knowledge-management autonomous-test-execution application-identity-resolution locator-intelligence knowledge-evaluation browser-safety-and-governance)
case "$harness" in
  claude-code)
    [ -n "$mode" ] || { echo "need --project DIR or --user"; exit 2; }
    target="$HOME/.claude/skills"; [ "$mode" = project ] && target="$dir/.claude/skills"
    mkdir -p "$target"
    for s in "${skills[@]}"; do
      if [ -e "$target/$s" ]; then echo "skip   $target/$s (exists)"; else ln -s "$ROOT/skills/$s" "$target/$s"; echo "linked $target/$s"; fi
    done ;;
  gemini-cli|codex)
    file=GEMINI.md; [ "$harness" = codex ] && file=AGENTS.md
    echo "# Append this to ${dir:-your project}/$file"
    echo "## Application intelligence skills"
    echo "Before discovering an application, maintaining its knowledge, or running a test case, read the matching skill file completely and follow it. The runtime CLI is $ROOT/bin/aik."
    for s in "${skills[@]}"; do
      if [ "$harness" = gemini-cli ]; then echo "@$ROOT/skills/$s/SKILL.md"; else echo "- $s: $ROOT/skills/$s/SKILL.md"; fi
    done ;;
  *) echo "usage: $0 claude-code|gemini-cli|codex ..."; exit 2;;
esac
echo; echo "Also: add $ROOT/bin to PATH (so 'aik' resolves), and register Playwright MCP with --snapshot-mode none (see integrations/$harness.md)."
