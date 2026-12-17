# Harness Compatibility

The skills are portable Markdown. They assume only: (1) the agent can read skill files, (2) it can run shell commands (for the runtime CLI), and (3) it has Playwright MCP configured.

## Portability rules for skill authors

1. `SKILL.md` has YAML frontmatter with only `name` and `description`. The `description` says what the skill does and when to use it.
2. Refer to tools by capability ("take a snapshot") with the Playwright MCP name once, in `integrations/playwright-mcp.md`. Don't use harness-specific tool names, slash commands or sub-agent syntax in skill bodies.
3. All deterministic work goes through the runtime CLI (`aik ...`), never through harness-specific features.
4. Harness differences (install path, MCP registration, tool-name prefixes) live only in `integrations/<harness>.md`.
5. Skills reference each other by name. Shared rules live in the supporting skills; main skills don't copy them.
6. No application-specific knowledge in `skills/`. That lives in `knowledge/<application_id>/`.

## Matrix

"Validated" means exercised by automated tests or the live lifecycle eval in this repo. Nothing here claims an LLM agent was run end to end in any harness yet.

| Harness | Skill loading | Playwright MCP | Runtime CLI | Status |
|---|---|---|---|---|
| (any) via MCP client | n/a (script plays the agent) | validated: `@playwright/mcp@latest`, selector targets, `--snapshot-mode none`, `browser_find`, `browser_snapshot filename` | validated | `evals/live/lifecycle.mjs` passes against the mock Claims Portal |
| Claude Code | native `.claude/skills`, installer provided, structure tests pass | configuration documented | works from any directory | **agent end-to-end run: not yet done** |
| Gemini CLI | context-file import (`GEMINI.md`) | configuration documented | same | **untested** (CLI not available when built) |
| Codex | `AGENTS.md` snippet | configuration documented | same | **untested** (CLI not available when built) |

Version-sensitive facts (verify when upgrading Playwright MCP): tool names (`browser_run_code_unsafe`, `browser_find`), the `target` parameter accepting selectors, strict-mode errors for non-unique selectors, `--snapshot-mode none`. `evals/live/lifecycle.mjs` fails loudly if these change.
