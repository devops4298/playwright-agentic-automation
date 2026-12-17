# Locator Resolution

The policy and decision procedure are in `skills/locator-intelligence`. In execution terms:

1. `aik lookup` -> `selector` (rendered from the saved recipe, e.g. `internal:role=button[name="Submit Claim"s]`).
2. Pass it as `target` to the action tool. Playwright resolves it live. Exactly one match is required: more than one fails with *strict mode violation* (record `ambiguous`), none times out (record `not-found`).
3. Repeating elements (`repeating: true`, e.g. a Delete button per row): scope to the instance by chaining a row selector, e.g. `internal:role=row >> internal:has-text="CLM-1001"i >> <selector>`. If you cannot identify the instance unambiguously, stop.
4. `status` guidance: `validated` -> use. `candidate` -> usable; success will validate it. `stale`/`failed`/`ambiguous`/`deprecated` -> go straight to recovery. If the locator's last result in this run was a failure, do not retry it: recover.
5. Selector tools never need a snapshot ref. Do not call `browser_snapshot` just to obtain one.
