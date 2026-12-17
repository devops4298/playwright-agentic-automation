---
name: app-discovery
description: Explore a web application through approved journeys using Playwright MCP and record structured, stable-identity knowledge of its pages, UI states, components, elements and locators. Use when the user gives an application URL and asks to discover, map, learn or onboard an application.
---

# Application Discovery

Turn a live web application into structured knowledge: pages, UI states, components, elements, relationships and locator candidates, each with a stable identity and supporting evidence. Not a pile of screenshots.

Read first: `skills/browser-safety-and-governance` (scope, credentials, action classes) and `skills/application-identity-resolution`. Locator rules are in `skills/locator-intelligence`. Setup and the Playwright MCP details are in `integrations/playwright-mcp.md` (Playwright MCP must run with `--snapshot-mode none`).

## Principles

- **Journey-driven.** The home page does not reveal the app. Explore only approved journeys: navigation paths and interactions the user listed or confirmed. If none were given, propose a journey list (from visible navigation) and get approval before going beyond read-only navigation.
- **Observe, then record deterministically.** You capture; `aik` (the runtime CLI) parses, assigns identities, and stores. Do not hand-write element IDs, locator recipes or JSON for the store.
- **Snapshots are temporary.** Refs (`e5`) are evidence inside an observation, never identities or locators.
- **One snapshot per new page/state.** Do not re-snapshot a state you already ingested.
- **Safe actions only.** Discovery never performs `write-committing` or `destructive` actions.

## Procedure

1. **Prepare.** Confirm application, environment, base URL and the approved journeys. Ensure the app is registered: `aik init-app --app <id> --name <name> --env <env> --base-url <url>` (idempotent). Credentials come from the environment/session, never from chat or files.
2. **Follow a journey step** with Playwright MCP (navigate, click navigation, open a dialog, switch a tab). Use selector or ref targets as needed. Wait for the page to settle (`browser_wait_for`).
3. **Capture the state.** Call `browser_snapshot` with a `filename` under `knowledge/<app>/snapshots/` so the raw tree stays out of the conversation. Decide `page_id`, `state_id`, state kind and `id_prefix` (see the identity skill and `references/page-state-model.md`).
4. **Ingest.** `aik ingest --app ... --env ... --page ... --state ... --state-kind ... --url <current url> --id-prefix ... --snapshot <file> [--overrides <file>]`. Read the JSON result: new element IDs, selectors, `repeating`, `needs_review`, `skipped_unnamed`.
5. **Validate locators on the live page** (read-only). For each non-repeating element, call `browser_hover` with `target` = the element's `selector`.
   - success -> `aik mark-locator ... --status validated --match-count 1 --visible`
   - *strict mode violation* -> `--status ambiguous --match-count <N from the error>`
   - timeout / not found -> `--status failed --match-count 0`
   Skip elements that are legitimately not visible in this state. Never click to validate.
6. **Resolve review items.** For each `needs_review` and each skipped unnamed control, decide (override ID, note, or leave flagged). Re-run ingest with `--overrides` if you rename.
7. **Take a screenshot only when needed:** a control that is not in the accessibility tree, an ambiguity you can't resolve from text, or evidence the user asked for. Save under `knowledge/<app>/evidence/`; screenshots may contain sensitive data (see safety skill).
8. **Continue the journey** to the next page/state; repeat from step 2.
9. **Report.** Summarise per page and state: elements recorded, validated/ambiguous/failed counts, flags needing review, journeys completed, anything blocked and why. Fill in `templates/discovery-record.json` if the user wants a record of the run.

## Done when

Every approved journey is walked; every page/state reached is ingested; each element's locator is validated, or explicitly marked ambiguous/failed with a reason; open review items are listed. Not done when you merely visited the pages.

## References

- `references/discovery-workflow.md`: journey planning, state exploration, stopping rules
- `references/snapshot-parsing.md`: snapshot format, what the parser extracts
- `references/page-state-model.md`: pages vs states vs components
- `references/identity-rules.md`: summary of identity rules (full rules in `application-identity-resolution`)
