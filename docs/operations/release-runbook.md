# Release safeguards

**Local implementation only.** Keep live rollout disabled until an authorized
administrator verifies the [sandbox checklist](acceptance.md#before-activation).
Use the [quick guide](../features/azure-deployment.md) for the release sequence.

## Administrator setup and verification

1. Capture the existing [branch policies and permissions](branch-governance.md)
   and [register the four hosted pipelines and variable groups](azure-pipelines.md).
   Verify the exact Azure Repos revision and IDs. Reuse definitions where possible.
2. Prepare an isolated slot-capable Linux App Service and `staging` slot using the
   [slot guide](slot-preparation.md). Disable auto-swap and remote builds. Confirm
   the hosted agent can reach the approved HTTPS hosts and staging deployment
   endpoint without weakening access controls. Prove extracted ZIP startup on
   Python 3.12. No database or background job is required by this app.
3. Restrict `InsightsEngineAzureServiceConnection` to TTK Staging on protected
   dev and `thread-production` to TTK Main promotion on protected main.
   Use separate federated identities.
   Staging can deploy and read its logs. Only the production connection may swap.
   Protect each resource against editing, bypass and unapproved pipelines.
4. Create the `staging` and `production` environments and a shared empty
   `thread-slots` environment. Under **Approvals and checks**, attach one
   **Exclusive lock** to `thread-slots`. Authorize only the two deployment
   definitions. Both write stages consume it through [slot-lock.yml](../../pipelines/slot-lock.yml)
   with `lockBehavior: sequential`. Azure evaluates [resource checks for the whole
   stage](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals?view=azure-devops).
   A stage lock ends when that stage finishes. It cannot reserve staging during PR
   review. Prove serialization with overlapping runs before enabling writes.
5. Apply the [approval settings](#configure-swap-approval-9c) and verify
   [branch rules](branch-governance.md). Preserve and drain any outstanding legacy
   reservation with its original coordinator before cutover. The hosted jobs use
   retained artifacts. They never open the old release journal.

### Check the previous build

Confirm production serves the expected Home HTML and uncached `/healthz` JSON
with a positive numeric build ID. Record the known-good ID, app, slot hosts
and retained package. Resolve legacy clients expecting JSON from `/`. For
an empty pair establish a separately approved healthy sandbox baseline first.
A missing marker blocks staging. Never invent a previous ID.

## Pull request build validation (5B and 5C)

[TTK PR checks](../../pipelines/pr.yml) checks the proposed merge and runs
all eight [quality checks](../development/quality-checks.md) on each target.
Inspect the Tests tab and sanitized summary even on failure. Missing test
results or a failed check block validation. The separate main-only job in
that definition checks the active same-repository dev source and identical
merge tree, both producing runs and the exact staged ZIP. No PR job deploys.
Maintainers must inspect changes to the validation itself.

## Build once on protected dev (7B)

After squash merge, [dev CI](../../scripts/dev_build.py) verifies the clean,
integrated checkout, completed PR, group vote and required policy. It runs the
checks without the job token, assembles one ZIP, inspects it and starts the
extracted package. Keep the successful run ID and its `dev-candidate` artifact
with `release.zip`, `runtime.cdx.json`, `tests.xml`, `summary.md` and
`manifest.json`. SHA-256 checks bind those files and the Linux locks to the
specific commit, tree and run. An incomplete or changed candidate must fail.

### Deploy and probe staging (8C and 8D)

Run **TTK Staging** manually on `dev` at that commit and supply the successful
dev build ID as `devRun`. Confirm the commit in the queue screen and approve
the staging request. A different checkout fails. The job verifies the producing
run and ZIP, probes production, deploys only to staging and checks deployment
logs, Home and `/healthz`. Production must still serve the original ID.
Retain `staging-smoke/staging-smoke.json` with the source, tree, run IDs,
manifest and ZIP digests, slot pair digest, observed staging build, production
IDs and result. A failed or partial run cannot qualify.

For a failure, read the first failed task and the
[release diagnostic](../features/release-diagnostics.md). The staging script
opens its report before validation. If an earlier task fails before any report
exists, the publication step skips it. A successful job still requires its
artifact. Confirm both live IDs and resolve any pending deployment before
queuing a new staging run. Never use a failed report for promotion.

### Gate and revalidate the promotion (8E and 8F)

Open a fresh dev → main PR. Require the latest successful staging evidence and
a new maintainer vote. Use Basic merge only. On main, the [evidence template](../../pipelines/evidence.yml)
checks the completed PR against the ordered parents and identical source tree.
It uses the recorded second parent even if dev has advanced. The validation job
runs the eight checks, retests that ZIP without rebuilding and publishes
`main-validation`. Compare `review.json`, `merge.json`, `tests.xml` and
`summary.md` with the dev and staging runs before approving.

### Approval and recovery drill (9A through 9D)

#### Configure swap approval (9C)

Keep the existing explicit deployment checks independent of the PR exception.
Require `ttk_contributor` approval on `staging` for protected dev and on both
`production` and `thread-production` for protected main. Keep the existing
member self-approval setting on each. Only the respective deployment pipeline
may use each resource. Fail on unknown branch protection. Keep the production
environment lock as well as the shared slot lock. Allow enough evidence lifetime
for approval and final verification. Deny or let approval expire in a sandbox
first and check that no production job starts.

Compare the previous production ID, promotion ID, staging run, dev run,
source, merge, tree and digests before approving. Keep decisions, UTC times
and run URLs. Use these synthetic values to [review access offline](../features/pipeline-access.md).
Replace them with independently verified values in a restricted file. Use
ascending pipeline IDs for the shared environment. The CLI cannot grant access.

```json
{
  "thread-slots": {"allowedPipelines": [8, 9], "openAccess": false, "exclusiveLock": true},
  "ttk_contributor": {
    "groupId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "canViewRuns": true,
    "queueDefinitions": [9],
    "canModifyPipelines": false,
    "canOverrideInputs": false,
    "canManageOrBypassChecks": false
  },
  "staging": {
    "environmentId": 6,
    "allowedPipelines": [9],
    "openAccess": false,
    "branch": "refs/heads/dev",
    "requireProtected": true,
    "allowUnknownProtection": false,
    "approverGroup": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "selfApproval": true,
    "timeoutMinutes": 10
  },
  "production": {
    "environmentId": 5,
    "exclusiveLock": true,
    "allowedPipelines": [8],
    "openAccess": false,
    "branch": "refs/heads/main",
    "requireProtected": true,
    "allowUnknownProtection": false,
    "approverGroup": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "selfApproval": true,
    "timeoutMinutes": 10
  },
  "thread-production": {
    "allowedPipelines": [8],
    "openAccess": false,
    "branch": "refs/heads/main",
    "requireProtected": true,
    "allowUnknownProtection": false,
    "approverGroup": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "selfApproval": true,
    "timeoutMinutes": 10
  }
}
```

```text
python -m scripts.production_checks review.json --definition 8 --environment 5 --staging-definition 9 --staging-environment 6 --approvers aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --evidence-ttl-seconds 3600
```

#### Swap and verify (9D)

After external approval, the production stage rechecks both producing runs,
the completed PR, current staging report, candidate bytes and this run’s
validation evidence. Under the shared lock it checks production and then
live staging immediately before a single swap. A changed report, different
staging ID or failed probe blocks the write. Afterward, production must serve
the candidate and staging the retained version. Save `swap-outcome.json`.
Keep the previous slot intact until the recovery window closes.

### Rehearse recovery (9A)

- **Before a swap**, stop on any failed check. If staging was replaced,
  restage the intended successful run at its exact dev commit, then obtain
  fresh validation and approvals. A new report invalidates an older review.
  Post-merge jobs accept first-attempt CI only. If the run has ended, use
  a fresh reviewed promotion through dev. Never override the run ID or retry
  a rejected deployment job.
- **Unknown swap outcome or failed health** requires an immediate pause on
  both pipelines and queued writers. A stage lock releases on completion.
  Inspect the Azure activity and deployment logs and both live markers.
  Never repeat a swap on a lost response.
- **Confirmed bad production** requires the release operator to check the old
  version is healthy in staging, matches the retained known-good artifact and
  remains compatible. Obtain separate recovery approval, exclude competing
  writers, swap back once and verify both identities and production health.
  Otherwise keep writes paused and plan a forward repair. Record the decision.
- To undo the rollout, restore the saved compatible policies and definitions
  under [administrator control](branch-governance.md#rollout-and-restoration).
  Preserve logs, packages and any unresolved legacy reservation.

## Rehearse the extracted Linux ZIP locally (7A)

Use a [Linux development environment](../development/setup.md#linux-setup)
with CPython 3.12 x64. Choose fresh output paths and a non-sensitive test ID.
Run each command only after the preceding command succeeds. Verification executes
code from the ZIP, so use only a trusted local build.

```bash
.venv/bin/python -m scripts.package build build/phase7a.zip --build-id local-7a
.venv/bin/python -m scripts.artifact build/phase7a.zip --build-id local-7a --output build/phase7a.cdx.json
python3.12 -m venv --without-pip build/probe
build/probe/bin/python -m scripts.package verify build/phase7a.zip --build-id local-7a
```

[The builder](../../scripts/package.py) installs hashed Linux runtime wheels into
`.python_packages/lib/site-packages` during assembly. The ZIP root contains that
directory, `main.py`, `config.py`, the application sources, templates and static
assets under `app/`, and `build-id.txt`.
There is no frontend asset build. Gitleaks and the CycloneDX inventory run separately.

Verification checks the lock and marker, extracts into an empty directory and
loads MarkupSafe’s native extension. It starts Gunicorn on a temporary loopback
socket with site packages disabled. It checks Home HTML at `GET /`, the stylesheet,
fonts, images and a video byte range. In this example `GET /healthz` must return
`{"build":"local-7a"}` with `Cache-Control: no-store`.
No installation or build runs during verification. A wrong ID, missing native
extension or incorrect response must fail. For a manual launch from the extracted
root, use the same Python path and a local port.

```bash
PYTHONPATH=.python_packages/lib/site-packages python3.12 -B -S -m gunicorn --no-control-socket --bind 127.0.0.1:8000 main:app
```

### Check the five screens in the extracted ZIP

Use the same verified ZIP for the extra checks below. Extract into a fresh
directory and run the preview from that directory. In Bash, from the project root
after the four 7A commands, run the following in a separate terminal.

```bash
probe="$PWD/build/probe/bin/python"
site=$(mktemp -d) &&
"$probe" -m zipfile -e build/phase7a.zip "$site" &&
cd "$site" &&
env -i HOME="$site" PYTHONPATH=.python_packages/lib/site-packages "$probe" -B -S -m gunicorn --no-control-socket --bind 127.0.0.1:8000 main:app
```

1. On `http://127.0.0.1:8000`, check the five defaults and all 13
   [selections](../../README.md#explore-the-site). Require HTTP 200 HTML,
   the correct active link and the matching `main[data-page]`. Check 404
   for an invalid selection on each companion. Confirm Send stays disabled.
2. Require `main[data-page="home"]` at `/` and uncached JSON with the exact
   test ID at `/healthz`. A login page or redirect fails the check.
3. Compare SHA-256 of the served CSS, JS and all eight complete assets to
   the reviewed inputs. Compare the eight assets to the export inventory too.
   Request `Range: bytes=0-31` on the MP4. Require 206, the original first
   32 bytes and `Content-Range: bytes 0-31/19073708`.
4. Check the ZIP listing excludes the root export HTML, `FrontEnd/`,
   `_runtime/` and root `assets/`. Stop Gunicorn with Ctrl+C. Retain hashes,
   inventory and probe results with the [handoff](acceptance.md#phase-11j-handoff).

This rehearsal creates no release candidate. App Service
[excludes Python from mounted ZIP execution](https://learn.microsoft.com/en-us/azure/app-service/deploy-run-package).
Confirm extraction, startup and native compatibility without a remote build on the
target Linux runtime before deployment. If that fails, pause for a container review.
