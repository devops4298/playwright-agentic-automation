# Dreaming

Dreaming is consolidation over history. A single run can't see that a button's accessible name changed over several releases, or that a control has been absent for two comparisons; Dreaming can.

**Deterministic part (runtime):** candidate generation and scoring.
- Rename detection: pair each *missing* element with *new* candidates of the same role and component role; similarity = 0.6 x character ratio + 0.4 x token overlap. A pair is accepted only if it beats every rival (on both sides) by >= 0.2; otherwise it is reported as `unresolved`.
- Confidence = 0.6 x similarity + 0.25 (unique match) + 0.15 (same component name). `auto_apply_eligible` needs confidence >= 0.85 and similarity >= 0.75.
- Absence needs >= 2 consecutive observations; stale locator needs >= 2 failures with no intervening success; duplicates need character similarity >= 0.92.
- Idempotent: the same evidence never produces the same proposal twice.

**Judgement part (you):** read the evidence and decide. Check that the renamed control really is the same business element (same purpose, same position in the flow, same neighbours). Use screenshots only if the text evidence is insufficient. When uncertain, leave the proposal pending and say why.

Dreaming never writes operational knowledge. Thresholds live in `runtime/dreaming-engine/dreaming_engine/dreaming.py`; change them only with an evaluation run (`skills/knowledge-evaluation`).
