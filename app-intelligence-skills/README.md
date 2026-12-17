# app-intelligence-skills

Teach an AI agent how a web application works once, remember it, and reuse that knowledge to test the application autonomously.

**Observe once. Build knowledge. Reuse everywhere. Learn continuously. Execute with verification.**

## Capabilities

| Skill | Purpose |
|---|---|
| `app-discovery` | Journey-driven exploration -> structured pages, states, components, elements with stable IDs |
| `app-knowledge-management` | Retrieval, versioning, change detection, Dreaming (evidence-backed proposals) |
| `autonomous-test-execution` | Run natural-language manual tests, memory-first, snapshot-on-failure |
| `application-identity-resolution`, `locator-intelligence`, `knowledge-evaluation`, `browser-safety-and-governance` | Shared rules |

Browser control is always Playwright MCP. Parsing, identity, retrieval, validation and persistence are deterministic Python in `runtime/`; the LLM is used only for reasoning and ambiguity.

## Status

Phase 1 (foundation) done; Playwright MCP verified live (see `integrations/playwright-mcp.md`). Phase 2 started: `runtime/snapshot-parser` (done, fixture-tested); identity-resolver, knowledge-client next. See `schemas/`, `skills/locator-intelligence`, `skills/browser-safety-and-governance`, `integrations/playwright-mcp.md`.

## Development

```
uv venv --python 3.11 && uv pip install jsonschema pytest
.venv/bin/python -m pytest
```

## Runtime CLI

`bin/aik` is the deterministic CLI that agents call (parse snapshots, assign identities, store/lookup knowledge). Knowledge is written to `knowledge/` (git-ignored). Example: `bin/aik --db knowledge/app.db lookup --app todomvc --element-id todo.all-link`.
