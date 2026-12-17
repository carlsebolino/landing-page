# Azure Repos administrator guide

Protect `dev` first, then `main`. The local GitHub checkout has no exact
`dev` ref. Confirm the authoritative Azure Repos repository independently.
Use a sandbox first and keep deployments disabled during cutover.

| Azure baseline | Branch and tip | Policies and build IDs | Permissions and inheritance | Evidence |
| --- | --- | --- | --- | --- |
| `refs/heads/dev` | Unknown | Unverified | Unverified | Pending |
| `refs/heads/main` | Unknown | Unverified | Unverified | Pending |

The repository maintainer must confirm the organization URL, project and repository
GUIDs, default branch and migration status. If either ref is missing, record that
finding and stop for a separate branch decision. Never substitute another ref.

## Capture the baseline

An authorized Azure Repos administrator should copy the table into a restricted
change record. Include the identifiers above, UTC capture time, operator, independent
reviewer and links to redacted evidence. Keep raw exports outside Git. Repeat for
each branch before any later change and retain the original snapshot.

1. Open **Azure DevOps → Repos → Branches**, select the verified repository and
   locate the exact branch. Open **… → Branch policies**. Record every policy,
   including disabled and optional entries. Save its ID, revision, type, scope,
   match mode, enabled and blocking flags, and all settings. Include review counts,
   voting options, reviewer IDs and filters, merge types, comments, status checks,
   build definition IDs, triggers and expiration.
