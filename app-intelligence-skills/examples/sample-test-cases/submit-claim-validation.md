# Test Case: Required fields are validated

Application: Claims Portal, environment `local`.

1. Open the Claims Portal and navigate to Claim Details.
2. Without entering anything, click Submit Claim.
3. Verify the messages "Claimant name is required" and "Claim type is required" are shown.
4. Verify that "Claim submitted successfully" is NOT shown.

Expected result: submission is rejected with field-level messages.
