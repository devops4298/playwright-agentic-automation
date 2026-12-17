# Snapshot parsing

Never read raw snapshots to build locators. Save the snapshot to a file (`browser_snapshot` with `filename`) and parse it:

`python runtime/snapshot-parser/snapshot_parser.py <file>` -> JSON list of interactive elements: `role`, `name`, `state`, `href`, collapsed `context`, `locator_hint`, `role_name_count`, ephemeral `ref`.

Rules:
- `role_name_count > 1` means the role+name locator is ambiguous. Add context (ancestor `list`/`listitem`/landmark) or use another strategy. Never `.first()`.
- `ref` goes only into `observation.temp_refs`, never a locator.
- Names are exact as reported (including glyphs like `❯Mark all as complete`).
- Absence of `[checked]` means unchecked.

Format details and fixtures: `integrations/playwright-mcp.md` and `runtime/snapshot-parser/fixtures/`.
