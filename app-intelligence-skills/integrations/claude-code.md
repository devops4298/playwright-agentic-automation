# Claude Code

Claude Code loads Agent Skills natively from `.claude/skills/<name>/SKILL.md` (project) or `~/.claude/skills/` (user).

## Install

```
scripts/install.sh claude-code --project /path/to/your/project   # symlinks skills into <project>/.claude/skills
```
or user-wide: `scripts/install.sh claude-code --user`.

## Playwright MCP

```
claude mcp add playwright --scope project -- npx @playwright/mcp@latest --snapshot-mode none
```
If `npx` is not on the PATH that Claude Code launches with (nvm installs), use the absolute path to `npx`. Restart the session after adding an MCP server. Tool names appear as `mcp__playwright__browser_*`; the skills refer to them by their `browser_*` names. Approve the project server on first use.

Recommended flags: `--allowed-origins "https://app.example.com"` (scope enforcement), `--isolated` for discovery, `--secrets <dotenv>` for credentials.

## Runtime CLI

Add `<repo>/bin` to `PATH` (or `alias aik=<repo>/bin/aik`). Python 3.11+ with `jsonschema` (`uv venv --python 3.11 && uv pip install jsonschema pytest` in the repo). Knowledge is stored in `<repo>/knowledge/knowledge.db` (override with `AIK_DB`); keep it per application, out of git.

## Use

> "Discover https://app.example.com. Approved journeys: ..." -> `app-discovery`
> "Compare the Claims application against what we know and run Dreaming." -> `app-knowledge-management`
> "Run this test case: ..." -> `autonomous-test-execution`

## Status

The skills and runtime are validated through a Playwright MCP client (the live lifecycle eval). They have **not** yet been exercised with a Claude Code agent end-to-end; do that with `examples/sample-test-cases/` and review the report.
