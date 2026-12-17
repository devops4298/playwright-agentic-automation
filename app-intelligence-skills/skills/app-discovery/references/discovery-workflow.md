# Discovery Workflow

## 1. Plan journeys (before touching the app)

A journey is an ordered path to a meaningful state, e.g. "Open Claims list -> open a claim -> Claim Details -> Edit -> validation errors". Record each as `{journey_id, description, steps[], safety_class}` (see `templates/discovery-record.json`). Sources, in order of trust: journeys the user gave; the user's confirmation of journeys you propose from visible navigation; existing manual test cases.

Do not invent journeys that mutate data. A step is allowed in discovery only if it is `read` or `write-reversible` (see the safety skill). If reaching a state requires a committing action (e.g. a confirmation page after Submit), stop and ask the user for approval or for a test environment and data to use.

## 2. Walk each journey

For each step: act -> wait for the page to settle -> establish what you reached.

- **New URL/route** -> new page (or an existing page with different parameters: same `page_id`, e.g. `/claims/123` and `/claims/456` are one page `claim-details`).
- **Same URL, different UI** (dialog opened, tab switched, edit mode, validation shown) -> new state of the same page.
- **Already ingested this state in this run?** Do not snapshot again.

## 3. Reaching states safely

| State kind | How to reach it without committing |
|---|---|
| dialog | click the opener; ingest; close with Cancel/Escape |
| tab | click the tab |
| edit | click Edit/enter edit mode; leave with Cancel |
| validation | trigger client-side validation (submit empty form only if the app validates before sending; otherwise skip and note it) |
| empty / error / loading | only if reachable by approved navigation; do not break the app to find them |

Leave the app as you found it: close dialogs, cancel edits.

## 4. Stopping rules

Stop and ask when: login/MFA is required and not provided; a CAPTCHA, consent or legal gate appears; a step would commit or destroy data; the page leaves the approved origins; you reach a state you cannot identify. Record the stop in the report as `blocked`, with the reason.

Stop exploring a journey when its last approved step is ingested and validated. Do not wander.

## 5. After the run

Summarise coverage and gaps. Unvisited parts of the application are *unknown*, not *absent*: say so.
