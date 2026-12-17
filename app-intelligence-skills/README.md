# app-intelligence-skills

Teach an AI agent how a web application works once, remember it, and reuse that knowledge to test the application autonomously.

**Observe once. Build knowledge. Reuse everywhere. Learn continuously. Execute with verification.**

Not another script generator and not another browser-automation framework: browser control is always [Playwright MCP](https://github.com/microsoft/playwright-mcp); reasoning lives in portable Markdown Agent Skills; everything deterministic (parsing, identity, retrieval, validation, versioning, reporting) is tested Python.

## Capabilities

| Skill | What it does |
|---|---|
| `app-discovery` | Journey-driven exploration -> pages, UI states, components, elements with **stable identities** and validated locators |
| `app-knowledge-management` | Retrieval, change detection, **Dreaming** (evidence-backed, versioned, reversible proposals), approval and rollback |
| `autonomous-test-execution` | Runs a natural-language test **memory-first, snapshot-on-failure**, verifies outcomes, reports honestly |
| `application-identity-resolution`, `locator-intelligence`, `knowledge-evaluation`, `browser-safety-and-governance` | Shared rules (the memory-first policy lives in `locator-intelligence`) |

## What has been demonstrated

Against the mock Claims Portal (`examples/claims-application`, v1 and a drifted v2), through the real Playwright MCP server (`evals/live/lifecycle.mjs`):

1. **Discovery:** 4 UI states across 2 pages (one of them a tab state, one a validation state), 1 snapshot each; every element's locator validated live by selector (hover, read-only).
2. **Test run on v1:** "Submit a claim" passes with **0 snapshots**; every action used a saved locator on the first try.
3. **Test run on v2 (UI drift):** the 2 changed elements fail, one snapshot each, deterministic recovery, test still passes; unaffected steps use no snapshot.
4. **Dreaming:** proposes alias updates for both renames, nothing changes until approved; a removed control is proposed `missing` only after 2 consecutive observations.
5. **Test run on v2 again:** passes with **0 snapshots**: learned once, reused.

Plus 93 tests and a golden evaluation (`aik eval`) that has been shown to fail when safeguards are removed.

## Quick start

```
uv venv --python 3.11 && uv pip install jsonschema pytest
.venv/bin/python -m pytest                                   # unit tests + golden eval gate
scripts/install.sh claude-code --project /path/to/project    # or: gemini-cli / codex (untested)
claude mcp add playwright --scope project -- npx @playwright/mcp@latest --snapshot-mode none
export PATH="$PWD/bin:$PATH"                                 # `aik`, the runtime CLI
examples/claims-application/serve.sh &                       # mock app on :8765
(cd evals/live && npm install) && node evals/live/lifecycle.mjs "$(which npx)" "$PWD"
```
Then ask your agent: *"Discover http://127.0.0.1:8765/app/index.html"* and later *"Run `examples/sample-test-cases/submit-claim.md`"*. Details: `integrations/`.

## Layout

```
skills/        the 7 skills (SKILL.md + references/ + templates/)
runtime/       snapshot-parser, identity-resolver, knowledge-client (store, ingest, compare, recover, results, CLI),
               dreaming-engine, evaluation-runner
schemas/       application, page, element, locator, observation, proposal (JSON Schema)
bin/aik        runtime CLI        scripts/install.sh   harness installer
integrations/  playwright-mcp (verified facts), claude-code, gemini-cli, codex
evals/         golden dataset + live lifecycle eval
examples/      claims-application (mock app, v1/v2), sample-test-cases
knowledge/     application knowledge (git-ignored; never part of the reusable framework)
```

## Design guarantees (each enforced by schema, runtime or test)

- Snapshot refs and coordinates never become identities or locators; they exist only in observation evidence.
- Memory first: a saved locator is rendered to a selector and used as the action `target` with no snapshot. A snapshot is taken only after missing knowledge, unknown state, or a failed/ambiguous locator.
- Never guess: ambiguous or missing matches are refused and reported, not picked.
- A click is not a pass: a test is `passed` only with at least one verified assertion.
- Knowledge changes are versioned, explained by evidence, approved when needed, and reversible; observations are append-only.

## Known limitations

- The live eval plays the agent's decisions with a script. **No LLM agent has been run end to end yet**, in any harness. Gemini CLI and Codex integrations are untested.
- Hover-only or visually-hidden controls don't appear in the accessibility tree and are not discovered; `aik mark-locator` doesn't yet record a failure reason.
- Recovery handles renamed controls (same role, same component). Role changes, moved controls and changed business meaning are reported, not auto-resolved.
- Dreaming's thresholds are tuned on the small golden set; extend it with your application before trusting them.
- Test-data management and authentication flows are out of scope.
