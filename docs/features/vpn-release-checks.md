# Approve a release and check both websites

For release operators and approvers. **Wait for Azure to show you the build.**
You never need to type its number, download a ZIP or start staging yourself.
Use the authorized sandbox until an administrator verifies the workflow.

## How to use it

1. **Before staging** connect to the company VPN. In the waiting `ttk-staging`
   approval, check the linked Dev run and intended change. Open the production
   home page and add `/healthz` to its address. If you see `{"build":"650"}`,
   note 650 as the old version. Keep that observation with the run so the
   next reviewer can compare it. Approve only if the old version is healthy
   and different from the new one.
2. **After deployment** open **CheckStaging** in the staging run. Open both
   home pages and both health links in the instructions. Check the change
   on staging. Compare the numbers as shown below. Choose **Resume** only
   when everything matches. Wait for **Succeeded** before requesting promotion.
3. **Before going live** the maintainer completes the reviewed dev to main PR.
   After approvals on `ttk-production` and `InsightsEngineAzureServiceConnection`, **BeforeSwap** asks you to check both
   sites again. Compare with the staging record. Resume authorizes the swap.
4. **After the swap** open **CheckProduction** and check both sites again.
   Save the decision and run link. Keep the old version in staging for recovery.

| Example with new build 701 | Staging | Production |
| --- | --- | --- |
| CheckStaging and BeforeSwap | 701 | 650 |
| CheckProduction | 650 | 701 |

## What can go wrong

Choose **Reject** for a missing number, login screen, wrong version, error
or unexpected page. Tell the release owner which site failed. The task rejects
after 60 minutes. If the swap started, rejection or timeout **does not undo
it**. Pause both pipelines and follow [recovery](../operations/release-runbook.md#rehearse-recovery-9a).
Do not rerun the swap. A check records a human decision. Azure does not
inspect your browser or compare the displayed numbers for you.

## How to verify it

Run `python -m pytest -q tests/test_release.py` for the offline rehearsal.
An administrator must test the links, group access, rejection, timeout and
successful handoff in an approved sandbox. See [diagnostics](release-diagnostics.md).

## Where to change it

See the [review prompts](../../pipelines/verify-sites.yml),
[staging trigger](../../pipelines/staging.yml), [promotion](../../pipelines/main.yml)
and [release checks](../../scripts/release.py).
