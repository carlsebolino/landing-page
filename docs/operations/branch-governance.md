# Azure Repos administrator guide

**Phase 6 · 15 December 2026 · Local preparation only.** Azure DevOps is on the company network and no Azure test repository is
available. No server policies or permissions have been inspected or changed.
The checks below use synthetic data until the company environment is available.

| Step | Available locally | Outstanding in Azure |
| --- | --- | --- |
| 6B · `dev` | Policy export checker and protected push fixtures | Apply policies and test PRs, target updates and server rejection |
| 6C · `main` | Policy export checker, source validator and merge tree tests | Verify independent builds, release review and completed merge |
| 6D · Access | Permission review and recovery procedure | Check effective rights and record allowed and denied actions |

## Current state

The local checkout at `ed70da1` on `codex/restructure` has a local `main` and
no exact `dev` ref. The cached `origin/dev-gf` is a different branch. Local hooks,
cached refs and [PR rehearsals](release-runbook.md#rehearse-a-bypass-before-rollout)
cannot establish Azure enforcement.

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

Use one project security group, `ttk_contributor`. An authorized administrator
checks **Project settings → Permissions** and creates the group only if absent.
Under **Members**, include only people trusted to approve their own releases.
Record the group GUID, membership, owner and review date. If replacing groups,
review each member, migrate rules and verify effective rights before retiring
obsolete assignments. Keep existing administrators and service identities separate.

Apply these [reviewer policies](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#automatically-include-reviewers)
on both `dev` and `main`.

1. Under **Require a minimum number of reviewers**, set the minimum to one.
   Enable **Allow requestors to approve their own changes**. Clear
   **Prohibit the most recent pusher from approving their own changes**.
   Reset approval votes on source updates, retain objections and require
   resolved comments.
2. Under **Automatically included reviewers**, require one vote from
   `ttk_contributor` with a blank path filter. Enable requestor approval
   on this rule too. A member who authored the PR or pushed last can
   explicitly approve it. That vote satisfies both rules. A nonmember's
   vote alone cannot satisfy the group rule.
3. Keep the [named maintainer rule](#sensitive-file-ownership) separate.
   PR approval grants no pipeline editing rights. The same member may
   separately approve staging and the production swap.

### Limit access to this repository and its pipelines

Use a private project with [Basic access or higher](https://learn.microsoft.com/en-us/azure/devops/repos/git/view-pull-requests?view=azure-devops).
Keep access specific to this repository and its approved definitions. Check
logs and artifacts for sensitive data before granting access. Verify that
unrelated private resources remain inaccessible by name and direct URL.

1. In **Project settings → Repositories → target repository → Security**,
   allow Read, Create branch, Contribute and Contribute to pull requests for
   feature work and compliant PRs. Enforce policies and deny bypass on both
   protected branches. Keep policy and permission management separate.
2. On each approved definition, open **Pipelines → Pipelines → … → Manage
   security**. Allow **View build pipeline** and **View builds**. Grant
   **Queue builds** only on **TTK Staging** after the
   [staging safeguards](release-runbook.md#deploy-and-probe-staging-8c-and-8d)
   pass. Prevent definition creation, edits, deletion, variable overrides,
   check management, bypass and direct Azure deployment.
3. Review each member's inherited and nested permissions, especially built-in
   Contributors and team memberships. A narrow grant cannot cancel broader
   access. Test with an ordinary member in a disposable project. Verify an
   eligible vote counts, unrelated users cannot satisfy the rule and only the
   pinned staging run can deploy after explicit approval by the requester or another member. Try changing
   the definition, overriding the pin and queuing main. All must fail.
   Record effective access in the [offline review](../features/pipeline-access.md).

See Microsoft's [project security groups](https://learn.microsoft.com/en-us/azure/devops/organizations/security/add-manage-security-groups?view=azure-devops),
[reviewer rules](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#automatically-include-reviewers)
and [pipeline security](https://learn.microsoft.com/en-us/azure/devops/pipelines/policies/permissions?view=azure-devops#set-object-level-pipeline-permissions).

### Sensitive file ownership

Require a named maintainer on both branches for the paths below. Use a
separate required rule with self-approval disabled. Include edits to existing
files. The group alone cannot approve changes to the pipeline or its checks.
Consult the relevant owners and preserve existing required policies.

| Responsibility | Proposed owner | Paths on both branches |
| --- | --- | --- |
| Pipelines | Pipeline maintainers | `/pipelines/*` |
| Quality and validation | Validation owners | `/scripts/*`, `/tests/*`, `/.githooks/*`, `/.gitattributes`, `/pyproject.toml`, `/.vscode/tasks.json` |
| Dependencies | Security owners | `/requirements.txt`, `/requirements-dev.txt`, `/locks/*`, `/scripts/locks.py`, `/scripts/maintenance.py` |
| Security and governance | Security owners | `/audit-exceptions.json`, `/scripts/audit.py`, `/scripts/secret_scan.py`, `/scripts/artifact.py`, `/scripts/pr_guard.py`, `/scripts/validate_main_pr.py`, `/AGENTS.md`, `/docs/agents/*`, `/docs/operations/*` |
| Authentication | Security owners | No authentication feature yet. Review `/config.py` and `/app/__init__.py` now. Add actual authentication paths with the first feature. |
| Infrastructure | Pipeline maintainers | No infrastructure files yet. Map the actual paths before introducing them. |

Join paths with a semicolon in Azure's filter field. Verify that changing
`/scripts/locks.py` requires maintainer review alongside the group rule.
Verify new paths, renames and deletions when the layout changes.
Keep the protected copies
of the validators and their definition settings under independent control.

## Check policy exports offline

For later review, compare each target with the [required builds](release-runbook.md#pull-request-build-validation-5b-and-5c).
Both need automatic, blocking shared checks and an independent guard on the proposed
merge, without path filters. Rebuild on source updates and expire immediately on
target changes. On `main` also require the independent [source check](release-runbook.md#main-pr-source-check-5a)
for same-repository `dev` and verify the proposed tree matches the source tree.
After proving [the 8E staging gate](release-runbook.md#gate-and-revalidate-the-promotion-8e-and-8f)
in a sandbox, add its independent required definition to `main`. Append
`--staging $stagingId` to the main export check below for release readiness.
Without it the checker assesses only the Phase 6 baseline.

Run the local rehearsal from the repository root on Windows. Tests use synthetic
policies, mocked PR metadata and disposable local Git repositories. They cover
the hook, source and tree checks. They cannot prove a server refused a push.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_branch_policies.py tests/test_pre_push.py tests/test_pr_guard.py tests/test_validate_main_pr.py
```

Once connected, an authorized administrator can save each branch-specific
`az repos policy list` result above as a UTF-8 JSON array outside the checkout.
Use separate before and after files. Set the snapshot paths, repository GUID,
group GUID (`$contributors`), named maintainer GUID (`$maintainer`) and distinct
build definition IDs from the approved change record. Do not infer trusted IDs from the export under review.

```powershell
.\.venv\Scripts\python.exe -m scripts.branch_policies dev $devSnapshot --repository $repo --reviewer $contributors --maintainer $maintainer --shared $sharedId --guard $guardId
.\.venv\Scripts\python.exe -m scripts.branch_policies main $mainSnapshot --repository $repo --reviewer $contributors --maintainer $maintainer --shared $sharedId --guard $guardId --source $sourceId
```

The [checker](../../scripts/branch_policies.py) reads files only. Exit 0 means
the checked fields match, 1 reports policy differences and 2 indicates an input
or scope problem. It expects one exact scope per required rule, the same group on
both branches and a named maintainer with explicit positive filters covering
`/pipelines/*` and `/scripts/*`. Check other sensitive paths manually. Reconcile shared
or inherited scopes manually. Never remove them to satisfy the checker. Confirm
the export is complete, current and matches the portal. Check membership,
group vote thresholds, path ownership, trusted build contents, additional
policies and effective access independently. See the
[Azure CLI policy implementation](https://github.com/Azure/azure-devops-cli-extension/blob/master/azure-devops/azext_devops/dev/repos/policy.py)
for policy type IDs. The checker does not run in the PR pipeline.

The CLI policy families are `az repos policy approver-count`, `required-reviewer`,
`comment-required`, `merge-strategy` and `build`. Compare their `create --help` and
`update --help` options with the saved settings. Use the portal for options the
extension cannot represent. Keep changes for separately authorized reviews.

## Rollout on the company network

Use an authorized disposable Azure project first. Confirm the 6A baseline,
reviewer assignments, independent definitions and maintainer approval. Retain
passing and blocked Azure runs from the [5C rehearsal](release-runbook.md#rehearse-a-bypass-before-rollout)
before changing active branches. Rehearse all destructive or bypass scenarios
only on disposable refs with test identities. Stop on a missing prerequisite.

### 6B · Protect dev first

1. In **Branch policies** for the exact `dev` ref, set the [review rules](#reviewer-decisions)
   above. Require comment resolution. Require the named maintainer for
   sensitive paths and test a change spanning two ownership areas. Use squash only.
2. Under **Build validation**, add separate required automatic policies for the
   shared checks and the guard. Leave path filters empty. Set expiration to
   **Immediately when dev is updated**. Check the new export against 6B.
3. Open an active feature PR. Both builds must queue on creation. An unresolved
   thread, failed build or missing group vote must block completion. Test an
   ordinary PR as a group member who authored and pushed the change. Approve
   it yourself. Push a source update, verify the vote clears and both builds
   rerun, then approve again. Confirm a nonmember's vote alone fails and a
   pipeline change still needs the named maintainer.
4. Advance the target through a second compliant PR. Record that the previous
   builds expire and fresh ones run against the new merge. Confirm the original
   PR completes after all checks. In the sandbox, record a direct push rejected
   **by Azure** from a test client without the local hooks and an unchanged tip.
   Keep the evidence before moving to 6C.

### 6C · Protect main separately

Repeat 6B on `main` with the same group and maintainer rules, expiration on updates
to `main` and a third required automatic build for 5A. Select **Basic merge
(no fast-forward)** alone under **Limit merge types**. Check the main export.
Neither the merge option nor a reviewer proves the PR source. Require the
independent source and guard results.

| Disposable PR | Expected result |
| --- | --- |
| Feature, hotfix, foreign fork named `dev` or missing trusted metadata | Source check blocks completion |
| Same repository's `dev` with a proposed merge tree different from the source | Guard blocks completion. Reconcile on `dev` and repeat validation. |
| Same repository's `dev`, identical tree, all builds green and all required votes | Compliant sandbox promotion completes with exactly two parents |

Record the pre-merge target, PR source and completed merge SHAs. In a full
checkout, `git show -s --format=%P $merge` must list the prior target and recorded
source in that order. Compare `git rev-parse "$merge^{tree}"` with
`git rev-parse "$source^{tree}"` using the recorded SHAs. Stop on any difference.
Route urgent fixes and permanent reverts through a short-lived branch into
`dev`, then promote normally. Exact-source staging evidence belongs to 8E.
Phase 6 alone cannot authorize a production release.

### 6D · Verify effective permissions

For each branch, review **Branch security** and trace inherited access to its
source for users, nested groups, the branch creator, service accounts and
administrators. Supplement it with the restricted
[repository permission report](https://learn.microsoft.com/en-us/azure/devops/organizations/security/download-permissions-report?view=azure-devops)
where available. Record both the configured and [effective permissions](https://learn.microsoft.com/en-us/azure/devops/organizations/security/view-permissions?view=azure-devops).

| Identity | Expected capability | Must be blocked in the sandbox |
| --- | --- | --- |
| `ttk_contributor` | Push feature branches, complete compliant PRs, view runs, queue staging and explicitly approve own PRs, builds and swaps | Direct protected push, bypass, force push, protected branch deletion, policy or pipeline edits, other queues and direct swaps |
| PR build identities | Read the approved inputs and publish permitted results | Repository writes, bypass, production resources and release publication |
| Policy and security administrators | Only the approved administration duties for each role | Unreviewed exceptions or standing bypass for routine work |

Remove unauthorized grants at their source after approval. Check the impact
on other scopes first. A branch creator can have explicit rights. Do not rely
on Not set to override an inherited Allow. Preserve the ability to complete a
compliant PR. Verify denied push and completion bypass separately, then repeat
the positive PR and [reviewer isolation checks](#limit-access-to-this-repository-and-its-pipelines)
as representative users. Record any privileged exceptions explicitly.

**Emergency access.** Prefer an expedited PR through `dev`. If an exception is
independently authorized, record the incident, justification, named operator,
approver, one branch, exact permission and UTC expiry. Snapshot first. Limit the
grant to that window, revoke immediately after use and verify effective access
again. Preserve audit events, before and after tips and the recovery decision.
Reconcile through `dev` and rerun validation before normal releases resume.

For each scenario retain the environment, repository and ref, identity and role,
UTC time, action, expected and observed result, PR and run links, policy revision
and redacted evidence. Record a failure or missing evidence explicitly. Recheck
after changes to membership, build identities or inheritance. Use the restoration
procedure below if legitimate completion fails or a prohibited action succeeds.

## Restore after a later authorized change

1. If a change blocks compliant PRs or permits an unexpected bypass, pause affected
   merges and promotions. Notify the maintainer and security owner. Save a fresh
   snapshot and compare it with the approved baseline and change log. Stop on
   unrelated edits, missing evidence or a scope mismatch.
2. Obtain explicit restoration approval. Rehearse in a disposable project. In
   **Branch policies**, restore only affected settings at their original scope.
   Update existing IDs in place. Recreate a missing rule from reviewed settings
   and record its new ID. Retire a newly added rule only after confirming its
   origin, approval and replacement protection. Never disable checks to pass a PR.
3. For a reviewed CLI restoration, `az repos policy update` uses `--id` and
   `--config`. A missing rule uses `az repos policy create --config`. Prepare a
   supported configuration from the saved type, scope, flags and settings.
   Never replay a raw export or overwrite newer shared rules.
4. In **Branch security**, restore only altered explicit entries and inheritance
   at their original level. Revert any associated repository and pipeline grants
   and group membership changes against the same snapshot. Verify that unrelated
   access has not changed. Restore Not set by clearing the specific override.
   Avoid blanket permission resets. Escalate unsafe prior grants or shared-scope
   changes to their owner. Leave Git history and branch tips untouched.
5. Repeat the inventory. Have an independent reviewer compare settings and effective
   access, explain any ID changes and verify fresh validations on open PRs. Rehearse
   a compliant PR and a blocked unauthorized change in the test repository. Keep
   the pause in place on any mismatch. Record both snapshots, decisions, audit and
   run links, operator, reviewer and UTC completion time before resuming.
