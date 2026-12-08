# Azure DevOps setup

This page maps the repository files to the administrator procedure in
[`AZURE_DEVOPS_BRANCH_SETUP.md`](../AZURE_DEVOPS_BRANCH_SETUP.md). YAML does not create branch
policies, environments, App Service resources, service connections, retention leases, or access
controls.

## Values administrators must supply

Record approved values here through a reviewed change before enabling release:

| Setting                   | Current value                                            |
| ------------------------- | -------------------------------------------------------- |
| CI pipeline ID            | `REPLACE_WITH_CI_PIPELINE_ID`                            |
| Release pipeline ID       | `REPLACE_WITH_RELEASE_PIPELINE_ID`                       |
| Azure service connection  | `REPLACE_WITH_WIF_SERVICE_CONNECTION`                    |
| Azure environment         | `application-portal-production` (configured environment) |
| Resource group            | `REPLACE_WITH_RESOURCE_GROUP`                            |
| Windows App Service       | `REPLACE_WITH_APP_SERVICE_NAME`                          |
| Staging slot/URL          | `staging` / `REPLACE_WITH_STAGING_HOSTNAME`              |
| Production URL            | `REPLACE_WITH_PRODUCTION_HOSTNAME`                       |
| Artifact retention window | `REPLACE_WITH_APPROVED_RETENTION`                        |
| Production access policy  | `REPLACE_WITH_APPROVED_ENTRA_OR_PUBLIC_POLICY`           |

Set `trustedCiDefinitionId` in `azure-pipelines-release.yml` to the registered CI definition ID. The
main PR validation job uses its own definition ID. Replace the remaining release placeholders
through maintainer review before authorizing the pipeline.

## Pipeline registration and permissions

1. Register `azure-pipelines-ci.yml` as **Frontend Starter - CI** and `azure-pipelines-release.yml`
   as **Frontend Starter - Release**.
2. Authorize no deployment service connection for CI. Grant the release definition explicit use of a
   least-privilege Azure Resource Manager workload-identity-federation connection limited to the
   target app and slots. The release needs to read both slots' configuration, deploy to staging, and
   swap the two slots. Keep service connection access restricted to this definition and configure a
   branch-control check requiring protected `refs/heads/main`.
3. Allow the project build service to read builds/artifacts and the repository. Enable the job
   access token only for the metadata calls used by validation/release scripts; do not make it a
   secret variable or echo it.
4. Create and protect the named Azure environment and configure its exclusive lock. Restrict
   pipeline access to authorized deployment and recovery paths. The pipeline checks the live `main`
   ref and newer release runs after acquiring the lock and before swapping.
5. Add any required independent approval/business-hours/Azure Monitor checks to the environment.
   Keep release and rollback under the same environment lock.
6. If the app requires an authentication header, authorize a protected variable group or Key
   Vault-backed group for the release definition only. Reference it under `stages.Deploy.variables`
   with `- group: <approved-group>`. The deploy steps map `SMOKE_AUTH_HEADER_NAME` and secret
   `SMOKE_AUTH_HEADER_VALUE` into the smoke-test process.
7. Restrict manual release queue permissions and queue-time variable overrides. Configure
   release-failure notifications and a way for the release owner to suspend promotions after an
   incident. Retain the dev run for every deployed package and each approved rollback package for
   the documented retention window, using Azure retention leases or the run's retention controls.

## Branch policies

Apply the complete settings and negative-test checklist in the root administrator guide. At minimum:

- Both `dev` and `main`: automatic Required **Frontend Starter - CI** build validation, blank path
  filter, immediate expiration on target changes, independent review, reset approvals after source
  changes, required comment resolution, and no ordinary-user/service-identity bypass.
- `dev`: short-lived branches only; squash is the recommended merge type.
- `main`: source must be `dev`; basic/no-fast-forward merge only; do not delete `dev`. The CI
  promotion job verifies same-repository provenance, the proposed merge and its tree, an eligible
  successful dev run, and the artifact manifest and checksum. Its checkout runs separately from the
  application build. Keep the full CI definition required so a failed promotion job blocks the PR.
- Protect pipeline YAML, scripts, lockfile, quality configuration, `AGENTS.md`, and governance
  documents with required maintainer review.

Azure Repos PR validation comes from branch policy, not `pr:` YAML triggers. Do not select the
release pipeline as a PR build policy.

## App Service prerequisites

- Reuse an approved Windows Standard-or-higher App Service plan with suitable capacity, or start on
  Windows Standard S1 with one instance. Production and `staging` share the plan.
- On both slots, require HTTPS, set `SCM_DO_BUILD_DURING_DEPLOYMENT=false`, disable auto-swap, and
  leave `WEBSITE_RUN_FROM_PACKAGE` and `WEBSITE_RUN_FROM_ZIP` unset. Release checks the build, swap,
  and package mode settings before the `AzureWebApp@1` ZIP extraction step. See the
  [App Service administrator guide](../AZURE_APP_SERVICE_SETUP.md).
- Configure distinct HTTPS origins for staging and production. The probes use root URLs and reject
  redirects, so each endpoint must return site content directly to the agent.
- The release YAML defaults to a Microsoft-hosted Ubuntu agent. For private endpoints or restrictive
  allowlists, configure the protected `Deploy` stage to use an approved network-connected Linux pool
  with Bash, PowerShell and Azure CLI. Verify DNS and access to both app URLs, staging SCM, Azure
  DevOps artifacts and APIs, and Azure Resource Manager.
- Consistent App Service Authentication, networking, custom domains, TLS, and slot settings. Decide
  which settings are sticky before testing swaps.
- `web.config` permitted and static content served from package root. Verify security headers and
  `version.json` through the same authenticated/network path used by smoke checks.
- Health/warm-up behavior that returns the expected site page, not a generic 200, sign-in
  interstitial, or stale cached response.

## Safe acceptance test

Use a non-production project/app with deployment disabled or isolated. Execute every positive and
negative case in `AZURE_DEVOPS_BRANCH_SETUP.md`, plus: malformed manifest, changed ZIP after
manifest, wrong repository/definition/run, unavailable version marker, asset failure, newer queued
release after lock, production check failure with verified old content in staging, and production
failure when no known-good rollback identity exists. Record actual IDs, logs, reviewers, and
results. No such server-side configuration or acceptance test has been performed by this repository
implementation alone.

Microsoft references for setup are
[environment and service-connection checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals?view=azure-devops),
[App Service settings](https://learn.microsoft.com/en-us/azure/app-service/reference-app-settings),
and the
[Azure Repos PR query API](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-query/get?view=azure-devops-rest-7.1).
