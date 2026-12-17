# Knowledge Schema

Hierarchy: `Application -> Environment -> Page -> UI State -> Component -> Element -> Locator Version`. JSON Schemas in `schemas/` (`application`, `page`, `element`, `locator`, `observation`, `proposal`); every write is validated against them.

| Entity | Key | Notes |
|---|---|---|
| application | `application_id` | environments: id, base URL, observed app version |
| page | `page_id` | route pattern; states (with signature elements), components |
| element | `element_id` | role, accessible name, aliases (old names), component, `state_ids`, `identity_key`, `active_locator_version`, `repeating`, `review_flags`, `options` (selects), `status` (active / missing / deprecated / merged), stats |
| locator version | `element_id` + `version` | strategy, structured recipe, `status` (candidate / validated / stale / ambiguous / failed / deprecated), validation, stats, `created_by` (discovery / execution-recovery / dreaming), `supersedes_version`, evidence observation IDs |
| observation | `observation_id` | kind (snapshot, screenshot, locator-validation, action-result, assertion-result, test-step), source, outcome, `snapshot_required`, `temp_refs` |
| proposal | `proposal_id` | type, status, confidence, evidence, change, `before` (rollback) |

Invariants (enforced by schema or runtime): locator recipes cannot contain snapshot refs or coordinates; a `validated` locator has `match_count == 1`; snapshot refs appear only in `observation.temp_refs`; IDs are slugs.

Storage: SQLite (`knowledge/<db>`, git-ignored). `aik export` writes the latest docs as JSON files for review and diffing.
