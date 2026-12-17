# Playwright MCP Integration

All skills drive the browser only through [Playwright MCP](https://github.com/microsoft/playwright-mcp). This framework adds no browser automation of its own.

> **Verification status.** Verified live on 2026-12-17 against `https://demo.playwright.dev/todomvc` (Playwright MCP as registered in Claude Code; tool names are `mcp__playwright__browser_*`). Results are recorded inline as **[VERIFIED]**. Re-verify when the MCP version changes; other harnesses (Gemini CLI, Codex) have not been tested.

## Setup

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest"] } } }
```

Harness-specific registration is in `claude-code.md`, `gemini-cli.md`, `codex.md`.

## Tools used

| Purpose | Tool (typical name) | Notes |
|---|---|---|
| Navigate | `browser_navigate`, `browser_navigate_back`, `browser_tabs` | |
| **Snapshot** | `browser_snapshot` | Accessibility tree with ephemeral `ref`s. Gated by the memory-first policy. |
| Screenshot | `browser_take_screenshot` | Evidence only; never for locating. |
| Act (ref-based) | `browser_click`, `browser_type`, `browser_fill_form`, `browser_select_option`, `browser_hover`, `browser_press_key`, `browser_handle_dialog` | Require a `ref` from the **latest** snapshot. |
| Wait / assert | `browser_wait_for` | Text appears/disappears, time. |
| Programmatic (Playwright API) | **`browser_run_code_unsafe`** | **[VERIFIED]** Named `browser_run_code_unsafe` in the current MCP (not `browser_run_code`). Takes `code`: `async (page) => {...}` (or `filename`); returns the function's return value as JSON. Available with no extra flag in this setup. Runs in the MCP server process, so treat it as privileged (see Safety). |
| Programmatic (in-page JS) | `browser_evaluate` | **[VERIFIED]** Runs in the page context only. No `page`, no `getByRole`. DOM only. |
| Snapshot to file | `browser_snapshot` with `filename` | **[VERIFIED]** Writes the YAML to disk and returns only a path, so the tree does not enter agent context. Absolute paths work. |

## The core integration problem

Playwright MCP's action tools take a snapshot `ref`. Memory-first execution needs to act from a *saved locator* **without** taking a snapshot. There are two possible routes, to be confirmed in Phase 2:

- **Route A (preferred): locator-based code.** Use `browser_run_code_unsafe` to run `page.getByRole(...)`, `getByLabel(...)`, `getByTestId(...)` built from the saved recipe, then `.click()`/`.fill()`. Gives uniqueness (`locator.count()`), visibility and enabled checks, and acting, all with no snapshot. **[VERIFIED]: Route A works.** Tool is `browser_run_code_unsafe(code)`. Run with no prior snapshot, `page.getByRole('textbox', {name:'What needs to be done?'}).fill(...)`, `.press('Enter')`, `getByRole('checkbox',{name:'Toggle Todo'}).click()` and `isChecked()` all worked, and `page.url()` / `page.title()` are available for cheap probes. Observed resolution semantics:

| Case | Behaviour | Framework consequence |
|---|---|---|
| 1 match | `count()` = 1, action succeeds | Normal path. |
| 0 matches | `count()` = 0; `click({timeout})` throws `Timeout Nms exceeded` | Pre-check `count()`; pass a short `timeout` so a stale locator fails fast instead of waiting 5s+. |
| >1 matches | `count()` = N; action throws `strict mode violation: ... resolved to N elements` | Treat as ambiguous, escalate to next fallback locator / snapshot. Never use `.first()` silently. |

Code must wrap actions in `try/catch` and return a structured result (`{count, visible, acted, error}`) rather than letting it throw, so the executor can classify the failure.
- **Route B (fallback): resolve-by-evaluate.** **[VERIFIED]** `browser_evaluate` has DOM only (no Playwright locators), so Route B cannot reproduce role+name matching faithfully. If `browser_run_code_unsafe` is unavailable (e.g. disabled by policy), resolve the element in-page using role/name/label queries, validate count, and act via DOM calls or by returning a marker. Less faithful to real user input; use only when Route A is unavailable.

If neither route works, the "snapshot only on failure" guarantee cannot hold, and the framework must record `snapshot_required: true` on every step and flag this in the report. Do not silently degrade.

## Cheap probes (no snapshot)

Used to establish page and state, and to validate locators:

- Current URL and title via `page.url()` / `page.title()` in `browser_run_code_unsafe` (**[VERIFIED]**).
- Element existence and counts for the state's `signature_elements` via locator `count()` / `isVisible()`.
- `browser_wait_for` with expected text for postconditions.

## Snapshot refs

Refs (`e5`, `ref=e5`) are valid only for the snapshot that produced them. They are allowed in `observation.temp_refs` and nowhere else. The schemas enforce that locators cannot carry a `ref`.

## Snapshot format (observed)

Fixtures: `runtime/snapshot-parser/fixtures/todomvc-*.snapshot.yml`. Points the parser must handle:

- Lines are `- role "name" [attr] [ref=eN]: inline text`; nesting by 2-space indent.
- State flags appear as bare brackets: `[checked]`, `[active]`, `[cursor=pointer]`; `[level=1]` is key=value. `[ref=eN]` is ephemeral.
- Name is optional (`generic [ref=e1]`, `list`, `contentinfo`); inline text after `:` is content, not name.
- Pseudo-nodes: `- text: ...` and property lines like `- /url: ...` (children of links). These are not elements.
- Names can include decorative glyphs: the "Mark all as complete" checkbox is `"❯Mark all as complete"` (its label text is `❯`-prefixed). Locators must use the name as the accessibility tree reports it.
- Refs are renumbered between snapshots (r1 vs r2 differ), confirming they must never be persisted.
- Many nodes are `generic` wrappers; the parser should collapse them for context paths.
- The snapshot omits the checked state for unchecked items, so absence of `[checked]` means unchecked.

## Parsing snapshots

Snapshots are parsed deterministically by `runtime/snapshot-parser` into a role/name/context tree. Agents read the parsed output, not the raw tree, when generating locators.

## Safety

See `skills/browser-safety-and-governance`.
