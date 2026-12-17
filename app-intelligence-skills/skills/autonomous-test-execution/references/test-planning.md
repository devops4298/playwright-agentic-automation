# Test Planning

Turn each manual step into a record: `{n, text, action, element (business name), input, expectation, safety_class}`.

Example: "Enter the required information" is not executable. Expand using the knowledge base: list the form's required fields (from `aik search` / the validation state's messages: `claim-details-validation` shows which fields are required) and the values the test case or user supplied. If a required value is not supplied, ask; do not make up business data.

Rules:
- One action per step. Typing into a field and selecting from a combobox are separate steps; selects use `browser_select_option` with a value from the element's recorded `options`.
- Navigation steps map to links/menus that exist as elements; use their locators, not raw URLs, unless the test says to open a URL.
- Every verification sentence in the test case becomes an assertion attached to the step that triggers it.
- Steps that commit data (submit, save, pay) are executed once; steps that destroy data need explicit approval.
- If the plan needs elements not in the knowledge base, run `app-discovery` for that journey first (or use recovery for isolated gaps).
