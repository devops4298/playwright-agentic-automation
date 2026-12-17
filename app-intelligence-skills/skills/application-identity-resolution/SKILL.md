---
name: application-identity-resolution
description: Rules for giving applications, pages, states, components and elements stable identities, and for resolving duplicates, collisions and repeating controls without silently merging anything. Use whenever new UI knowledge is recorded or an existing identity must be matched.
---

# Application Identity Resolution

Every entity has a stable ID: `application_id`, `page_id`, `state_id`, `component_id`, `element_id`. IDs are lowercase slugs (`^[a-z0-9]+([.-][a-z0-9]+)*$`). Example: `claims-portal` / `claim-details` / `claim-details-default` / `claim-actions` / `claim.submit-button`.

## What the runtime does (deterministic; do not redo by hand)

`runtime/identity-resolver` assigns element IDs as `<prefix>.<name-slug>-<role-suffix>` from role + accessible name + component, e.g. `todo.all-link`. It guarantees:

- **Never from refs, order or counters.** Snapshot refs (`e5`) change every snapshot.
- **Stable across runs.** The identity key is `page | role | name | component`; if the knowledge base already holds an ID for that key, it is reused.
- **No silent merges.** Same role+name in different components -> distinct IDs plus an `id-collision` review flag. Never collapse them.
- **Repeating controls are one identity.** The same control N times in one component (a checkbox per row) is one `element_id` with `repeating: true`; actions must scope to an instance (e.g. the row containing given text).
- **Unnamed controls are skipped**, not invented. Report them; ask for a better source of identity (label, test id, or a business alias).
- **`dynamic-name` flag** when a name contains long digit runs (record numbers). Such an element needs human review: the name will not be stable.

## What you (the agent) decide

1. **`id_prefix`**: a short business-domain noun for the page (`claim`, `policy`). Keep it identical for the whole application.
2. **Business names.** The runtime's default ID reflects the accessible name (`todo.what-needs-to-be-done-input`). When the business meaning is clearer, supply an override file `{"textbox|What needs to be done?": "todo.new-todo-input"}` to `aik ingest --overrides`. The override is stored with the identity and reused forever after; the old default never reappears.
3. **Page and state IDs.** A *page* is a route (`/claims/{id}`). A *state* is a distinct UI condition of that page (default, dialog open, validation shown, edit mode, tab selected). New dialog or validation view -> new `state_id`, same `page_id`. See `skills/app-discovery/references/page-state-model.md`.
4. **Review flags.** Resolve each `needs_review` item: rename via override, or leave flagged and note why. Do not clear a flag without evidence.

## When identities look the same

Two elements that seem to be the same logical control (renamed button, moved control) are **not** merged at ingest. Merging is a knowledge-management decision with evidence (`skills/app-knowledge-management`, Dreaming). At discovery time, record both and let change detection propose the merge.

## Never

- Use a ref, coordinate, DOM index or `nth` position as identity.
- Reuse an ID for a different logical element.
- Delete an ID. Mark it `deprecated` or `merged` (with `merged_into`) so history stays auditable.
