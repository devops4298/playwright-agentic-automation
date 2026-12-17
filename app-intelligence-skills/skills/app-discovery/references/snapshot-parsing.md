# Snapshot Parsing

Playwright MCP's `browser_snapshot` returns an accessibility tree:

```
- heading "todos" [level=1] [ref=e7]
- textbox "What needs to be done?" [active] [ref=e8]
- list [ref=e18]:
  - listitem [ref=e23]:
    - checkbox "Toggle Todo" [ref=e25]
- link "All" [ref=e32] [cursor=pointer]:
  - /url: /todomvc/#/
- paragraph [ref=e10]: Double-click to edit a todo
```

Line grammar: `- role "accessible name" [attr] [ref=eN]:` + optional inline text; `/url` lines are properties of the parent. `generic` nodes are structural noise.

## What `runtime/snapshot-parser` does

`parse_snapshot(text)` builds a tree; `extract_candidates(root)` returns interactive elements (button, link, textbox, checkbox, combobox, tab, ...) with:

- `role`, `name` (accessible name)
- `component`: nearest container role (form, navigation, dialog, table, list, toolbar, ...). Rows/list items are *instances*, not components.
- `scope`: ancestor containers, outermost first (used to disambiguate locators)
- `temp_ref`: the snapshot ref. EPHEMERAL: stored only in the observation's `temp_refs`.

Do not parse snapshots by eye or by hand-rolled regex. If the parser rejects a line it raises `ValueError` with the line: that means the snapshot format changed; report it, don't work around it.

## Pointers

- Always save snapshots to a file (`filename` argument) and ingest the file. Raw trees are large and are not knowledge.
- Fixtures of real snapshots: `tests/fixtures/snapshots/`.
- Use `depth` or `target` on `browser_snapshot` to snapshot a sub-tree (e.g. only an open dialog) when the whole page is unchanged. Ingest it with the same `page_id` and the dialog's `state_id`.
