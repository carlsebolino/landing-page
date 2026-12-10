# Azure App Service setup — Enterprise Frontend Starter

Administrator runbook for the static Vite/TypeScript starter. Use alongside
`AZURE_DEVOPS_BRANCH_SETUP.md`, `IMPLEMENTATION_PROMPT.md` and `AGENTS.md`. No Azure resources have
been created by this guide. Obtain the organization's approval before incurring costs, modifying
existing resources or enabling releases.

## 1. Select the practical plan

First ask the Azure administrator whether an existing Windows App Service plan in an approved region
has spare capacity, permits shared workloads and supports deployment slots. Reuse that plan if
approved; otherwise create a dedicated **Windows Standard S1 plan, one instance initially**. S1 is
the entry-level Standard SKU (1 vCPU, 1.75 GB RAM, 50 GB plan storage); verify availability and
pricing in the subscription and region. Basic B1 is sufficient for static compute but cannot meet
the slot-swap requirement. Free/Shared are not suitable for production. Do not provision Premium or
an App Service Environment without a specific requirement. If S1 is unavailable or a different
eligible SKU is more economical, compare actual prices and obtain approval before selecting the
alternative.

Production and staging use the same plan and instances; slots do not incur a separate App Service
compute charge, but consume shared resources. A second plan or separate dev Web App is not required
for this workflow. Reusing a plan may have no incremental compute cost if it does not require
scaling. A new plan is billed while provisioned, even when its apps are stopped. Include any egress,
monitoring, networking, DNS and other charges in the estimate. Use
[Azure Pricing Calculator](https://azure.microsoft.com/en-us/pricing/calculator/) with Windows,
approved region, Standard S1, one instance and approximately 730 hours/month; compare existing-plan
marginal cost and available alternatives. Do not treat public list pricing as the organization's
invoice. Set a budget and alerts per organizational practice; a budget alert is not a spending cap.

One instance is a cost-conscious baseline, not a high-availability design. Confirm business
availability needs; if the application becomes critical, evaluate multiple instances, health checks,
and a zone-redundant eligible SKU if required. Observe plan CPU/memory and app latency/5xx before
scaling. Do not reduce the tier below slot support. All apps on a shared plan are affected by plan
scaling decisions.

## 2. Prerequisites and resource names

Confirm subscription, resource group, data residency/region, approved network access, Entra tenant,
access policy, budget, and permissions to create or reuse resources. Obtain the deployment identity
and authorized smoke-test approach before enabling releases. The examples below are placeholders; do
not assume these names are available.

| Resource                        | Example / decision                                               |
| ------------------------------- | ---------------------------------------------------------------- |
| Subscription                    | Organization-approved subscription                               |
| Resource group                  | `rg-frontend-starter` (or approved existing group)               |
| Region                          | Organization-approved region; Southeast Asia only if appropriate |
| App Service plan                | `asp-frontend-starter` or existing eligible Windows plan         |
| Web App name                    | `app-frontend-starter-<unique-suffix>`                           |
| Slot                            | `staging` (production is the default slot)                       |
| Azure DevOps service connection | `sc-frontend-starter`                                            |
| Azure DevOps environment        | `application-portal-production`                                  |

Review the actual hostnames displayed in Azure Overview for production and staging; newer default
domains may include a generated suffix. The release pipeline queries each resource's
`defaultHostName` through Azure Resource Manager, so administrators do not copy, construct, or keep
those URLs synchronized in YAML. Use actual Azure resource names for deployment commands and
pipeline variables. Tag resources with owner, application, environment and cost center as required.

## 3. Create the Web App in Azure Portal

1. Sign in to [Azure Portal](https://portal.azure.com/) and select the correct
   subscription/directory. Search for **App Services > Create > Web App**.
2. On **Basics**, choose the approved subscription and resource group, then a globally available Web
   App name. Select **Publish: Code**, **Operating System: Windows**, and a supported **.NET
   runtime** offered by the portal for Windows (for example the supported .NET LTS option available
   in the subscription). No C# project or .NET application is required: IIS serves the built static
   files. Do not add a Node production process or Linux startup command.
3. Select the approved region and an existing suitable Windows plan, or create a new Windows plan
   with **Standard S1**, one instance. Confirm the actual SKU in the pricing selector; portal
   recommendations and menu labels can differ. Do not accept a larger default SKU without review.
4. On networking, follow approved access policy. Do not expose internal application content to
   anonymous public users. If public network access is enabled for initial configuration, apply
   access restrictions before publishing sensitive data. Private access requires planning for
   deployment agent connectivity (Section 6).
5. On deployment, leave built-in continuous deployment / Deployment Center integration disabled;
   Azure DevOps is the single release orchestrator. Select monitoring options according to policy;
   Application Insights is not required for static serving, and log ingestion may incur charges. Add
   approved tags.
6. Review the SKU, expected cost, region, and access policy. Select **Review + create > Create**
   only when authorized. Open the resource and verify its actual hostname, plan and resource ID.
   Check **Scale up** and **Scale out** (or the plan's equivalent menus) to confirm SKU and instance
   count; don't change an existing shared plan without owner approval.

## 4. Create and configure staging

1. Open the Web App > **Deployment > Deployment slots > Add Slot**.
2. Name it `staging`. Clone production configuration if appropriate, then independently review all
   settings (cloning does not copy everything, including private endpoints). Verify that Azure
   reports a separate staging default hostname; the release pipeline discovers it automatically.
3. Keep staging at 0% automatic traffic routing; this does not restrict direct access to the staging
   URL. Configure access restrictions/authentication separately. Disable auto swap; only the release
   pipeline may explicitly swap after successful smoke tests.
4. Do not create a separate production slot: the root Web App is production. Do not deploy on every
   dev commit; the dev pipeline builds and publishes only. The main release pipeline deploys the
   exact selected dev artifact into staging.

## 5. Configure both production and staging

Open each resource separately (slot settings are not automatically identical). Under **Settings >
Configuration / Configuration (preview)** and **Environment variables** or equivalent menus, review
these settings:

| Setting                           | Initial value / action                                                                                                                                                     |
| --------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| HTTPS Only                        | On                                                                                                                                                                         |
| Minimum inbound TLS               | 1.2 or higher per organizational policy; review SCM TLS too                                                                                                                |
| Always On                         | On (keep both slots ready)                                                                                                                                                 |
| Default documents                 | Ensure `index.html` exists in the list; prioritize it over sample defaults if present                                                                                      |
| Startup command / runtime process | Not needed for Windows/IIS static hosting                                                                                                                                  |
| Remote debugging                  | Off                                                                                                                                                                        |
| FTP/FTPS publishing               | Disabled unless approved need                                                                                                                                              |
| SCM basic authentication          | Disabled where the selected deployment method supports Entra authentication; prefer Entra-authenticated deployment, do not enable basic auth as an undocumented workaround |
| `SCM_DO_BUILD_DURING_DEPLOYMENT`  | `false` on both slots                                                                                                                                                      |
| ZIP package settings              | Leave `WEBSITE_RUN_FROM_PACKAGE` and `WEBSITE_RUN_FROM_ZIP` unset on both slots for ZIP extraction                                                                         |
| Auto swap                         | Disabled                                                                                                                                                                   |
| Slot routing                      | 0% to staging                                                                                                                                                              |
| Health check                      | Optional on initial one-instance baseline; use a verified static health path such as `/index.html` or a dedicated non-sensitive static file when needed                    |

Use **Deployment slot setting** (sticky) for intentional environment-specific values that must stay
with the slot. Review the official swap behavior for non-swappable settings including access
restrictions, custom domains and identity configuration; never assume a clone or swap secures the
target. Keep authentication behavior compatible across slots and test warm-up with the actual access
policy. Configure `WEBSITE_SWAP_WARMUP_PING_PATH` and `WEBSITE_SWAP_WARMUP_PING_STATUSES` only if
the chosen path and expected status are reachable under the access policy (e.g., `/index.html` and
`200` when reachable); do not weaken authentication or accept arbitrary status codes to make a swap
pass. Platform warm-up is not a replacement for pipeline smoke tests.

Keep the default Vite root base path (`/`) unless the app is intentionally mounted under a subpath.
If necessary, include a minimal IIS `web.config` in `public/` so Vite copies it to `dist/`. Only
configure default documents, content types, security headers or caching that are actually required.
Do not add catch-all SPA rewrites for a single static page without client-side routes; missing
assets should return errors rather than HTML. Ensure HTML/version marker caching cannot mask a new
release; fingerprinted assets can be cached longer. Verify on staging. No Node modules, Python, .NET
application or custom HTTP server are needed at runtime.

## 6. Authentication and network access

Decide access policy with the application owner. For an internal site, prefer App Service
Authentication with the organization's Microsoft Entra ID tenant (Web App or slot > **Settings >
Authentication > Add identity provider > Microsoft**). Require authentication, select the approved
tenant and authorized audience/users/groups as appropriate, and verify actual access enforcement.
Authentication alone does not restrict access to a particular employee group; configure tenant/app
assignments or other approved authorization controls if needed. Configure production and staging
separately, including correct identity registration and redirect URIs. Any future protected business
functionality must enforce its own approved authorization requirements. Do not place secrets in the
frontend bundle.

For private endpoints or IP restrictions, work with the networking team. Configure each slot
separately and ensure the authorized Azure DevOps agent can reach both app and SCM/Kudu deployment
endpoints, including DNS. Use an approved network-connected agent if Microsoft-hosted agents cannot
reach the endpoints. A service connection provides Azure permissions, not network connectivity or
automatic authorization to browse the site. Configure a separate authorized smoke-test identity/flow
if authentication requires it. Validate the returned page, version marker and assets, not merely a
login page or redirect. Do not open the site to the internet or relax auth to make the pipeline
pass.

## 7. Azure DevOps service connection and environment

1. In Azure DevOps, open **Project settings > Service connections > New service connection > Azure
   Resource Manager**. Use workload identity federation (automatic app registration or an
   administrator-provided identity) rather than stored credentials. Use approved least-privilege
   Azure RBAC scope for deployment to the app/slot and slot swap. The automatic setup may initially
   grant resource-group permissions; review and narrow it to the required app/slot scope when
   practical, and verify required deployment operations. An administrator may need to create the
   identity/role assignment. Do not grant subscription-wide Owner or unrestricted Contributor just
   to resolve an error.
2. Name it `sc-frontend-starter` or use the actual approved name. Do not grant access to all
   pipelines. Authorize only the release definition and verify the identity can deploy and swap in a
   safe test environment. CI/PR validation does not need this connection. Prefer deployment through
   Azure CLI/ARM with Entra authentication if the selected task requires unsupported publishing
   credentials. Validate the task/version and basic-auth-disabled compatibility before production
   activation.
3. In **Pipelines > Environments > New environment**, create `application-portal-production` (an
   empty logical environment is enough for deployment history/checks; App Service is targeted by
   deployment steps). Under **Approvals and checks**, configure branch control for protected
   `refs/heads/main` (include protected `refs/heads/dev` if a linked CI pipeline resource requires
   it; the release's own branch guard must still require main), and an exclusive lock. Restrict
   environment/pipeline permissions. Use `lockBehavior: sequential` or an approved safe latest-only
   strategy with stale-release guards. Keep staging deployment, checks, swap, production checks and
   rollback within the same locked stage/transaction; a lock on separate independent stages alone is
   insufficient.
4. Configure a manual approval if policy requires it. Otherwise permit automatic release after
   protected main merge and successful gates. Keep all production deployment paths, including manual
   rollback, coordinated with the same lock or a documented maintenance freeze; an out-of-band
   portal operation does not automatically acquire the pipeline lock.
5. Create the restricted `frontend-starter-release` Library variable group and authorize it only for
   the release pipeline. Store these non-secret values there:

| Variable                     | Value                                                  |
| ---------------------------- | ------------------------------------------------------ |
| `azureServiceConnection`     | Actual service connection name                         |
| `resourceGroupName`          | Actual Web App resource group                          |
| `appServiceName`             | Actual Web App name                                    |
| `releaseEnvironment`         | Actual protected environment name                      |
| `stagingSmokeUrlOverride`    | Optional approved custom HTTPS origin; otherwise empty |
| `productionSmokeUrlOverride` | Optional approved custom HTTPS origin; otherwise empty |

Do not grant the group to all pipelines or allow queue-time overrides. Follow
`docs/azure-devops-setup.md` for the Library steps and CI pipeline registration. The release finds
the registered CI definition automatically using its repository and YAML path. Configure artifact
retention, branch protection and the main provenance gate using `AZURE_DEVOPS_BRANCH_SETUP.md`. Do
not turn on release credentials/triggers before those controls are ready.

The service connection, resource group, Web App, and environment specify the deployment target and
its permissions. Keeping them in the restricted group avoids repository-specific values in YAML
without broad discovery permissions. In contrast, the release obtains the two default HTTPS origins
from the selected App Service and `staging` slot after it authenticates. Leave both override
variables empty for the normal setup. Use overrides only when policy requires smoke checks through
approved custom domains; each override must be an HTTPS origin with no path or query string, and the
two origins must be distinct.

## 8. Build and deploy (how the pipeline works)

Developer checks: `npm ci`, `npm run check`, `npm run build`, `npm run preview` (verify actual
project scripts). Preview the output at the HTTP URL Vite prints, not by double-clicking the HTML.
CI packages the contents of `dist/` into `app.zip` with `index.html` at the archive root. Include
assets, deployed version marker and `web.config` if required. The pipeline publishes the ZIP and
separate provenance manifest; do not package source, dependencies or a containing `dist/` folder.
The manifest and SHA-256 identify the artifact; a checksum alone is not a signature.

Release verifies the successful dev artifact by commit, tree, run ID, and ZIP digest. Under the
environment lock, it resolves the production and staging default hostnames from Azure, checks that
remote build and auto-swap are disabled on both slots, and confirms that both slots use ZIP
extraction. `AzureWebApp@1` deploys the unchanged ZIP to `staging`. Smoke checks validate the HTML,
referenced assets, and version. `AzureAppServiceManage@0` explicitly swaps into production after
staging and staleness checks pass. Verify the complete transaction, including hostname resolution,
identity, and rollback, in a non-production environment before authorizing releases.

## 9. Commissioning and rollback checklist

- [ ] Plan SKU, region, cost, ownership, capacity and security policy approved.
- [ ] Production and staging exist on the same plan; Azure reports distinct, reachable default
      hostnames; no automatic swap or independent deployment integration.
- [ ] HTTPS, TLS, access controls, default document, build settings and publishing authentication
      verified on both slots.
- [ ] Authorized release agent can reach both application and SCM endpoints; CI/PR jobs lack
      deployment access.
- [ ] Branch policies, artifact retention, provenance checks and deployment lock configured and
      negative tests passed.
- [ ] In a safe environment, staging shows the correct expected version and all assets load; an
      intentionally failed staging check prevents swap.
- [ ] Confirm successful swap, expected production version and that the previous production version
      remains in staging; test rollback and stale release rejection outside live production.
- [ ] Set Azure Monitor alerts for availability/5xx, response time and plan CPU/memory as
      appropriate. Review actual utilization and cost after representative usage. Enable health
      check and additional instances when justified by reliability requirements.
- [ ] Obtain production activation approval. First deployment may have only the default placeholder
      site as the prior version; record that there is no previous known-good app yet. Do not claim a
      successful app rollback until a prior validated package exists.

Rollback: halt subsequent releases; verify actual slot versions, and swap back only if staging still
contains the previous known-good release. Otherwise promote its retained verified ZIP via staging,
then validate and swap. Never blindly repeat a swap after a timeout or deploy directly to production
as a shortcut. Record actual result, evidence and incident owner. Keep old artifacts available for
the approved retention window.

## 10. Troubleshooting

| Symptom                                   | Check                                                                                                     |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| Default Azure page / 404                  | ZIP root, correct target slot, default document, deployed files                                           |
| HTML loads without styling                | Browser Network tab for `/assets/` responses; confirm correct base path and complete ZIP                  |
| JS/CSS returns HTML or incorrect MIME     | IIS rewrite/MIME configuration; don't hide missing assets with an HTML fallback                           |
| Deployment 401/403                        | Service connection RBAC, SCM auth mode, network restrictions and DNS; do not bypass security              |
| Smoke test returns sign-in page           | Configure authorized app-access test identity; ARM permissions are not user authorization                 |
| Swap unavailable                          | Plan supports slots; slot exists; operator has required privileges                                        |
| Swap fails or times out                   | Inspect slot status/version, warm-up settings, authentication, resource pressure and logs before retrying |
| Slow page or high shared-plan utilization | Review metrics across all apps and slots, optimize or scale with plan owner's approval                    |

## Official references

- [App Service plans and shared compute](https://learn.microsoft.com/en-us/azure/app-service/overview-hosting-plans)
- [Manage App Service plans](https://learn.microsoft.com/en-us/azure/app-service/app-service-plan-manage)
- [Windows App Service pricing](https://azure.microsoft.com/en-us/pricing/details/app-service/windows/)
- [Azure Pricing Calculator](https://azure.microsoft.com/en-us/pricing/calculator/)
- [Deployment slots and swap configuration](https://learn.microsoft.com/en-us/azure/app-service/deploy-staging-slots)
- [Configure App Service](https://learn.microsoft.com/en-us/azure/app-service/configure-common)
- [ZIP deployment](https://learn.microsoft.com/en-us/azure/app-service/deploy-zip)
- [Run from package](https://learn.microsoft.com/en-us/azure/app-service/deploy-run-package)
- [Deploy with Azure Pipelines](https://learn.microsoft.com/en-us/azure/app-service/deploy-azure-pipelines)
- [Azure Resource Manager service connections](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure)
- [Approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals)
- [App Service private endpoints](https://learn.microsoft.com/en-us/azure/app-service/overview-private-endpoint)
- [App Service access restrictions](https://learn.microsoft.com/en-us/azure/app-service/overview-access-restrictions)
- [App Service authentication](https://learn.microsoft.com/en-us/azure/app-service/overview-authentication-authorization)
- [Health check](https://learn.microsoft.com/en-us/azure/app-service/monitor-instances-health-check)
