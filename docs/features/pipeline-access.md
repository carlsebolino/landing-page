# Review pipeline access for ttk_contributor

Azure DevOps administrators use this offline review before enabling releases.
A `ttk_contributor` member can approve their own pull requests, queue
**TTK Staging** with locked inputs and approve their own build and swap.
Each decision is explicit. After main validation, approve both production
checks. Members cannot edit pipelines, change checks or swap slots directly.
Sensitive changes still need a named maintainer.

## How to use it

1. Follow the [branch guide](../operations/branch-governance.md#check-policy-exports-offline).
   Use the same verified group GUID for `--reviewer` on both branches and
   `--approvers` below. Pin it as `TTK_CONTRIBUTOR_ID` on dev and main. Supply the named control owner's GUID as `--maintainer`.
2. Record effective access for each member and the three resource checks using
   the [runbook example](../operations/release-runbook.md#configure-swap-approval-9c).
   Keep each redacted JSON file outside Git. Pass the staging deployment ID
   as `--staging-definition`. The PR staging gate has its own definition.
3. From the repo root, run the following with the project interpreter.
   The example uses synthetic IDs and the runbook fixture saved as `review.json`.

```text
python -m scripts.production_checks review.json --definition 8 --environment 5 --staging-definition 9 --staging-environment 6 --approvers aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --reservation-seconds 3600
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
authorized sandbox, confirm a single member can approve their PR and each release
step. Verify a nonmember cannot satisfy the group requirement and edits fail.
Record the results in the [acceptance record](../operations/acceptance.md#before-activation).

## Where to change it

The [branch checker](../../scripts/branch_policies.py) and
[access checker](../../scripts/production_checks.py) review local evidence.
Administrators configure [pipeline permissions](../operations/azure-pipelines.md#who-can-run-and-approve)
and external approvals in Azure DevOps.
