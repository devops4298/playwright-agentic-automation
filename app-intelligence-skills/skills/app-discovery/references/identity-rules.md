# Identity Rules (summary)

Full rules: `skills/application-identity-resolution/SKILL.md`.

- IDs are slugs; element IDs look like `<prefix>.<name>-<role>`.
- Never derive an ID from a snapshot ref, position, or counter.
- Known IDs are reused; renames go through `--overrides`, not by editing stored IDs.
- Collisions and dynamic names are flagged for review, never silently merged.
- Repeating controls are one identity with `repeating: true`.
- Unnamed controls are reported, not invented.
