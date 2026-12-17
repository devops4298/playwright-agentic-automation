---
name: knowledge-evaluation
description: Run and interpret the golden evaluation and the live lifecycle evaluation that measure discovery, knowledge management and autonomous test execution quality. Use before and after changing any skill, prompt, runtime code, threshold or Playwright MCP version, or when asked whether the framework is working correctly.
---

# Knowledge Evaluation

Correctness comes before autonomy. Every change to a skill, runtime service, threshold or Playwright MCP version must be checked against the golden dataset before it is trusted.

## Run

```
aik eval                                   # offline golden eval (deterministic, seconds)
node evals/live/lifecycle.mjs <npx> <repo> # live lifecycle eval (real Playwright MCP + mock Claims Portal)
aik eval --live-summary knowledge/claims-portal/lifecycle-summary.json   # adds live metrics
pytest                                     # unit tests + the golden eval as a regression gate
```
The live eval needs Node, `npm install` in `evals/live/`, and `examples/claims-application/serve.sh` running. It plays the agent's decisions with a script so the machinery is tested deterministically; it does not test an LLM's judgement (see "What is not measured").

`aik eval` exits non-zero if any metric violates `evals/golden/thresholds.json` or any case fails.

## Metrics

| Capability | Metric | Measured by | Threshold |
|---|---|---|---|
| Discovery | element identity precision / recall | golden (6 snapshots incl. real Claims Portal and TodoMVC) | >= 0.99 |
| | duplicate identity rate | golden | 0 |
| | snapshot-ref leaks into knowledge | golden | 0 |
| | page and UI-state identification | live lifecycle (3 states of `claim-details` recorded) | pass/fail checks |
| Knowledge management | change detection accuracy | golden (13 drift cases) | >= 0.95 |
| | proposal precision / recall | golden | >= 0.95 / 0.90 |
| | ambiguity refusal accuracy | golden | 1.0 |
| | duplicate consolidation, locator drift detection | golden | 1.0 |
| Execution | knowledge retrieval hit rate (top-3) | golden | >= 0.85 |
| | recovery success rate / wrong-guess rate | golden | >= 0.90 / 0 |
| | assertion accuracy (report verdicts) | golden | 1.0 |
| | locator execution success, snapshot fallback frequency, autonomous completion rate | live lifecycle summary | >= 0.85 / <= 0.20 / 1.0 |

## Reading a result

- `failures` lists each failing case with got vs expected. Fix the cause; do not edit the expectation to match, unless you can show the *expectation* was wrong (record why in the commit). Refusal cases (`ambiguous`, `not-found`) failing means the runtime **guessed**: treat as the most serious class.
- A metric that is `null` was not measured in this run.
- Never lower a threshold to make a change pass. Raise a threshold only after the dataset has proved it can be met.

## Extending the golden dataset

Add a case whenever a bug or a real-world surprise is found. Use real snapshots captured through Playwright MCP (`browser_snapshot` with `filename`) from a non-sensitive environment, never customer data. Copy to `evals/golden/snapshots/`, then add the case to `discovery.json`, `change_detection.json` or `execution.json`. Review the expected identities by hand against the snapshot; the golden file is a reviewed baseline, not a dump of current output. Add a refusal case for every new guess-prone behaviour.

## What is not measured

- LLM judgement: how well an agent plans a test, picks among shortlisted elements, or words assertions. Evaluate separately by running real test cases and reviewing reports.
- Visual correctness, performance, cross-browser behaviour.
- Applications other than the two golden ones: add yours before trusting the framework on it.
