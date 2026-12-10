# Azure DevOps branch quality setup

Administrator runbook for the Frontend Starter (Azure DevOps Services, Azure Repos Git). YAML defines the checks; required branch policies enforce them. Complete this setup before enabling production releases. Do not change live policies without authorization.

For Azure resource provisioning, plan selection (reuse existing eligible Windows plan or start with S1), deployment slots, service connection, networking and environment checks, follow the companion `AZURE_APP_SERVICE_SETUP.md`. Reconcile both runbooks with the implemented pipeline and do not enable release credentials or production triggers until both setup checklists are verified.

## 1. Prerequisites and bootstrap

- Have an Azure DevOps project, Git repository, `dev` and `main` branches, and an authorized maintainer with Edit policies permissions. Pipeline creation/authorization and branch security changes may require additional privileges.
- For a new repository, establish a common initial history and commit the reviewed pipeline YAML under an explicitly approved bootstrap process. Keep release deployment disabled or uncredentialed until protection and deployment checks have been verified. For an existing repository, use its protected change process; do not disable policies to bootstrap.
- Ensure an agent pool, sufficient parallel-job capacity, and read access to the repository and required artifacts. No Azure deployment credentials are needed for PR validation.

## 2. Register pipelines

In Azure DevOps, go to **Pipelines > Pipelines > New pipeline > Azure Repos Git**, choose the repository, then **Existing Azure Pipelines YAML file** and select the appropriate branch/path. Save and name each definition clearly (UI labels may vary). Record the pipeline IDs in the project setup documentation.

| Suggested name | YAML | Purpose |
| --- | --- | --- |
| Frontend Starter - CI | `azure-pipelines-ci.yml` | PR checks and post-merge dev builds |
| Frontend Starter - Release | `azure-pipelines-release.yml` | Verified main promotions only; no rebuild |

The main-promotion provenance gate in this starter is a target-aware job in CI. Register one CI pipeline using `azure-pipelines-ci.yml` in this project and repository so the release can resolve it automatically. Keep deployment service connections restricted to the release definition. Do not select the release definition as a PR build policy.

Run CI successfully on `dev` before the first promotion. A PR validation run is not a release-eligible dev artifact. Use a safe initial run; do not click Run on an unconfigured release pipeline.

## 3. Configure dev build validation

1. Open **Repos > Branches** and find `dev` in the correct repository.
2. Select the branch's **... > Branch policies** (alternatively, Project settings > Repositories > select repository > Policies > branch).
3. Under **Build validation**, click **+**.
4. Configure the following and save:

| Field | Value |
| --- | --- |
| Build pipeline | Frontend Starter - CI (actual registered definition) |
| Path filter | Blank (all changes) |
| Trigger | Automatic |
| Policy requirement | Required |
| Build expiration | Immediately when dev is updated |
| Display name | Required - Application quality checks |

The pipeline must fail for formatting, code/CSS lint, typechecking, unit tests, production build, browser/accessibility checks or security-policy failures. Publish diagnostics even on failure. Do not use continue-on-error to convert required failures to passing status. Use the same scripts locally and in CI. Azure Repos Git PR validation is configured here, not via a YAML `pr:` trigger.

## 4. Configure review and merge policies

On the branch policy page, configure both branches as follows. Reviewer counts and squash on dev are recommended defaults; confirm staffing and organizational rules.

| Policy | dev | main |
| --- | --- | --- |
| Minimum number of reviewers | On, 1 | On, 2 (or approved independent-review minimum) |
| Requestor may approve own changes | Off | Off |
| Allow completion despite reject/wait votes | Off | Off |
| Prohibit most recent pusher from approving | Recommended on if staffing permits | Recommended on if staffing permits |
| New changes pushed | Reset all approval votes, preserve reject/wait | Same |
| Check for comment resolution | Required | Required |
| Limit merge types | Squash only recommended | Basic merge (no fast-forward) only |
| Check for linked work items | Optional unless organizational policy requires | Optional unless organizational policy requires |

