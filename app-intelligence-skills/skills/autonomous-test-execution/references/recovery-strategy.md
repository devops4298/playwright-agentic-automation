# Recovery Strategy (snapshot-on-failure)

| Failure | Evidence | Action |
|---|---|---|
| `knowledge-missing` | `lookup` found nothing | one snapshot, then `app-discovery`-style ingest of the state if it is a new page/state, or `recover` if the element should exist |
| `state-unknown` | signature probes fail | one snapshot of the page; identify state; if unrecognised, treat as new state |
| `not-found` | action times out | one snapshot, `aik recover` |
| `ambiguous` | strict mode violation | one snapshot (`browser_find` for the name), `aik recover`; if still ambiguous, stop |
| `execution-failed` | element found but action failed (disabled, covered, navigation) | diagnose first (wait, dialog, validation message); retry only if safe; snapshot only if the element itself is in doubt |

## `aik recover`

Takes the single fresh snapshot file and the `element_id`. Deterministically looks for same-role candidates ranked by name similarity to the element's name and aliases (+ component match). Verdicts:
- `unique`: one candidate >= 0.6 and ahead of the runner-up by >= 0.15. With `--save` it creates a new locator version (`created_by: execution-recovery`, status `candidate`), marks the old one `stale`, repoints the element, stores the snapshot as an observation. Then **validate by acting** with the returned `selector`.
- `ambiguous` / `not-found`: nothing is saved. Stop; report `blocked`. Do not choose manually from refs.

## Limits
- One snapshot per failed element, not per step. Reuse that snapshot for the same state only if the page has not changed.
- Retry once, with the new locator. A second failure is a failure.
- Changed role (button -> link), moved to another component, or changed business meaning are *not* handled by recovery: report, and let a human or Dreaming decide.
- Never retry committing actions blindly; see the safety skill.
