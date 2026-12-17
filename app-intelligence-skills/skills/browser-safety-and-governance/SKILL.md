---
name: browser-safety-and-governance
description: Shared safety rules for any browser-driving agent task, covering approved scope, credential protection, data redaction, destructive-action gates and retry safety. Use before and during discovery and test execution against any real application.
---

# Browser Safety and Governance

Applies to every skill that drives a browser.

## Scope

- Act only on the application and environment the user named. Do not follow links to other origins unless the user listed them as in scope.
- Discovery follows **approved journeys** only: those the user provided or confirmed. Do not click through arbitrary navigation to "see what happens".
- Default to non-production environments. If the target looks like production, stop and ask before any state-changing action.

## Destructive and state-changing actions

Classify each action before executing it:

| Class | Examples | Rule |
|---|---|---|
| read | navigate, expand, switch tab, open dialog | allowed in scope |
| write-reversible | type into a field, select, toggle | allowed in scope |
| write-committing | submit, save, send, pay, approve | allowed only when the test step or approved journey explicitly requires it |
| destructive | delete, cancel account, bulk update | requires explicit user approval in this session; never during discovery |

- Never auto-retry `write-committing` or `destructive` actions unless a postcondition check proves the first attempt had no effect.
- Do not accept `beforeunload`/confirm dialogs that would discard or commit data unless the step says to.

## Credentials and sensitive data

- Credentials come from environment variables or the user's browser session. Never write them to knowledge, observations, reports, screenshots notes or logs.
- Do not type a secret into the chat or echo it back.
- Redact before persisting: tokens, session IDs, cookies, auth headers, passwords, national IDs, card numbers, personal data (names, emails, phone numbers, addresses) in snapshot text and URLs. Store structure and roles, not values. Strip sensitive query parameters from URLs.
- Screenshots may contain sensitive data: store them only in the git-ignored `knowledge/` area and mark the observation `redacted: false` if they were not scrubbed.
- Do not persist data from `browser_network_requests` bodies or storage/cookie inspection.

## Stop-and-ask conditions

Stop and ask the user when: login or MFA is needed and no approved method exists; a CAPTCHA appears; an element is ambiguous and the action is committing; the page shows an unexpected error or a legal/consent gate; the action would leave the approved scope.

## Evidence

Evidence is for audit, not a data dump. Capture a screenshot or snapshot summary at assertion points and on failure only, and reference it by path from the observation.
