# Test Case: Submit a claim

Application: Claims Portal (`claims-portal`), environment `local` (`examples/claims-application/serve.sh`, http://127.0.0.1:8765/app/index.html)

Test data (synthetic): claimant name `Jane Doe`, amount `1500.00`, claim type `Auto`.

1. Open the Claims Portal.
2. Navigate to Claim Details (New Claim).
3. Enter the claimant name, claim amount and select the claim type.
4. Click Submit Claim.
5. Verify the confirmation message "Claim submitted successfully" is shown.

Expected result: the claim is submitted and the confirmation message with a reference is displayed.
