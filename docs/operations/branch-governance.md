# Azure Repos administrator guide

**Phase 6 · 15 December 2026 · Local preparation only.** GitHub holds a temporary
copy. Azure DevOps is on the company network and no Azure test repository is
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

Set **Require a minimum number of reviewers** to **1** on each branch during
its separately authorized rollout. One eligible person's vote must satisfy
both the minimum and the required reviewer rule.

| Target | Minimum | Who can satisfy the rule | Merge strategy |
| --- | --- | --- | --- |
| `dev` | 1 independent approval | Designated repository reviewer | Prefer squash |
| `main` | 1 independent approval | Designated release reviewer | Basic merge only, two parents, no fast-forward |

Exclude the author and most recent pusher. Reset approval votes on source updates,
retain objections, block wait or reject votes and require resolved comments.
PR approval grants no production deployment authority.

### Choose a named user or a group

Under **Branch policies → Automatically included reviewers**, add one **Required**
rule per branch. Leave its path filter blank and disable requester self-approval.
Choose one of the following [reviewer options](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#automatically-include-reviewers).

- **Named user.** Select one authorized person. If that person authored the PR,
  pushed last or is unavailable, the PR stays blocked. Use a group for backup
  coverage.
- **Project group (recommended).** An administrator can create a custom project
  security group such as `Flask Landing Page Approvers` after authorization.
  Check for an existing group first. For a new group, use
  `az devops security group create --scope project --org $org --project $project --name "Flask Landing Page Approvers"`.
  Add eligible reviewers under **Project settings → Permissions → group → Members**.
  In the branch policy, select the group
  alone in the rule and require one member. Include a backup. Use this group on
  `main` only if all members may review releases. Otherwise use a release-qualified
  group or named release reviewer there.

Selecting several required users or groups can require more votes. Record the
chosen identity, membership, owner and approval date for each branch. See
[project security groups](https://learn.microsoft.com/en-us/azure/devops/organizations/security/add-manage-security-groups?view=azure-devops)
and [membership management](https://learn.microsoft.com/en-us/azure/devops/organizations/security/change-project-level-permissions?view=azure-devops).

### Limit access to this repository and its pipelines

Apply the same scope to a named user or group. First record existing memberships,
permissions and the exact repository and pipeline IDs. Use a private project with
[Basic access or higher](https://learn.microsoft.com/en-us/azure/devops/repos/git/view-pull-requests?view=azure-devops)
for code review. Avoid project-wide Readers, Contributors and team memberships
that grant broader access.

1. Under **Project settings → Repositories → target repository → Security**,
   allow **Read** and **Contribute to pull requests**. The latter also permits
   opening and commenting on PRs. Leave code writes, branch creation, bypass,
   policy edits and permission management ungranted. Check the repository's
   [Strict Vote Mode](https://learn.microsoft.com/en-us/azure/devops/repos/git/repository-settings?view=azure-devops#strict-vote-mode-setting).
   If enabled, voting requires Contribute. Stop for a maintainer decision before
   granting write access or changing that setting.
2. In **Pipelines → Pipelines**, open each approved definition for this repository,
   then **… → Manage security**. Allow only **View build pipeline** and **View
   builds** there. Check logs and artifacts for unrelated or sensitive data before
   granting access. Exclude shared definitions that expose other repositories.
   Leave queue, edit, delete, administration, service connections and deployment
   access ungranted. New definitions need a separate check.
3. Inspect each member's effective access, including nested groups and inherited
   permissions. A narrower assignment cannot cancel broader grants. Project
   metadata remains visible through **View project-level information**. If strict
   isolation is essential and existing grants prevent it, stop and review a
   dedicated private project with the administrator.

Check Microsoft's [repository permissions](https://learn.microsoft.com/en-us/azure/devops/repos/git/set-git-repository-permissions?view=azure-devops),
[permission definitions](https://learn.microsoft.com/en-us/azure/devops/organizations/security/permissions?view=azure-devops)
and [pipeline security](https://learn.microsoft.com/en-us/azure/devops/pipelines/policies/permissions?view=azure-devops#set-object-level-pipeline-permissions).

**Acceptance check for a disposable project.** As a representative reviewer,
verify that one eligible vote satisfies both review policies on each branch
and an unrelated user's vote alone does not. Check self-approval and a source
update. Confirm access to the intended code, PRs and build results. Check that
unrelated private repos and pipelines are inaccessible in lists and by direct URL,
and that pushes, build queuing and edits are blocked. Record failures before rollout.

### Sensitive file ownership

Proposed owners should advise the designated approver. Confirm with the maintainer
and security owner that the selected approver can cover every applicable area.
Use the same qualified user or group for required path rules. Invite specialists
as optional reviewers. If a separate mandatory owner is needed, flag the conflict
for review before rollout. Preserve existing required policies.

| Responsibility | Proposed owner | Paths on both branches |
| --- | --- | --- |
| Pipelines | Pipeline maintainers | `/pipelines/*` |
| Quality and validation | Validation owners | `/scripts/*`, `/tests/*`, `/.githooks/*`, `/.gitattributes`, `/pyproject.toml`, `/.vscode/tasks.json` |
| Dependencies | Security owners | `/requirements.txt`, `/requirements-dev.txt`, `/locks/*`, `/scripts/locks.py`, `/scripts/maintenance.py` |
| Security and governance | Security owners | `/audit-exceptions.json`, `/scripts/audit.py`, `/scripts/secret_scan.py`, `/scripts/artifact.py`, `/scripts/pr_guard.py`, `/scripts/validate_main_pr.py`, `/AGENTS.md`, `/docs/agents/*`, `/docs/operations/*` |
| Authentication | Security owners | No authentication feature yet. Review `/config.py` and `/app/__init__.py` now. Add actual authentication paths with the first feature. |
| Infrastructure | Pipeline maintainers | No infrastructure files yet. Map the actual paths before introducing them. |

Join paths with a semicolon in Azure's filter field. For a change to
`/scripts/locks.py`, test that one qualified reviewer can cover both validation
and security without a second required vote. Verify new paths,
renames and deletions when the project layout changes. Keep the protected copies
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
reviewer identity GUIDs and distinct build definition IDs from the approved
change record. Do not infer trusted IDs from the export under review.

```powershell
.\.venv\Scripts\python.exe -m scripts.branch_policies dev $devSnapshot --repository $repo --reviewer $devReviewer --shared $sharedId --guard $guardId
.\.venv\Scripts\python.exe -m scripts.branch_policies main $mainSnapshot --repository $repo --reviewer $releaseReviewer --shared $sharedId --guard $guardId --source $sourceId
```

The [checker](../../scripts/branch_policies.py) reads files only. Exit 0 means
the checked fields match, 1 reports policy differences and 2 indicates an input
or scope problem. It expects one exact scope per required rule. Reconcile shared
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
Never target the temporary GitHub remote.

### 6B · Protect dev first

1. In **Branch policies** for the exact `dev` ref, set the [review rules](#reviewer-decisions)
   above. Require comment resolution. Add the same qualified reviewer for
   sensitive paths and test a change spanning two ownership areas. Prefer squash.
2. Under **Build validation**, add separate required automatic policies for the
   shared checks and the guard. Leave path filters empty. Set expiration to
   **Immediately when dev is updated**. Check the new export against 6B.
3. Open an active feature PR. Both builds must queue on creation. An unresolved
   thread, failed build or author-only approval must block completion. Resolve
   the thread and obtain one independent approval. Push a source update and
   verify approval clears and both builds rerun.
4. Advance the target through a second compliant PR. Record that the previous
   builds expire and fresh ones run against the new merge. Confirm the original
   PR completes after all checks. In the sandbox, record a direct push rejected
   **by Azure** from a test client without the local hooks and an unchanged tip.
   Keep the evidence before moving to 6C.

### 6C · Protect main separately

Repeat 6B on `main` with the designated release reviewer, expiration on updates
to `main` and a third required automatic build for 5A. Select **Basic merge
(no fast-forward)** alone under **Limit merge types**. Check the main export.
Neither the merge option nor a reviewer proves the PR source. Require the
independent source and guard results.

| Disposable PR | Expected result |
| --- | --- |
| Feature, hotfix, foreign fork named `dev` or missing trusted metadata | Source check blocks completion |
| Same repository's `dev` with a proposed merge tree different from the source | Guard blocks completion. Reconcile on `dev` and repeat validation. |
| Same repository's `dev`, identical tree, all builds green and one eligible release vote | Compliant sandbox promotion completes with exactly two parents |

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
| Contributor or designated PR completer | Push a feature branch and complete a compliant PR with applicable Contribute rights | Direct protected push, both bypass rights, force push, branch deletion, policy or permission edits |
| Named reviewer or group member | Read this repository, vote and see approved pipeline results | Code writes, unrelated private resources, build edits or queuing, elevated rights |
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
