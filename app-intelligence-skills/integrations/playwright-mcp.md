# Playwright MCP Integration

All skills drive the browser only through [Playwright MCP](https://github.com/microsoft/playwright-mcp). This framework adds no browser automation of its own.

> **Verified live** on 2026-12-17 against `@playwright/mcp@latest` and https://demo.playwright.dev/todomvc, using an MCP stdio client. Re-verify when the MCP version changes: tool names and parameters have shifted between releases.

## Required server configuration

```json
{ "mcpServers": { "playwright": { "command": "npx", "args": ["@playwright/mcp@latest", "--snapshot-mode", "none"] } } }
```

**`--snapshot-mode none` is required.** By default every action tool returns a full snapshot (or a diff) with fresh refs. That defeats memory-first execution: the agent would receive a snapshot after every step whether or not it needs one. With `none`, actions return only the executed code, page URL/title and console count. An explicit `browser_snapshot` still works and is the only way a snapshot enters the conversation.

Recommended extras per application: `--allowed-origins "https://app.example.com"` (scope enforcement), `--secrets <dotenv file>` (credentials never typed into chat), `--isolated` for discovery runs (clean profile), `--test-id-attribute <attr>` if the app uses something other than `data-testid`.

## Tools used

| Purpose | Tool | Notes |
|---|---|---|
| Navigate | `browser_navigate`, `browser_navigate_back`, `browser_tabs` | |
| **Snapshot** | `browser_snapshot` | Accessibility tree with ephemeral `[ref=eN]`. Gated by the memory-first policy. Supports `target` (sub-tree), `depth`, `filename`. |
| Targeted lookup | `browser_find` (`text` / `regex`) | Searches the snapshot and returns only matching nodes with their refs and ancestor path. Cheaper than a full snapshot; **preferred first recovery step**. Still captures a snapshot internally, so it counts as a snapshot event. |
| Screenshot | `browser_take_screenshot` | Evidence only; never for locating. |
| Act | `browser_click`, `browser_type`, `browser_fill_form`, `browser_select_option`, `browser_hover`, `browser_press_key`, `browser_drag`, `browser_file_upload`, `browser_handle_dialog` | `target` accepts a **selector or a snapshot ref** (see below). |
| Wait / assert | `browser_wait_for` (`text`, `textGone`, `time`) | |
| Probe | `browser_evaluate` | JS in the page: URL, title, DOM facts. No access to Playwright locators. |
| Programmatic | `browser_run_code_unsafe` | Arbitrary Playwright code with `page`. Documented by Playwright as RCE-equivalent. Optional; see below. |

## Memory-first mechanism: selector targets (verified)

Action tools take `target`: "Exact target element reference from the page snapshot, **or a unique element selector**". Verified working with no snapshot ever taken:

| Recipe strategy | `target` string | Result |
|---|---|---|
| role-name | `role=textbox[name="What needs to be done?"]` | `page.locator('role=textbox[name="..."]').fill(...)` |
| role-name (code form) | `getByRole('textbox', { name: 'What needs to be done?' })` | accepted, same effect |
| scoped-chain | `role=listitem >> internal:has-text="buy milk"i >> role=checkbox` | accepted |
| test-id | `getByTestId('x')` / `internal:testid=[data-testid="x"s]` | same engine; not exercised on the demo app (no test ids) |

So a saved locator recipe is **rendered to a selector string and passed as `target`**. No snapshot and no unsafe code is needed.

**Uniqueness is enforced for free.** If the selector matches more than one element, the tool returns an error: `strict mode violation: ... resolved to 4 elements` with a list of candidates. Treat that as `reason: ambiguous`; never pick one. A selector with zero matches times out (use a short action timeout, `--timeout-action`), treated as `reason: not-found`.

The recipe renderer lives in `runtime/knowledge-client` (deterministic, tested). Recipes remain structured data; the string is derived on demand.

## Validating a locator

- **Default (no unsafe tool):** *validation is the action.* Strict-mode gives the uniqueness check; Playwright's own actionability checks give visible/enabled. For read-only precheck use `browser_wait_for` with expected text, or run the action and verify the postcondition.
- **Optional pre-validation:** `browser_run_code_unsafe` can return `count()`, `isVisible()`, `isEnabled()` in one call (verified: `{"count":1,"visible":true,"enabled":true,...}`). Because the tool is RCE-equivalent, use it only if the user has approved it for this session, with code generated from a fixed template by the runtime, never agent-authored free text.

## Cheap probes (no snapshot)

- URL/title: returned by every action response under `### Page`; or `browser_evaluate` `() => location.href`.
- State signature: the state's `signature_elements` checked via `browser_wait_for` text or a selector action with a short timeout.

## Snapshot refs

Refs (`e5`) are valid only for the snapshot that produced them. Verified: numbering restarts and shifts between snapshots (`Delete` button was `e37` in one and absent in another). Refs are allowed in `observation.temp_refs` and nowhere else; `locator.schema.json` rejects them.

## Snapshot format (input to `runtime/snapshot-parser`)

YAML-like text inside a ```yaml fence in the tool response:

```
- heading "todos" [level=1] [ref=e7]
- textbox "What needs to be done?" [active] [ref=e8]
- link "All" [ref=e32] [cursor=pointer]:
  - /url: /todomvc/#/
- generic [ref=e6]:           # structural nodes; not meaningful by themselves
```

Real fixtures are in `tests/fixtures/snapshots/`.

## Other observations

- The browser profile persists between server runs unless `--isolated` is set; use `--isolated` for discovery and evals so state doesn't leak between runs.
- Responses include `Console: N errors`; the demo app emits one benign console error on load, so don't treat the count as failure by itself.

## Safety

See `skills/browser-safety-and-governance`.
