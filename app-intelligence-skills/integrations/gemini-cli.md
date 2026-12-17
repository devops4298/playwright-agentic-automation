# Gemini CLI

> **Untested.** Gemini CLI was not available in the environment where this framework was built. The steps below follow Gemini CLI's documented mechanisms and must be verified.

## Playwright MCP
Register in `~/.gemini/settings.json` (or the project's `.gemini/settings.json`):

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest", "--snapshot-mode", "none"] } } }
```
`--snapshot-mode none` is required (see `playwright-mcp.md`). Tool names are exposed as `browser_*` under the `playwright` server.

## Skills
Gemini CLI reads context files (`GEMINI.md`). If your version supports Agent Skills natively, point it at `skills/`. Otherwise generate a context file that imports each skill:

```
scripts/install.sh gemini-cli --project /path/to/project   # writes/append-prints a GEMINI.md snippet with @-imports of the skills
```
The `SKILL.md` files contain no harness-specific syntax, so imports are enough.

## Runtime CLI
Same as Claude Code: `bin/aik` on PATH; the agent must be allowed to run shell commands.

## To verify
1. MCP tools load and `browser_snapshot` with `filename` works.
2. The agent reads `SKILL.md` before acting and follows memory-first (check that a second run of the same test takes zero snapshots).
3. Run `evals/live/lifecycle.mjs` equivalents through the agent and compare reports.
