# Azure Pipelines from PR to production

Use the [basic deployment plan](https://chatgpt.com/space/page_cad9cf76c3188191ba0561298f3d4639)
for the first sandbox rollout. This repository supplies four definitions for
Azure DevOps Services. All jobs use hosted Ubuntu 24.04 and Python steps use
CPython 3.12. An administrator must verify the actual repository and settings.

| Pipeline | YAML | Trigger | Expected result |
| --- | --- | --- | --- |
| TTK PR checks | [pr.yml](../../pipelines/pr.yml) | Required branch policy on both targets | Eight [checks](../development/quality-checks.md), sanitized test results and summary. Only main also checks source and staging. |
| TTK Dev build | [dev.yml](../../pipelines/dev.yml) | Individual CI on protected dev | Verify completed squash PR, run checks, build and test one Linux ZIP. Publish `dev-candidate`. |
| TTK Staging | [staging.yml](../../pipelines/staging.yml) | Manual on dev with numeric `devRun` | Check that exact run, deploy to staging, publish `staging-smoke`. |
| TTK Main promotion | [main.yml](../../pipelines/main.yml) | Individual CI on protected main | Check the completed PR and staging again, retest the same ZIP, publish `main-validation` and wait for external approvals before swapping. |

## Who can run and approve

[Branch rules](branch-policies.md) require a maintainer on every PR.
Contributor access permits viewing runs and manually queuing only **TTK Staging**
after its resources are protected. Keep the existing explicit deployment
approvals on staging, production and the production connection. The PR vote
grants no deployment or administration rights. See the
[access review](../features/pipeline-access.md).

## Register the four definitions

1. In an authorized sandbox, compare the Azure Repos branch tips, YAML and
   scripts with the reviewed revision. Record IDs, permissions, checks and
   existing variables before changing settings. Keep deployment disabled.
2. Under **Pipelines → New pipeline → Azure Repos Git → Existing Azure Pipelines
   YAML file**, select each path above and save without running. Reuse existing
   definitions and record numeric IDs. The other YAML files are templates.
3. Under **Pipelines → Library**, create the following [variable groups](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups?view=azure-devops).
   Use verified values with no surrounding quotes. Add only the listed definitions
   under Pipeline permissions. Turn off Open access and restrict edits to owners.

| Group | Keys | Authorized definitions |
| --- | --- | --- |
| `TTK-Shared` | `VALIDATOR_ORGANIZATION` (slug), `VALIDATOR_PROJECT_ID` and `VALIDATOR_REPOSITORY_ID` (GUIDs), `TTK_MAINTAINERS_ID` (group GUID), `DEV_DEFINITION_ID`, `STAGING_DEFINITION_ID` and `EVIDENCE_TTL_SECONDS` (positive integers) | All four |
| `TTK-Staging` | `STAGING_ENVIRONMENT_ID` plus the four slot settings below | TTK Staging only |
| `TTK-Production` | `PRODUCTION_ENVIRONMENT_ID`, `PROMOTION_DEFINITION_ID` plus the same four slot settings | TTK Main promotion only |

The four slot settings are `APP_RESOURCE_GROUP`, `APP_SERVICE_NAME`,
`STAGING_HOST` and `PRODUCTION_HOST`. Use bare DNS names. Both jobs probe
both hosts. Keep values identical across the two restricted groups. The
pair digest detects drift. Set the evidence lifetime long enough for review
and approval. It starts at dev assembly. Keep all group values non-secret.
Under **Project settings → Service connections**, verify that TTK Staging
can use the Azure Resource Manager connection `InsightsEngineAzureServiceConnection`.
Keep `thread-production` separate for TTK Main promotion. Verify the
[scope of both identities](slot-preparation.md#separate-the-four-principals).

If **Run pipeline** reports `TaskVariableRestrictions` at
`target.settableVariables`, check which branch supplied [staging.yml](../../pipelines/staging.yml).
The manual form may load the pipeline's default branch before you select
`dev`. Open the editor on `dev` and verify the YAML revision and the
`devRun` field before queuing a deployment. A form loading failure occurs
before the artifact download.

Staging keeps `commands: restricted` and omits `settableVariables` on the
Azure CLI task to avoid the observed deserialization failure. This removes
the agent's per-task variable deny rule. Keep login output hidden and filter
both streams from the release script. Allow only numeric probe confirmations
and bounded [release diagnostics](../features/release-diagnostics.md) with a
restricted character set. The shell fails the task if either command fails.
Preserve the environment approval and shared lock.
The PR, Dev Build and Main tasks retain their own variable restrictions.

Remove duplicate definition values in the sandbox, disable variable overrides
and keep run IDs, commits and digests out of group state. `devRun` is a typed
parameter. `DEV_RUN` is local to each job. Confirm ordinary contributors cannot
edit definitions, resource checks or group values. Review [job token permissions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/access-tokens?view=azure-devops)
for repository, PR, policy and build reads, including artifact downloads. Grant
no PR access to either deployment group, environment or connection. Scripts
receive the PR job token only in the main metadata step. No tokens belong in logs.

## Follow the evidence

[The evidence template](../../pipelines/evidence.yml) downloads the most recent
successful staging report for dev. The [download task](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/download-pipeline-artifact-v2?view=azure-pipelines#output-variables)
returns the producing run ID as `smoke.BuildNumber`. [Release verification](../../scripts/release.py)
checks it against the report and confirms the project, repo, definition, branch,
source commit, trigger and success of both runs via Azure DevOps. Only then does
[download.yml](../../pipelines/download.yml) fetch the exact dev candidate.
A mismatched report blocks the run. Never search backwards for a passing report.

[publish.yml](../../pipelines/publish.yml) requires staging, validation and
swap reports after success. On failure its Bash step checks for available
evidence and sets a fixed output flag. With no report it skips the upload.
The original failed task still blocks promotion.

Retain candidate, smoke, main validation and swap outcome artifacts with their
producing runs through the recovery window. Follow the [release runbook](release-runbook.md)
for approval, lock setup, smoke checks, failures and recovery.
