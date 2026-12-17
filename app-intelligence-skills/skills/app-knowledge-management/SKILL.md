---
name: app-knowledge-management
description: Maintain and improve stored application knowledge: retrieve it, detect UI changes by comparing fresh observations, and run Dreaming to produce evidence-backed, versioned, reversible knowledge proposals. Use when an application is re-explored, after test runs that hit failures, or when asked to review, consolidate, audit or roll back application knowledge.
---

# Application Knowledge Management and Dreaming

Keeps the knowledge created by `app-discovery` and `autonomous-test-execution` correct over time. Everything is done through the `bin/aik` CLI; you reason about evidence, the runtime records and versions.

Read first: `skills/browser-safety-and-governance`, `skills/application-identity-resolution`.

## Three lifecycles (never mix them)

| Lifecycle | What it is | Where it lives | Who may change it |
|---|---|---|---|
| **Observation memory** | what was seen/done in the browser (snapshots, comparisons, action and assertion results) | `observations` (append-only) | anything, never edited |
| **Operational knowledge** | validated elements, pages, locator versions reused during execution | versioned `docs` | discovery ingest, recovery (locators only), approved proposals |
| **Consolidated knowledge** | operational knowledge improved by Dreaming | same docs, `created_by: dreaming` / applied proposals | only via an applied proposal |

Observations never overwrite operational knowledge. Operational knowledge is never edited in place: a change is a new version, and history is kept for audit and rollback.

## Workflows

### A. Retrieve
`aik lookup --app A --element-id E` (exact; returns element, active locator, rendered selector). `aik search --app A --query "submit claim"` only *shortlists* by business description; you pick the ID. `aik state-info` returns the probes that identify a state. Retrieval is deterministic; never use vector similarity to resolve a locator.

### B. Detect change (re-exploration)
1. Reach the state via an approved journey; `browser_snapshot` with `filename`.
2. `aik compare --app A --env E --page P --state S --url <url> --snapshot <file>`. Read-only against canonical knowledge: it records an observation and reports `new`, `missing`, `unchanged`, `drift_detected`.
3. Do **not** run `aik ingest` on a drifted state to "fix" it: ingest would mint a new identity for a renamed control and create a duplicate. Drift goes through Dreaming. Use `ingest` only for genuinely new pages/states (see `app-discovery`).

### C. Dream
`aik dream --app A` reviews all observations and execution results and creates `pending` proposals. It writes nothing to operational knowledge. Proposal types:

| Type | Triggered by | Meaning |
|---|---|---|
| `locator-update` | element missing + same-role element with a similar name appeared (unique best match) | likely renamed control; new locator version, old name kept as alias |
| `alias-update` | a recovered locator validated live but element metadata still has the old name | catch metadata up with what execution already proved |
| `mark-missing` | element absent in >= 2 consecutive comparisons of a state, no replacement found | probably removed; marked `missing`, not deleted |
| `stale-locator` | >= 2 failures of the active locator with no success since | locator drifted |
| `merge-duplicates` | near-identical names, same page/role/component | possible duplicate identity |

Ambiguous cases (two plausible matches within the margin) go to `unresolved` in the output. They are **never** turned into proposals; ask the user or collect more observations.

### D. Review and decide
Read each proposal's `summary`, `reasoning`, `evidence` (observation IDs, similarity) and `confidence`. Then:
- `aik apply --proposal ID --approved-by <person> --reason "..."` after human approval (required unless D2).
- **D2 policy:** `aik apply-eligible --app A --policy <name>` applies only `auto_apply_eligible` proposals (confidence >= 0.85 and name similarity >= 0.75, unique match). Use it only if the user has set that policy; the decision is recorded as `policy:<name>`.
- `aik reject --proposal ID --rejected-by <person> --reason "..."` when the evidence is wrong. A rejected proposal is not re-proposed.
- Never apply `merge-duplicates` or `mark-missing` without a human decision.

### E. Roll back
`aik rollback --proposal ID --by <person>` restores the prior element (and locator status). Locator-only rollback: `aik set-active-locator --element-id E --version N`. Inspect any entity's versions with `aik history`.

## Rules
- Explain every change: a proposal without evidence is invalid.
- Never silently merge ambiguous elements; never delete knowledge.
- After applying, re-run `compare` to confirm the drift cleared.
- Report: proposals created/applied/rejected, unresolved items, remaining drift.

## References
`references/knowledge-schema.md`, `references/versioning.md`, `references/dreaming.md`, `references/change-detection.md`; proposal shape in `templates/knowledge-proposal.json`.
