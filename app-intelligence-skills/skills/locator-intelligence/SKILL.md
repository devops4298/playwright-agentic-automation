---
name: locator-intelligence
description: Shared rules for resolving, validating, generating and versioning element locators. Defines the mandatory Memory-First, Snapshot-on-Failure policy. Use whenever an agent must find or act on a UI element in a known application, during discovery, test execution or recovery.
---

# Locator Intelligence

This skill is the single source of truth for how an agent finds a UI element.
`autonomous-test-execution` and `app-discovery` reference it and must not restate or weaken it.

## Mandatory policy

**ALWAYS TRY EXISTING VALIDATED APPLICATION KNOWLEDGE FIRST.**

**ONLY USE SNAPSHOT TOOLS WHEN** (1) required knowledge is missing, (2) the current page or state cannot be established, (3) the locator is stale or ambiguous, or (4) validation or execution fails.

Never reuse a temporary snapshot reference (`e5`, `ref=...`) across snapshots. Never reuse screenshot coordinates.

## Decision procedure

Run these steps in order for every element needed.

1. **Establish context.** Identify `application_id` and `environment_id`. Establish the current `page_id` and `state_id` without a snapshot: use the tab URL/title, and the state's `signature` checks (see `integrations/playwright-mcp.md`, "Cheap probes"). If the state cannot be established, go to step 6 with reason `state-unknown`.
2. **Look up the element** by exact `element_id` (deterministic lookup; never similarity search). If missing, go to step 6 with reason `knowledge-missing`.
3. **Select the locator.** Take `active_locator_version`. Require `status = validated` and `applies_to_states` containing the current state (or empty = all). Otherwise go to step 6 with reason `locator-not-applicable` or `locator-stale`.
4. **Render and validate.** Render the recipe to a selector with `aik lookup` (it prints `selector`). Pass it as the `target` of the action tool; no snapshot is needed. Uniqueness is enforced by the tool: a selector matching several elements fails with a *strict mode violation* -> reason `ambiguous`; no match times out -> reason `not-found`. Never pick one of several matches. For a read-only check before a committing action, use `browser_hover` with the same `target`.
5. **Act, then verify the postcondition.** Record the outcome as an observation (locator version used, success/failure, `snapshot_required: false`). If the action itself fails, go to step 6 with reason `execution-failed`.
6. **Recovery (snapshot allowed).** Use ONE fresh observation. Prefer `browser_find` (text/regex): it returns only matching nodes with their refs and ancestry. Fall back to `browser_snapshot` (save with `filename`) when wider context is needed. Using only refs from that observation:
   1. Find the intended element by its stable identity, role, accessible name/aliases and component context.
   2. If more than one candidate fits, or none fits, stop: mark the step `blocked-ambiguous` / `blocked-not-found`. Do not guess.
   3. Generate a new locator recipe (preference order below). Do NOT store the ref.
   4. Validate the recipe on the live page exactly as in step 4.
   5. Retry only if the action is safe to retry (see `browser-safety-and-governance`) and the target is unambiguous.
   6. Save a new observation and a new locator version with `created_by: execution-recovery`, `status: candidate` (it becomes `validated` through the knowledge-management workflow, or immediately if validation proved `match_count == 1`).

Do not take extra snapshots in a single recovery. One failed element = at most one snapshot.

## Locator strategy preference (most durable first)

1. `test-id` (stable `data-testid` or equivalent)
2. `role-name` (ARIA role + accessible name)
3. `label` (form control by its label)
4. `scoped-chain` (role/name inside a named ancestor: dialog, form, region, row)
5. `placeholder`, `text`
6. `css`, `xpath` — last resort; record why nothing better was available

Rules:
- Scope with the component context when a name repeats on the page (e.g. "Edit" in each table row: scope to the row).
- `nth` is a last resort; justify it in the observation.
- Prefer exact name matching; use substring/regex only when the name legitimately varies (record this).
- Never include credentials, record IDs or other dynamic data in a recipe. Use a regex or scope instead.

## Versioning

- A changed recipe is a new `version`, never an in-place edit. Set `supersedes_version`.
- Keep failed and deprecated versions for audit and rollback.
- Success/failure counters belong to the locator version that was used.

## Reporting

Every locator use produces an observation recording: `element_id`, `locator_version`, `outcome`, `failure_reason`, `snapshot_required`. Execution and knowledge-management depend on this data.
