# Claims Portal (mock application)

A small, dependency-free mock of an enterprise claims application used to develop and evaluate the framework. It has two releases so UI drift can be tested for real:

| | v1 (`index.html`) | v2 (`index.html?v=2`) |
|---|---|---|
| Name field label | Claimant name | Claimant full name |
| Submit button | Submit Claim | Send Claim |
| Cancel link | present | removed |
| Attach Document button | none | new |

Pages: `#/claims` (claims list, table) and `#/claim/new` (Claim Details: tabs Details/Documents, form, client-side validation, confirmation `role=status`).

```
examples/claims-application/serve.sh          # http://127.0.0.1:8765/app/index.html
```

Application-specific knowledge discovered from it is written to `knowledge/` (git-ignored), not here. Use `evals/live/lifecycle.mjs` to run the complete discovery -> execution -> drift -> Dreaming -> re-execution lifecycle against it.
