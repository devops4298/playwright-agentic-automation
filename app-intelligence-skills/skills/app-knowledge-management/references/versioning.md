# Versioning

- Element, page and locator docs are **append-only versions**. `store.put` creates version N+1 only when content that matters changed. Lifecycle fields (stats, status of a locator, evidence lists) are updated in place and do not create versions.
- A locator version is its **recipe**. A changed recipe is a new version with `supersedes_version`; old versions stay (status `stale` or `deprecated`).
- Operational changes always go through one of: discovery ingest (new knowledge), recovery (`aik recover --save`: new locator version + element pointer), or an applied proposal.
- Rollback restores a prior state as a **new** version (history is never rewritten): `aik rollback` for proposals, `aik set-active-locator` for locators.
- `aik history --kind element|locator|page --key <id>` shows every version.
