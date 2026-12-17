# Harness Compatibility

The skills are portable Markdown. They assume only: (1) the agent can read skill files, (2) it can run shell commands (for the runtime CLI), and (3) it has Playwright MCP configured.

## Portability rules for skill authors

1. `SKILL.md` has YAML frontmatter with only `name` and `description`. The `description` says what the skill does and when to use it.
2. Refer to tools by capability ("take a snapshot") with the Playwright MCP name once, in `integrations/playwright-mcp.md`. Don't use harness-specific tool names, slash commands or sub-agent syntax in skill bodies.
3. All deterministic work goes through the runtime CLI (`aik ...`), never through harness-specific features.
4. Harness differences (install path, MCP registration, tool-name prefixes) live only in `integrations/<harness>.md`.
5. Skills reference each other by name. Shared rules live in the supporting skills; main skills don't copy them.
6. No application-specific knowledge in `skills/`. That lives in `knowledge/<application_id>/`.

## Matrix (to be filled in during Phase 5)

| Harness | Skill loading | Playwright MCP | Runtime CLI | Status |
|---|---|---|---|---|
| Claude Code | native Agent Skills | yes | yes | not yet tested |
| Gemini CLI | via context/extension | yes | yes | not yet tested |
| Codex | via AGENTS.md / skills | yes | yes | not yet tested |
