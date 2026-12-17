# Page / State / Component Model

```
Application -> Environment -> Page -> UI State -> Component -> Element -> Locator Version
```

- **Page**: a route pattern (`/claims/{id}`), independent of data values. `page_id` is a slug (`claim-details`).
- **UI State**: a distinct condition of a page. Kinds: `default`, `dialog`, `tab`, `edit`, `validation`, `loading`, `empty`, `error`, `other`. `state_id` is conventionally `<page_id>-<state>` (`claim-details-default`, `claim-details-validation-errors`).
- **Component**: a container context (form, navigation, table, dialog, toolbar, list). Derived from container roles by the parser; `component_id` is a slug of role + name (`navigation`, `form-claim-details`).
- **Element**: a control with a stable identity, belonging to one page, one component, and one or more states (`state_ids`).

## State signature

Each state has `signature.signature_elements`: up to three non-repeating elements that distinguish it (visible in this state, not in the page's other states). It lets the executor establish "which state am I in?" with cheap selector probes and no snapshot. `aik ingest` computes it; later ingests of other states refine what "distinguishing" means.

## Rules

- Same URL, new dialog -> same page, new state.
- Different data on the same route -> same page, same state.
- A state is recorded only once reached and ingested; the model does not guess unvisited states.
- `entered_from` (how to reach the state from another) is recorded when a journey step transitions between states, so test execution can navigate there.
