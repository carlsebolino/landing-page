# Prepare the App Service slots (8A)

**Azure status on 15 December 2026 — unverified.** Keep the release definitions
disabled. The local exercise below reads a synthetic record. The Azure
administrator needs separate authorization for a disposable sandbox. Use
synthetic data and an inert job target throughout. Never test writes against
live production.

## Confirm the internal audience

**Pending owner confirmation.** Before exposing either host, record who
may view the internal text, examples, logo, posters, four fonts and video.
Have the content and licensing owners confirm direct file access for that
audience. Flask serves files under `/static/` without a login. The Entra
label and disabled Send button provide no access control.

In an authorized sandbox, have the slot administrator test the approved
and excluded audiences on each hostname. Check the [five pages](../../README.md#explore-the-site),
stylesheet, script and direct URLs under `/static/assets/{fonts,images,video}/`.
Include a video range request. Record the audience, host, build, UTC time,
response codes and reviewer. Require the intended access restrictions on
every path, including after warm-up and swap. Stop if an excluded audience
can read content or an authorized probe reaches a login screen.

## Set up the pair

1. Record the existing configuration, effective access and recovery owner in
   protected storage. Confirm the tenant, subscription, resource group, app and
   Linux plan support [deployment slots](https://learn.microsoft.com/en-us/azure/app-service/deploy-staging-slots).
   In **Deployment slots**, create `staging` without cloning production settings.
   Keep traffic at 0% and restrict direct staging access to authorized testers
   on the VPN. Require HTTPS on both slots.
2. Verify each hostname against its own resource and TLS certificate. Pin
   `APP_RESOURCE_GROUP`, `APP_SERVICE_NAME`, `STAGING_HOST` and `PRODUCTION_HOST`
   outside the checkout and deny queue-time overrides. Store lowercase DNS
   names without schemes, paths or ports. Check `https://<STAGING_HOST>/` and
   `https://<PRODUCTION_HOST>/` and their respective `/healthz` URLs. Reject
   aliases routing both names to the same slot. Retain the previous build ID,
   archive digest and observed root response. Follow the [previous build
   check](release-runbook.md#check-the-previous-build) before any write.
3. In each slot's **Configuration** and **Environment variables**, check the
   following settings. Save and reread both slots after restart.

| Control | Required state on both slots |
| --- | --- |
| Package | Linux CPython 3.12 x64, extracted ZIP. Set `SCM_DO_BUILD_DURING_DEPLOYMENT=false`. Remove `WEBSITE_RUN_FROM_PACKAGE`, build hooks and other build overrides. |
| Startup | Use the [7A command](release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a) from the extracted root with the platform interface and port. Verify Gunicorn, the native wheel and build marker without any install. |
| Swap | No auto-swap target or external automatic promotion. Linux App Service does not support auto swap. Keep the manual approval path. |
| Jobs | Mark `WEBJOBS_STOPPED=1` and `WEBJOBS_DISABLE_SCHEDULE=1` as deployment slot settings on both slots. This app has no workers. Check external triggers, cron, startup code, queues and outbound messaging separately. |
| Data and secrets | No database, storage credentials, connection strings, seeders, migrations or production grants. Inspect app settings and any mounted files as well. |
| Authentication | Flask currently has no login. Preserve platform access restrictions. If authentication is enabled, separate registrations, audiences and callback URLs per host. Verify authorized browser access on the VPN before enabling the pipeline. Never disable authentication for a probe. |

Microsoft describes [Python deployment builds](https://learn.microsoft.com/en-us/azure/app-service/configure-language-python)
and excludes Python from [mounted ZIP execution](https://learn.microsoft.com/en-us/azure/app-service/deploy-run-package).
The prepared ZIP still needs target-image proof. Check deployment logs privately
for Oryx, pip or rebuilds. Stop for packaging review if extraction alone fails.
[WebJobs switches](https://learn.microsoft.com/en-us/azure/app-service/reference-app-settings#webjobs)
do not control other workers. Disabling scheduling alone leaves manual starts possible.

## Separate the four principals

In **Project settings → Service connections**, use dedicated Azure Resource Manager
connections with [workload identity federation](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/connect-to-azure?view=azure-devops).
Restrict pipeline permissions individually. Disable open access and protect
definition edits and service connection checks outside YAML. Grant no connection
to PRs, dev CI or main validation. Verify the principal object IDs, effective
role assignments including inherited groups, and data-plane permissions.

| Principal | Allowed access |
| --- | --- |
| `InsightsEngineAzureServiceConnection` | [Staging pipeline](../../pipelines/staging.yml) only. Deploy to the staging resource and read its deployment logs. No swap, production upload, secrets or role changes. |
| `InsightsEngineServiceConnection` | Approved production stage of [promotion](../../pipelines/main.yml) only. Swap this pair under external checks. No direct uploads or configuration changes. |
| Staging runtime | Separate [slot managed identity](https://learn.microsoft.com/en-us/azure/app-service/overview-managed-identity). No production vault, data, messaging or job permissions. |
| Production runtime | Its own managed identity. No deployment rights. No application data or job permissions needed today. |

Check required resource lookup reads separately. Do not grant Contributor to
make a failed operation work. If scopes cannot enforce this separation, stop.
Keep credentials out of YAML, artifacts, logs and review records. If services
are introduced, review this profile again before rollout. Use separate vaults,
[slot-specific references](https://learn.microsoft.com/en-us/azure/app-service/app-service-key-vault-references),
databases, storage and queues. Deny production access by identity and network.

## Verify isolation in an authorized sandbox

1. Mirror the restrictions on a disposable pair. Confirm the intended principals
   can perform their narrow operations and staging cannot upload to the target,
   swap, read target secrets or change access. Check unauthorized pipelines
   cannot select either connection. Preserve sanitized permission decisions.
2. Use an isolated target with a synthetic record and a harmless job counter.
   With a separate test identity, prove both operations succeed and reset the
   sentinels. From the staging runtime identity, attempt the same write and job
   start. Require explicit authorization denials, unchanged data, no queued
   work and no executions in the audit trail. A timeout or missing target proves
   nothing. Also check the deployment identities have no data or job access.
3. Repeat during a controlled sandbox warm-up. App Service can
   [apply target settings to source instances](https://learn.microsoft.com/en-us/azure/app-service/deploy-staging-slots#understand-what-happens-during-a-swap)
   before routing changes. Confirm the staging identity remains isolated even
   with target settings. Inspect startup side effects and repeat after restart.
   Do not rely on slot flags alone or put reusable target credentials in settings.
4. Retain the resource IDs, UTC time, configuration revision, principal and
   pipeline IDs, control results, denial events, before/after counts and reviewer
   in the protected change record. Recheck after changes. Missing evidence or
   unexpected access blocks deployment. Disable connection use, preserve logs
   and restore the reviewed sandbox baseline under administrator control.
   Freeze competing writers and follow [recovery](release-runbook.md#rehearse-recovery-9a).

## Check the redacted record locally

The [offline checker](../../scripts/slot_preparation.py) compares a manually
normalized summary with this application's profile. It cannot authenticate
records or query Azure. Keep the real record outside Git. Never paste raw
settings, tokens, keys or connection values. Use principal object GUIDs and
map the reviewed definition IDs to the pipeline names below. List all effective
deployment and log capabilities in the order shown, including any additional
grants. Empty lists mean confirmed absence. Use `null` for a confirmed absent
setting. Omit unknown fields so the check fails. Only record `denied` for
observed authorization denials backed by the corresponding audit events.

Use `thread-staging` as the normalized section key for
`InsightsEngineAzureServiceConnection` in the offline record. This keeps
existing review files compatible with the checker. The YAML uses the actual
connection name. This synthetic example is also the [test fixture](../../tests/test_slot_preparation.py).

```json
{
  "staging": {
    "host": "stage.example.invalid", "trafficPercent": 0,
    "principalId": "11111111-1111-4111-8111-111111111111",
    "runtime": "PYTHON|3.12", "httpsOnly": true, "autoSwapSlotName": null,
    "SCM_DO_BUILD_DURING_DEPLOYMENT": "false", "WEBSITE_RUN_FROM_PACKAGE": null,
    "WEBJOBS_STOPPED": "1", "WEBJOBS_DISABLE_SCHEDULE": "1",
    "jobFlagsSlotSpecific": true, "connectionStrings": [], "dataAndJobGrants": []
  },
  "production": {
    "host": "live.example.invalid",
    "principalId": "22222222-2222-4222-8222-222222222222",
    "runtime": "PYTHON|3.12", "httpsOnly": true, "autoSwapSlotName": null,
    "SCM_DO_BUILD_DURING_DEPLOYMENT": "false", "WEBSITE_RUN_FROM_PACKAGE": null,
    "WEBJOBS_STOPPED": "1", "WEBJOBS_DISABLE_SCHEDULE": "1",
    "jobFlagsSlotSpecific": true, "connectionStrings": [], "dataAndJobGrants": []
  },
  "thread-staging": {
    "principalId": "33333333-3333-4333-8333-333333333333",
    "auth": "workload-identity-federation", "pipelines": ["staging"],
    "grants": ["staging.deploy", "staging.logs"]
  },
  "InsightsEngineServiceConnection": {
    "principalId": "44444444-4444-4444-8444-444444444444",
    "auth": "workload-identity-federation", "pipelines": ["promotion"],
    "grants": ["pair.swap"]
  },
  "stagingProbe": {"dataWrite": "denied", "jobStart": "denied", "sentinelsUnchanged": true},
  "warmupProbe": {"dataWrite": "denied", "jobStart": "denied", "sentinelsUnchanged": true}
}
```

Run from the repository root with the project interpreter. For a real review,
substitute the protected record path and independently pinned hostnames.

```text
python -m pytest -q tests/test_slot_preparation.py
python -m scripts.slot_preparation review.json --staging-host stage.example.invalid --production-host live.example.invalid
```

Exit 0 means the fields match. A mismatch exits 1 and invalid input exits 2.
Neither a passing fixture nor a matching record authorizes a deployment.

## Local review on 15 December 2026

Windows CPython 3.12.10, working tree based on `ed70da1b94e3`. All 31 focused
tests passed. The example exited 0, a synthetic connection string exited 1
without disclosing its value, and duplicate JSON keys exited 2. All 269 tests
passed with 95.45% application coverage. Ruff, mypy and Gitleaks passed.

```powershell
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest -q tests/test_slot_preparation.py
.\.venv\Scripts\python.exe scripts/check.py coverage
.\.venv\Scripts\python.exe scripts/check.py secrets
```

For a local reversal, restore only the previous isolation subsection in the
release runbook and remove this guide, the checker and its test together.
Preserve unrelated pending changes. Have a maintainer review the script before rollout.
