# Change Detection

`aik compare` classifies each named interactive element of a fresh snapshot by **identity key** (`page | role | normalised name | component role | component name`) against the active elements recorded for that state:

- `unchanged`: key present in both
- `new`: in the snapshot, not in knowledge
- `missing`: in knowledge for this state, not in the snapshot

A renamed control appears as one `missing` plus one `new`; Dreaming pairs them. A moved control (different component) also appears as missing + new; its component differs, so it is *not* auto-paired. That is reported as unresolved and needs a human.

Limits: compare sees only what the accessibility tree exposes; it does not detect visual changes, changed behaviour, or elements that exist only on hover. Absence of an element in one snapshot may mean the state was not fully reached: confirm the state with its signature probes first (`aik state-info`).
