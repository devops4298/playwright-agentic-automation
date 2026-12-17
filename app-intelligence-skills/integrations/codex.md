# Codex

> **Untested.** Codex was not available in the environment where this framework was built. The steps below follow Codex's documented mechanisms and must be verified.

## Playwright MCP
In `~/.codex/config.toml`:

```toml
[mcp_servers.playwright]
command = "npx"
args = ["@playwright/mcp@latest", "--snapshot-mode", "none"]
```

## Skills
Codex reads `AGENTS.md`. Generate a snippet that lists each skill and tells the agent to read its `SKILL.md` before the matching task:

```
scripts/install.sh codex --project /path/to/project   # prints an AGENTS.md section to append
```
If your Codex version supports skill directories natively, point it at `skills/` instead.

## Runtime CLI
`bin/aik` on PATH; Codex needs permission to run it (sandbox must allow writing `knowledge/` and reading the repo).

## To verify
Same checklist as `gemini-cli.md`: MCP loads, skills are read, second run is snapshot-free, reports match.
