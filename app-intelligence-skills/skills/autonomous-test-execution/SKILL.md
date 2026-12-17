---
name: autonomous-test-execution
description: Execute a manual test case written in natural language against a web application using stored application knowledge, Playwright MCP and verified outcomes, with a memory-first, snapshot-on-failure strategy. Use when the user gives a test case, steps or a scenario to run or verify in a browser.
---

# Autonomous Test Execution

Run a natural-language test case by resolving each step to a known element, acting through Playwright MCP, verifying the expected result, and recording what happened.

Read first: `skills/locator-intelligence` (**the memory-first policy is defined there and is mandatory**), `skills/browser-safety-and-governance`, `integrations/playwright-mcp.md` (server must run with `--snapshot-mode none`).

## Mandatory policy

ALWAYS TRY EXISTING VALIDATED APPLICATION KNOWLEDGE FIRST. Use snapshot tools only when required knowledge is missing, the page/state cannot be established, the locator is stale or ambiguous, or validation/execution fails. Never reuse a snapshot ref or screenshot coordinate. A successful click is not a passed test: verify the outcome.

## Procedure

1. **Plan the test.** Break the test case into steps. For each: the action, the business element, any input, and the **expected outcome** (assertion). Make expectations explicit; see `references/test-planning.md`. If a step has no stated expectation and it is the last step or commits data, add one and say so. Do not invent test data: use only what the test case or the user supplies (test-data management is out of scope; never use real customer data).
2. **Identify the run.** `application_id`, `environment_id`, a fresh `run-id`. Check safety class of each step (commit/destructive steps must be explicit in the test case).
3. **Establish the page/state without a snapshot.** `aik state-info --app A --page P`; probe the returned selectors (e.g. `browser_hover` with `target`) or compare URL/title. Only if this fails: recovery for the state (take one snapshot).
4. **For each step, memory first:**
   1. Resolve the element: exact `element_id` if known; else `aik search --query "<business description>"` to shortlist and choose by role/page/state. Ambiguous choice -> stop and ask; never guess.
   2. `aik lookup --app A --element-id E` -> `selector`, locator version/status. If `found: false` -> knowledge missing -> recovery path (5).
   3. Act with the matching Playwright MCP tool, passing `selector` as `target`. No snapshot.
   4. Record: `aik record-result --kind action-result --outcome success|not-found|ambiguous|failure --step N --element-id E --locator-version V --run-id R ...` (add `--expects` if the step has an expected outcome).
   5. Verify the expectation (`browser_wait_for`, a probe, or text/state read) and record it: `aik record-result --kind assertion-result --outcome success|failure --expected ... --actual ... --evidence <screenshot path>`. Take a screenshot at assertion points and on failure.
5. **On failure (the only time to snapshot)** follow `references/recovery-strategy.md`: classify the failure; take ONE snapshot (`browser_snapshot` with `filename`, or `browser_find`); `aik recover --element-id E --snapshot FILE --save --run-id R`; if `verdict: unique`, validate by acting with the new `selector` and record with `--snapshot-required --source recovery`. `ambiguous` or `not-found` -> stop that step as blocked and report; never retry a committing action unless a check proves the first attempt had no effect.
6. **Report.** `aik report --app A --run-id R --test-name "<name>"`. Present the verdict honestly: `passed` only if every step passed and at least one assertion verified the outcome; otherwise `failed`, `blocked` or `incomplete` with the reason. Include the metrics (memory hit rate, snapshot fallbacks, recoveries) and evidence paths.
7. **Learn.** If any locator changed, suggest running `app-knowledge-management` (compare + dream) so the change is consolidated with approval.

## Assertions

Assertions follow `references/assertion-policy.md`: assert on the business result (confirmation message, new row, changed state), not on the action itself. If the test case gives no way to verify, mark the step `unverified`: do not pass it.

## References
`references/test-planning.md`, `references/locator-resolution.md`, `references/recovery-strategy.md`, `references/assertion-policy.md`; report shape in `templates/execution-report.json`.