For sensitive files (pipeline YAML, deployment scripts, AGENTS.md, quality configuration and lockfile), configure automatically included required maintainer reviewers with appropriate path filters where practical. Ensure maintainers can actually review changes. Protect pipeline definitions and shared enforcement templates from unauthorized changes; a successful build alone does not prove that its checks were not weakened.

## 5. Configure main build validation and promotion gate

Repeat Section 3 for `main` with expiration immediately when main is updated. Select the CI definition, not the release pipeline. Also require the implemented promotion gate: if a separate validation pipeline, add another automatic Required build policy with no path filter and immediate expiration; if in CI, confirm the main-target job is mandatory and fails closed. If an external PR status integration is chosen instead, register the publisher first and configure its status as Required, restricted to the authorized identity, reset on source changes, and applicable to every main PR. Do not enable production promotion until the selected gate is implemented and tested.

The custom gate must check the PR targets main and originates from this repository's dev branch, the proposed merge tree equals the exact source dev commit tree, and a retained fully successful trusted dev CI artifact exists for that commit. Verify artifact provenance/integrity. A missing artifact or failed gate blocks completion. Native merge-type and build policies alone do not restrict PR source branches to dev or guarantee artifact identity. CI on a main PR may run a temporary validation build, but that output must never be promoted. The release pipeline independently rechecks provenance after merge and deploys the original dev ZIP by explicit build/run ID and checksum.

## 6. Restrict bypass permissions

From **Repos > Branches > ... > Branch security** for each protected branch (or the equivalent repository security view), inspect effective permissions for contributor groups, service identities and other normal users. Remove inherited bypass grants or explicitly deny where appropriate after reviewing group membership and avoiding accidental lockouts.

- Bypass policies when completing pull requests: not allowed for ordinary contributors and build identities.
- Bypass policies when pushing: not allowed for ordinary contributors and build identities.
- Force push (rewrite history, delete branches and tags): not allowed for ordinary contributors.
- Edit policies and Manage permissions: limited to authorized maintainers/administrators.
- Retain normal Contribute permissions needed for authorized PR completion; don't indiscriminately deny Contribute on protected branches. Required branch policies block direct pushes for users without bypass.

Any emergency exception must be authorized, time-limited, audited, and reconciled. Protect release pipeline permissions, environment checks and service connections separately. Do not grant access to all pipelines by default.

## 7. Verify in a safe environment

Use an isolated test repository/environment or an approved test with production deployment disabled. Never merge deliberate broken code into protected branches merely to test enforcement.

- [ ] A feature-to-dev PR automatically queues CI; a deliberately failing formatting/test change prevents completion.
- [ ] Correcting the change queues fresh validation; passing build and independent review permit completion.
- [ ] New source commits reset approvals and trigger validation; target updates expire prior validation.
- [ ] A direct push or force push by an ordinary contributor is rejected.
- [ ] A successful post-merge dev run publishes the ZIP and manifest, including source commit, tree, run ID and checksum; PR runs publish no release-eligible package.
- [ ] A feature-to-main PR, missing dev artifact, mismatched tree or invalid checksum fails the custom gate.
- [ ] A legitimate dev-to-main PR allows only basic merge, after checks and reviews; do not delete dev on completion.
- [ ] With a newer dev build available, release selection still identifies the exact merged dev revision; no rebuild occurs in release.
- [ ] Test staging smoke-check failure prevents swap; test locking, superseded release rejection and rollback in non-production before enabling live releases.

Record the actual pipeline IDs, policy settings, test results and administrator/maintainer responsible. Review these settings when pipelines or branches change. The guide is not evidence that the settings have been applied.

## References

- Microsoft Learn: [Set and manage branch policies](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies)
- Microsoft Learn: [Build Azure Repos Git repositories](https://learn.microsoft.com/en-us/azure/devops/pipelines/repos/azure-repos-git)
- Microsoft Learn: [Set Git branch security and permissions](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-permissions)
