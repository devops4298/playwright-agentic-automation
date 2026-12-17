# Assertion Policy

- The test verdict depends on assertions, never on the absence of errors. `aik report` returns `incomplete` if actions succeeded but nothing verified the outcome.
- Assert the **business outcome**: confirmation text, a row appearing, a status changing, a validation message. Use `browser_wait_for` (`text`, `textGone`), a selector probe for an expected element, or a read of the visible text.
- Be specific: assert `"Claim submitted successfully"`, not "no error".
- Record expected and actual text in the assertion result. Attach a screenshot on the final assertion and on every failure.
- Negative tests: the expected outcome is the error message; assert it, and assert that the success message is absent.
- Do not weaken an assertion to make a test pass. If the application text changed legitimately, report it: the test case needs updating, it is not an automatic pass.
- Flaky signals (timers, animations): wait for the condition with a bounded timeout, never sleep a fixed time.
