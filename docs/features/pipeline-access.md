# Review pipeline access for ttk_contributor

Azure DevOps administrators use this offline review before enabling releases.
Contributors can view builds. The existing queue permission for staging does
not authorize a manual deployment. Only the Dev completion trigger qualifies.
Verify the project-scoped `ttk_contributor` group can act on the
[VPN checks](vpn-release-checks.md) in both pipelines.
Keep the explicit deployment approvals separate. Only a member of
`TTK_Maintainers` can satisfy the PR vote, including on their own PR.
Neither role grants permission to edit pipelines or administer checks.

## How to use it

1. Follow the [branch guide](../operations/branch-governance.md#check-policy-exports-offline).
   Supply the maintainer group GUID as `--maintainer` and `TTK_MAINTAINERS_ID`.
   Use the existing deployment group GUID for `--approvers` below.
2. Record effective access for each member and the three resource checks using
   the [runbook example](../operations/release-runbook.md#configure-swap-approval-9c).
   Keep each redacted JSON file outside Git. Pass the staging deployment ID
   as `--staging-definition`. Use the numeric ID of `ttk-staging` for
   `--staging-environment` and of `ttk-production` for `--environment`.
   Use those dedicated environment names as the JSON keys. Keep
   `InsightsEngineAzureServiceConnection` as the service connection. Include the shared `thread-slots` lock.
3. From the repo root, run the following with the project interpreter.
   The example uses synthetic IDs and the runbook fixture saved as `review.json`.

```text
python -m scripts.production_checks review.json --definition 8 --environment 5 --staging-definition 9 --staging-environment 6 --approvers aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --evidence-ttl-seconds 3600
```

Exit 0 confirms the supplied fields match. This command cannot grant access
or prove what Azure enforces.

## What can go wrong

Exit 2 means the approval record or arguments failed validation. Compare the
IDs with the approved change record, check inherited permissions and collect
fresh evidence if the snapshot covers production alone. All three checks
must allow self-approval. If an author vote fails, check the protected ID
and Azure's `votedFor` attribution for the completed PR. Keep rollout disabled
while any discrepancy remains.

## How to verify it

```text
python -m pytest -q tests/test_branch_policies.py tests/test_production_checks.py tests/test_release.py tests/test_slot_preparation.py tests/test_dev_build.py
```

Expect all tests to pass, including rejection of unsafe records. In an
authorized sandbox, confirm a maintainer can approve their own PR. Verify a contributor alone cannot
satisfy that requirement. Test deployment approvals and edit denials separately.
Record the results in the [acceptance record](../operations/acceptance.md#before-activation).

## Where to change it

The [branch checker](../../scripts/branch_policies.py) and
[access checker](../../scripts/production_checks.py) review local evidence.
Administrators configure [pipeline permissions](../operations/azure-pipelines.md#who-can-run-and-approve)
and external approvals in Azure DevOps.
