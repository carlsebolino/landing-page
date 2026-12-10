# Azure DevOps setup

This page maps the repository files to the administrator procedure in
[`AZURE_DEVOPS_BRANCH_SETUP.md`](../AZURE_DEVOPS_BRANCH_SETUP.md). YAML does not create branch
policies, environments, App Service resources, service connections, retention leases, or access
controls.

## Values administrators must supply

Create a Library variable group named `frontend-starter-release`. Add these non-secret variables and
authorize the group only for **Frontend Starter - Release**:

| Variable                     | Value                                                |
| ---------------------------- | ---------------------------------------------------- |
| `azureServiceConnection`     | Exact workload-identity service connection name      |
| `releaseEnvironment`         | Protected Azure DevOps environment name              |
| `resourceGroupName`          | Actual Web App resource group                        |
| `appServiceName`             | Actual Windows App Service name                      |
| `stagingSmokeUrlOverride`    | Empty, or an approved custom staging HTTPS origin    |
| `productionSmokeUrlOverride` | Empty, or an approved custom production HTTPS origin |

In Azure DevOps, open **Pipelines > Library > + Variable group**, create the group, add the values,
save it, and use **Pipeline permissions** to authorize only the release definition. Do not enable
authorization for all pipelines or queue-time overrides. If the organization requires another group
name, change the single `group:` reference in `azure-pipelines-release.yml` through maintainer
review. Keep these project records outside the group: CI and release pipeline IDs, approved artifact
retention window, production access policy, and results of the safe acceptance test.

### CI registration and artifact selection

Register one CI pipeline using `azure-pipelines-ci.yml` in this Azure Repos repository and project.
The release resolves its definition ID automatically through the Azure DevOps Build Definitions API
using the repository and YAML path. You can remove any existing `trustedCiDefinitionId` variable
from the release group. The release stops if the lookup fails or returns multiple matches.

The definition identifies the CI pipeline. The release separately selects a successful `dev` run for
the exact promoted commit and verifies its ZIP against the manifest and checksum. It deploys that
ZIP to `staging`, then swaps the smoke-tested slot into production.

There are no required staging or production URL values. After authenticating with the configured
service connection, the release queries Azure for the production Web App and `staging` slot
`defaultHostName` values and uses their HTTPS origins for smoke checks. Leave both override
variables empty unless an approved custom-domain configuration makes the default hostnames unusable.
The connection and target identifiers remain explicit in the restricted group because they define
the trust boundary and resource to deploy; selecting them by discovery would require broader
permissions and could target the wrong pipeline or application.

## Pipeline registration and permissions

1. Register `azure-pipelines-ci.yml` as **Frontend Starter - CI** and `azure-pipelines-release.yml`
   as **Frontend Starter - Release**.
2. Authorize no deployment service connection for CI. Grant the release definition explicit use of a
   least-privilege Azure Resource Manager workload-identity-federation connection limited to the
   target app and slots. The release needs to read both slots' configuration, deploy to staging, and
   swap the two slots. Keep service connection access restricted to this definition and configure a
   branch-control check requiring protected `refs/heads/main`.
3. Allow the project build service to read the CI definition, builds, artifacts, and the repository.
   Enable the job access token only for the metadata calls used by validation/release scripts; do
   not make it a secret variable or echo it.
4. Create and protect the named Azure environment and configure its exclusive lock. Restrict
   pipeline access to authorized deployment and recovery paths. The pipeline checks the live `main`
   ref and newer release runs after acquiring the lock and before swapping.
5. Add any required independent approval/business-hours/Azure Monitor checks to the environment.
   Keep release and rollback under the same environment lock.
6. If the app requires an authentication header, authorize a separate protected variable group or
   Key Vault-backed group for the release definition only. Reference it under
   `stages.Deploy.variables` with `- group: <approved-group>`. The deploy steps map
   `SMOKE_AUTH_HEADER_NAME` and secret `SMOKE_AUTH_HEADER_VALUE` into the smoke-test process; never
   grant them to CI/PR jobs.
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
- Ensure Azure reports distinct production and staging default hostnames. The pipeline discovers
  their HTTPS origins automatically. The probes use root URLs and reject redirects, so each endpoint
  must return site content directly to the agent. If approved custom-domain-only access prevents
  this, configure the two optional smoke URL overrides as distinct HTTPS origins.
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
negative case in `AZURE_DEVOPS_BRANCH_SETUP.md`, plus missing or duplicate CI registration,
malformed manifest, changed ZIP after manifest, wrong repository/definition/run, unavailable version
marker, asset failure, newer queued release after lock, production check failure with verified old
content in staging, and production failure when no known-good rollback identity exists. Record
actual IDs, logs, reviewers, and results. No such server-side configuration or acceptance test has
been performed by this repository implementation alone.

Microsoft references for setup are
[variable groups](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups?view=azure-devops),
[the Build Definitions API](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/definitions/list?view=azure-devops-rest-7.1),
[environment and service-connection checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals?view=azure-devops),
[App Service settings](https://learn.microsoft.com/en-us/azure/app-service/reference-app-settings),
and the
[Azure Repos PR query API](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-query/get?view=azure-devops-rest-7.1).