2. Check **Project settings → Repositories → All Repositories → Policies → Branch
   Policies** for project-wide rules. Match default-branch and prefix scopes too.
   Identify where each rule is managed. Preserve shared policies at their source.
   See [branch policies](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops)
   and [cross-repository policies](https://learn.microsoft.com/en-us/azure/devops/repos/git/repository-settings?view=azure-devops#cross-repo-branch-policies).
3. Return to **Repos → Branches → … → Branch security**. For each user, group,
   branch creator, build service and emergency account, record direct Allow, Deny
   or Not set, group memberships, inheritance source and effective access. Check
   Contribute, both bypass rights (push and PR completion), force push including
   deletion, Edit policies and Manage permissions. Compare with the parent repository
   permissions. [Branch creators can have explicit grants](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-permissions?view=azure-devops).
4. Have the reviewer reconcile the two branches against the exports below. Record
   a confirmed absence separately from an access error or incomplete inventory.
   Stop on gaps, conflicts or a changed revision. Refresh the snapshot before proceeding.

Use one row per policy or permission in the restricted record. For a shared
setting, list every affected branch before proposing a change.

| Ref and source scope | Policy ID and revision or identity and right | Current settings or direct and inherited access | Proposed difference | Evidence and reviewer |
| --- | --- | --- | --- | --- |
| | | | | |

### Read-only CLI equivalents

For Azure DevOps Services, use PowerShell with an existing authorized session and
the Azure DevOps CLI extension. Set `$org`, `$project` and `$repo` to the verified
organization URL and two GUIDs. Run each lookup separately and check its output
before continuing. Save JSON with its scope and timestamp in the change record.

```powershell
$scope = @('--org', $org, '--project', $project, '--detect', 'false', '--output', 'json')
az repos show --repository $repo @scope
az repos ref list --repository $repo --filter heads/ @scope
az repos policy list @scope
az repos policy list --repository-id $repo --branch dev @scope
az repos policy list --repository-id $repo --branch main @scope
az repos policy show --id $policyId @scope
```

Compare full ref names and tip IDs. Repeat the last command for each applicable
`$policyId` from the [policy inventory](https://learn.microsoft.com/en-us/cli/azure/repos/policy?view=azure-cli-latest).
Branch filters alone can miss broader scopes.

```powershell
az devops security permission namespace list --org $org --output json
az devops security permission list --org $org --id $gitNamespace --subject $subject --output json
az devops security permission show --org $org --id $gitNamespace --subject $subject --token $branchToken --output json
```

Use the Git Repositories namespace ID for `$gitNamespace` and a user email or
group descriptor for `$subject`. Verify the exact resource token for that project,
repository and ref before setting `$branchToken`. This is an access control resource
identifier. Never pass a credential here. If the token or subject cannot be verified,
use Branch security and record the gap. [Permission lookups](https://learn.microsoft.com/en-us/cli/azure/devops/security/permission?view=azure-cli-latest)
alone do not prove effective group access.

## Reviewer decisions

Use **Project settings → Permissions** to verify `TTK_Contributor`. Reuse the
existing `ttk_contributor` identity when equivalent. Grant developers Read,
Contribute, Create branch and Contribute to pull requests. Keep normal Contribute
access for compliant PRs. For contributors and build identities, verify no
effective force push, delete, policy bypass on push or completion, edit policy
or manage permissions rights on either target. Check inherited grants.

Choose a separate `TTK_Maintainers` group for reviewers. Use its GUID in
`TTK_MAINTAINERS_ID`. A maintainer vote does not confer pipeline administration.
Under **Repos → Branches → … → Branch policies**, configure both targets.

| Policy | Required settings |
| --- | --- |
| Minimum reviewers | One. Allow requestors to approve. Leave last-pusher prohibition off. Block objections and reset approvals on source updates. |
| Automatically included reviewers | Required `TTK_Maintainers`, one member, all paths. Allow requestors to approve here too. |
| Comments | Require resolution on all paths. |
| Build validation | Only TTK_PR_Checks. Automatic, required, blank path filter, expire immediately on target change. |
| Limit merge types | Squash only for dev. Basic no-fast-forward only for main. |

The temporary author-vote exception applies only to these two PR targets.
To retire it, disable author approval in both policies, update the offline
expectations and require an independent maintainer vote in completed-PR checks.
Keep [deployment approvals](release-runbook.md#configure-swap-approval-9c) separate.

### Sensitive file ownership

Maintainers must inspect PR changes to pipelines, scripts, dependencies, tests
and configuration. The PR can edit its own YAML. Protect pipeline definitions,
variables and checks in Azure and restrict [access](../features/pipeline-access.md).
The completed-PR checks require both a person credited to the group through
`votedFor` and an approved, blocking [policy evaluation](https://learn.microsoft.com/en-us/rest/api/azure/devops/policy/evaluations/list?view=azure-devops-rest-7.1)
scoped to that repository and branch. Verify actual API fields in the sandbox.

## Check policy exports offline

Use single-branch JSON exports from the CLI above and the project Python.
Replace these synthetic IDs with the repository GUID, maintainer group GUID
and TTK_PR_Checks definition ID.

```text
python -m scripts.branch_policies dev dev.json --repository aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --maintainer cccccccc-cccc-4ccc-8ccc-cccccccccccc --shared 10
python -m scripts.branch_policies main main.json --repository aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --maintainer cccccccc-cccc-4ccc-8ccc-cccccccccccc --shared 10
```

Exit 0 matches the checked fields. Exit 1 flags drift. Exit 2 means invalid
arguments, input or scope. Inspect broader policies separately. A snapshot
cannot prove membership, effective rights or live enforcement.

## Rollout and restoration

Verify direct push denial, vote reset, author and peer approval, contributor-only
rejection, broken tests, wrong PR sources, target updates and tampered evidence
in the [sandbox rehearsal](acceptance.md#before-activation). Record effective
pipeline permissions and deny definition edits, queue overrides and bypass.

During cutover, pause unrelated merges and deployments. Prove replacement
validation before retiring the independent guard, source and staging policies.
Require the replacement build and maintainer vote during the transition.
Never bypass a failed PR. Remove obsolete definitions, pool permissions and
variables only after checking all consumers. Keep existing Git history and logs.
For rollback, freeze writes, drain jobs and restore the saved compatible policies,
definitions, variables and permissions together. Recheck both branches before use.
