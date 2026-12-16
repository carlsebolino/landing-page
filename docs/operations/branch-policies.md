# Branch policies for contributors and reviewers

Open a short-lived feature, fix or chore branch from `dev` and target
`dev` with your PR. Promote a staged revision through a separate PR from
`dev` to `main`. Urgent fixes follow the same route.

These are the intended Azure Repos rules. Live enforcement still needs
[administrator evidence](acceptance.md#before-activation). Confirm the
repository and exact refs first. If `dev` is missing, ask the maintainer
to confirm the baseline. Branches such as `dev-frontend` and `dev-gf`
are distinct from `refs/heads/dev`.

## What a PR needs

| Decision | Into `dev` | Into `main` |
| --- | --- | --- |
| Source | Short-lived working branch | Same repository's exact `refs/heads/dev`, with matching staging evidence |
| Required vote | One eligible `ttk_contributor` member | Same group and eligibility rules |
| Required builds | Shared checks and independent validation guard | Both checks plus the independent source check and staging gate |
| Merge | Squash only | Basic merge only, with two parents and no fast-forward. The result must preserve the source tree. |
| Next step | Protected CI builds the candidate once. | CI retests that candidate. Production approval is a separate decision. |

The designated reviewer can satisfy both the minimum vote and required
reviewer rule. A `ttk_contributor` member may approve their own PR even
when they pushed the latest commit. Select **Approve** explicitly. A nonmember's
vote alone cannot satisfy the group rule. Resolve comments and
outstanding objections. A source update clears approvals and retains
objections. A named maintainer must also review changes to
[sensitive paths](branch-governance.md#sensitive-file-ownership).

All required builds cover every path and run automatically. The intended
[build expiration setting](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#set-build-validation)
invalidates old results immediately when the target changes. Check the
new proposed merge before completing the PR.

## Diagnose a blocked PR

| Symptom | What to do |
| --- | --- |
| Local push rejected | Check every destination. A single protected update blocks the entire push. Push only the working branch and open a PR. |
| Review still pending after a vote | Check reviewer eligibility, group membership, [both requestor settings](branch-governance.md#reviewer-decisions), new commits, objections and unresolved threads. |
| Shared checks passed but the guard failed | Compare the proposed merge SHA and parents with the PR. For changes to validation files, request independent [fingerprint review](release-runbook.md#configure-the-test-project). |
| Source check rejected a promotion | Confirm both repository IDs, full refs and the recorded source SHA. A similarly named branch or a fork cannot qualify. |
| Proposed `main` tree differs | Reconcile changes through `dev`, rerun validation and stage the new candidate. Avoid resolving divergence inside the promotion merge. |
| Staging evidence expired or the source changed | Ask the release operator to reconcile the existing reservation. A new source needs its own successful build and staging evidence. |

A local hook rejection proves local behavior only. Administrators must
separately verify server-side denial of direct pushes, bypass, force
pushes and deletion, including inherited rights. Follow the
[effective permissions review](branch-governance.md#6d--verify-effective-permissions)
and the [administrator guide](branch-governance.md) for rollout and restoration.

## Check the rules offline

After [setup](../development/setup.md), run from the repository root with
the project interpreter. These tests use synthetic identities, simulated
PR metadata and temporary Git repositories.

```text
python -m pytest -q tests/test_branch_policies.py tests/test_pr_guard.py tests/test_validate_main_pr.py tests/test_pre_push.py
python -m scripts.branch_policies --help
```

For an authorized snapshot review, use the
[export procedure](branch-governance.md#check-policy-exports-offline).
Keep each JSON array outside Git. Take the repository, `ttk_contributor` and named maintainer GUIDs
and distinct positive definition IDs from the independent change record.
Use these PowerShell examples after setting those variables.

```powershell
$python = '.\.venv\Scripts\python.exe'
& $python -m scripts.branch_policies dev $devSnapshot --repository $repo --reviewer $contributors --maintainer $maintainer --shared $sharedId --guard $guardId
& $python -m scripts.branch_policies main $mainSnapshot --repository $repo --reviewer $contributors --maintainer $maintainer --shared $sharedId --guard $guardId --source $sourceId --staging $stagingGateId
```

Check `$LASTEXITCODE` after each command. The `--staging` value identifies
the **independent PR gate**. The manual staging deployment has a different
definition ID. Omitting this flag on `main` checks only the earlier baseline.

| Exit | Meaning |
| --- | --- |
| 0 | The [offline checker](../../scripts/branch_policies.py) found the expected fields. Verify live behavior and effective rights separately. |
| 1 | A required policy is missing or differs from the expected settings. Review the reported rule. |
| 2 | Check arguments, IDs, JSON and exact repository/ref scope. Reconcile broader scopes manually and preserve shared protections. |

For the completed promotion, record both parent SHAs in order, the source
tree and the merge tree. Compare them using the
[main verification steps](branch-governance.md#6c--protect-main-separately)
and follow the [pipeline handoff](azure-pipelines.md).
