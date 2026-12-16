# Release safeguards

**Keep rollout disabled.** The [pipeline definitions](../../pipelines/) are
review copies. The [handoff](acceptance.md) identifies which controls still
need independent evidence. Start in a separately authorized disposable project
with a nonproduction slot pair. No production deployment is authorized here.

Members of [ttk_contributor](branch-governance.md#reviewer-decisions) may
approve their own PRs, staging builds and production swaps. Build once after
a merge into `dev`. Queue and approve that build for staging. After the matching
merge into `main`, repeat the quality checks and approve the swap on both
production resources. Each decision requires an explicit vote or approval.

Before changing branch controls, use the [Azure Repos administrator guide](branch-governance.md)
to record existing settings, confirm reviewers and plan restoration.

## Who can enable each step

| Owner | Before enabling the next step | If evidence is missing |
| --- | --- | --- |
| Repos administrator | Capture existing permissions. Require [automatic build validation](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#set-build-validation) and a `ttk_contributor` vote on both branches, including the author's vote. Add source and staging checks on `main`. | Block completion. Recheck effective rights, target updates and the [policy exports](branch-governance.md#check-policy-exports-offline) including `--staging`. |
| Pipeline administrator | Separate PR, CI and deployment identities. Protect the reviewed definitions, approved fingerprint, variables, agent pool and [candidate pin](#pin-the-candidate-7c). | Reject an untrusted run or changed digest. Preserve logs and the previous release. |
| Slot administrator | Prove [isolation](slot-preparation.md) during deployment and [swap warm-up](https://learn.microsoft.com/en-us/azure/app-service/deploy-staging-slots#understand-what-happens-during-a-swap). Verify both identities before the drill. | Freeze writers. Investigate the deployment ID, logs and slot settings before another attempt. |
| Environment administrator | Configure [external checks](#configure-swap-approval-9c) on staging, production and the production service connection. Test denial, timeout and overlapping runs. | Keep production access closed. An environment lock alone cannot cover the earlier staging and PR wait. |
| Release operator and swap approver | Compare the [review evidence](#configure-swap-approval-9c) after main validation. Retain the decision, journal and [outcome](#swap-and-verify-9d). | On uncertain state, freeze writes and use [9A](#rehearse-recovery-9a). Never retry a swap on a missing response. |

## Main PR source check (5A)

Designate a separate Azure Pipelines **Classic build definition** for the required
`main` source check. The validation owner controls its definition, permissions,
inputs and reviewed copy of [validate_main_pr.py](../../scripts/validate_main_pr.py).
Keep that copy inline in the protected definition or on an immutable agent image.
The repository copy is for review and [offline tests](../../tests/test_validate_main_pr.py)
only. PR authors must have no way to edit the running check or override its inputs.

- Use a fresh isolated job with [source sync disabled](https://learn.microsoft.com/en-us/azure/devops/pipelines/repos/azure-repos-git?view=azure-devops#dont-sync-sources).
  Run only `python -I -S /protected/validate_main_pr.py` with a trusted Python 3.12.
  Propagate its exit code. Give the job read access to the repository and PR
  metadata only. Map the job token to `SYSTEM_ACCESSTOKEN` without logging it.
- Pin `VALIDATOR_ORGANIZATION` (organization name), `VALIDATOR_PROJECT_ID` and
  `VALIDATOR_REPOSITORY_ID` (Azure GUIDs) outside the PR. Use Azure's
  [predefined variables](https://learn.microsoft.com/en-us/azure/devops/pipelines/build/variables?view=azure-devops)
  for the build reason, repository ID and pull request context.
- Require an active PR from `refs/heads/dev` to `refs/heads/main`. Cross-check
  the PR ID, refs, source commit and repository against the
  [PR lookup](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-requests/get-pull-request?view=azure-devops-rest-7.1).
  Require an explicit non-fork build, a matching source URI and no fork marker.
  Missing evidence, lookup errors and mismatches block promotion.

Run `python -m pytest -q tests/test_validate_main_pr.py` locally with the project
environment. Before enforcement, verify the actual IDs, URI format, PR variables,
permissions and failure behavior in a disposable Azure repository. Require automatic
validation on every update with immediate expiration on target changes. Keep this
check independent of the shared PR tests. No Azure policy is installed by this script.

## Pull request build validation (5B and 5C)

Start in a disposable Azure Repos project. The repository contains a pipeline
definition and a reference guard. An administrator must install independent
[build validation policies](https://learn.microsoft.com/en-us/azure/devops/repos/git/branch-policies?view=azure-devops#set-build-validation)
and verify effective permissions before relying on either.

| Required build | Target | Who controls it |
| --- | --- | --- |
| [Shared checks](../../pipelines/pr.yml) | `dev`, `main` | YAML runs on the proposed merge. Treat all PR code as untrusted. |
| [Validation guard](../../scripts/pr_guard.py) | `dev`, `main` | A separate Classic definition runs an independently reviewed script outside the checkout. |
| [Source check](#main-pr-source-check-5a) | `main` | The separate 5A definition verifies the source against Azure PR metadata. |
| [Staging gate](#gate-and-revalidate-the-promotion-8e-and-8f) | `main` | The independent 8E definition checks the exact staged source under the active reservation. Required for promotion. |

### Configure the test project

1. On a clean, reviewed **committed** snapshot, run
   `python -I -S /protected/pr_guard.py --fingerprint` from the checkout root.
   Use a protected copy of the reviewed script. The command reads Git objects at
   `HEAD` and ignores working files. Record the commit, reviewer and SHA-256.
   Never derive the approved value from a candidate during validation.
2. Set `VALIDATOR_REPOSITORY_ID` (Azure repository GUID) and
   `VALIDATOR_CONTROLS_SHA256` (approved digest) as non-secret, non-overridable
   definition variables for both the guard and shared checks. Restrict edits to
   definitions, variables, agent images and branch policies to their owners.
3. In the guard definition, use a fresh Linux agent with a clean, full Git checkout
   of the proposed merge, no submodules and no persisted credentials. Run only
   `python -I -S /protected/pr_guard.py` with trusted Git and Python 3.12 on PATH.
   Propagate its exit code. Never import PR modules or accept arguments from the PR.
   A success reported by edited YAML cannot satisfy this separate policy.
4. Point the shared build at `pipelines/pr.yml`. The
   [Azure Repos policy](https://learn.microsoft.com/en-us/azure/devops/pipelines/repos/azure-repos-git?view=azure-devops#pr-triggers)
   queues the merge build. Standalone push and YAML PR triggers are disabled.
   Use automatic, required policies with no path filters and immediate expiration
   when the target changes. Deny bypass, manual variable overrides and policy edits
   to contributors. Configure 5A separately for `main`.
5. Use disposable agents and a project-scoped build identity with repository read
   and test reporting access only. Deny repository writes, production credentials,
   deployment environments, service connections, migration access and release
   publication. Keep trusted jobs off PR agents. Treat YAML as capable of running
   arbitrary code even when another policy rejects the PR. Release jobs must
   never consume artifacts or approvals from these builds.

The guard checks the repository, PR merge ref, checked-out merge SHA, two parents
and source SHA as second parent. On `main` it also requires the source and merge
trees to match. The digest covers Git paths, modes and object IDs for pipeline
files, scripts, locks, hook files and tool configuration. It excludes `app/`,
`docs/`, `.vscode/`, `main.py`, `config.py`, `README.md`, `AGENTS.md` and standard
`tests/test_<name>.py` modules. Review those changes independently, especially
test deletions and skips. Links and submodules fail validation.

For a deliberate control change, review the entire change independently, test
the new snapshot and coordinate replacement of the protected copy and both
digest values. Revalidate open PRs. A single digest can temporarily block other
branches during rotation. To recover, restore the previous reviewed definition,
script and digest together and rerun validation. Never disable the policy to pass.

### Reports and troubleshooting

[The PR runner](../../scripts/pr_checks.py) runs the same eight gates as
`scripts/check.py all` after the locked install and verified Gitleaks setup.
It continues after individual failures and returns nonzero if any gate fails
or required reports are missing. The Azure Tests tab receives sanitized JUnit
cases. The run summary shows combined statement and branch coverage, Gitleaks,
pip-audit and the other gate results. Reporting runs after success or failure.
If setup stops before tests, no results are available. Inspect the first failure.

Raw assertions, parameter values, command output and scanner findings stay out
of the reports. Run `python scripts/check.py CHECK` locally for details on a
trusted revision. To reproduce reporting after setup, run
`python -c "from pathlib import Path; Path('build').mkdir(exist_ok=True)"`
and then `python -m scripts.pr_checks build/pr-results` with a fresh output
directory. Inspect `tests.xml` and `summary.md`.
The XML reader uses the existing locked `defusedxml` package.

### Rehearse a bypass before rollout

Run `python -m pytest -q -s tests/test_pr_guard.py tests/test_pr_checks.py`.
The tests build disposable Git merge objects and exercise a copy of the guard
outside the repository. The output includes merge IDs and exit codes.

| Local rehearsal on 15 December 2026 (Ubuntu) | Merge ID | Guard exit |
| --- | --- | --- |
| Replace the YAML with a successful no-op | `0ee18e70a08b615f0c30c087500754a986f94e79` | 1 |
| Restore the reviewed YAML and change documentation | `2d238ebcad6351569e76f0674f74bf484bb0ba9d` | 0 |

The accepted fixture passed all eight checks with 116 tests and 93.10% application
coverage. Ubuntu used the [local pip bootstrap](../development/setup.md#linux-setup)
because `ensurepip` was missing. On Windows the same 116 tests passed. A separate
deliberate failure produced exit 1 and a JUnit failure without the assertion text.

These are temporary fixture IDs. **Azure enforcement remains unverified.**
In the test project, open a clean PR, then try separate changes that replace
the YAML, shared runner or guard with an immediate success. Verify completion
stays blocked even if the YAML build passes. Restore the controls, introduce
a failing test and verify the redacted reports and failed build. Fix the test
and confirm every required build passes on the updated merge. Change the target
and confirm old results expire. Repeat the 5A foreign-source cases on `main`.
Record PR links, source and merge SHAs, build IDs, policy decisions, permissions
and report links for accepted and rejected runs before enabling active branches.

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

## Build once on protected dev (7B)

[The dev CI definition](../../pipelines/dev.yml) is for a separate Azure DevOps
Services pipeline. Keep it disabled until the [branch controls](branch-governance.md)
and effective permissions have been proved in a sandbox. An administrator must
protect the definition and its variables, restrict manual queuing and overrides,
and prevent unreviewed branches from running with trusted resources. Review
changes to YAML and scripts independently. Rotate the approved control fingerprint
for the PR checks, independent guard and dev CI together.

1. Pin `VALIDATOR_ORGANIZATION`, `VALIDATOR_PROJECT_ID`, `VALIDATOR_REPOSITORY_ID`,
   `VALIDATOR_CONTROLS_SHA256` and the dedicated numeric `DEV_DEFINITION_ID`
   outside the checkout. Use a fresh agent and full history. Give CI only the
   repository and PR read access and run artifact permissions it needs. Keep PR,
   staging and production permissions separate. Grant CI no deployment environment,
   service connection, repository write or bypass rights.
2. Queue individual CI runs on `refs/heads/dev` only. The
   [guard](../../scripts/dev_build.py) checks the definition, repo, project, exact
   checkout and control fingerprint. Only the authorization step receives the job
   token. It [queries the integrated commit](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-query/get?view=azure-devops-rest-7.1)
   and [checks the completed PR](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-requests/get-pull-request?view=azure-devops-rest-7.1),
   including squash merges. It rejects ambiguous matches, explicit bypass and
   missing approval. Azure policies must enforce the group vote, sensitive-path
   rules, fresh votes and required builds. On **TTK Dev build** and **TTK Main
   promotion**, pin `TTK_CONTRIBUTOR_ID` to the verified Azure DevOps group GUID
   outside YAML with queue overrides disabled. An author's positive vote counts
   when Azure's [reviewer data](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-request-reviewers/list?view=azure-devops-rest-7.1)
   credits that GUID in `votedFor`. Verify this field on completed PRs in the
   sandbox. Without matching evidence an author-only approval fails.
3. Assembly consumes the same job’s approval for that run and SHA, runs the eight
   shared checks through `scripts.pr_checks` to retain sanitized reports, and
   rechecks the checkout before packaging.
   The build ID goes into one Linux ZIP. Gitleaks, inventory and Gunicorn startup
   must pass on those bytes. Only then does the script expose `candidate/` to
   [publication](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/publish-pipeline-artifact-v1?view=azure-pipelines).
   The single `dev-candidate` artifact contains `release.zip`, `runtime.cdx.json`,
   `manifest.json`, `tests.xml` and `summary.md`.
   A failed, canceled or partially successful run is ineligible even if files exist.
   Do not rebuild on a job or stage retry. Pin the original successful run for
   later verification. Follow [the administrator setup](#administrator-setup-and-verification).

Run `python -m pytest -q tests/test_dev_build.py` for offline fixtures. In a
disposable Azure project, verify one approved merge produces one artifact for
the integrated SHA. Confirm a failed check, missing approval, failed scan or
startup error publishes none. Try a PR, a manual run and another branch too.
Record run IDs and results before rollout. To stop new builds, disable only
the dedicated CI definition and preserve existing evidence and branch policies.

### Local rehearsal on 15 December 2026

The Ubuntu fixture used simulated PR metadata and a disposable Git snapshot.
Run `701` passed all eight shared checks and staged exactly one ZIP and its
matching CycloneDX inventory. Gunicorn returned the expected JSON with HTTP 200.
Run `702` included a deliberate Ruff formatting failure, exited 1 and left no
candidate. Windows and Ubuntu each passed 188 tests with 93.10% application
coverage. These fixture IDs cannot authorize a release. Azure publication and
permissions remain unverified.

## Administrator setup and verification

All definitions are review copies. Use a disposable Azure DevOps Services project
and a nonproduction slot pair first. Never activate these definitions against
the company project based on local evidence alone. Keep the [acceptance record](acceptance.md)
with the review. The remaining sections describe prerequisites and operator actions.

### Pin the candidate (7C)

[Provenance](../../scripts/provenance.py) records the version `dev-<run ID>`,
project, repository, definition, run, ref, commit, Git tree, UTC time and SHA-256
values for both Linux locks, the ZIP, inventory and sanitized reports. Runtime
settings stay outside the package. The manifest is unsigned. Its trust depends
on an independent protected record and an authenticated
[build lookup](https://learn.microsoft.com/en-us/rest/api/azure/devops/build/builds/get?view=azure-devops-rest-7.1).

1. In the approved CI definition, check the completed run is successful and
   from the exact protected dev revision. Record its URL, project and repository
   GUIDs, definition ID, commit, tree and the manifest digest printed by the
   protected assembly step. Cross-check the tree with `git rev-parse COMMIT^{tree}`.
   Retain the run, artifact, reports, preceding known-good release and journal.
2. A release manager freezes `DEV_RUN`, `DEV_COMMIT`, `DEV_TREE`,
   `MANIFEST_SHA256` and `PREVIOUS_RUN` in protected, non-queue-overridable settings
   for the slot pair. Do not obtain the expected digest from the download, the
   PR, a candidate-controlled log line or a moving branch. Keep the record unchanged
   while reserved. Archive it with the recorded approval and audit trail.
3. Reuse the trusted 7B variables. Pin the distinct `STAGING_DEFINITION_ID`,
   `STAGING_GATE_DEFINITION_ID` and `PROMOTION_DEFINITION_ID` and the environment
   IDs `STAGING_ENVIRONMENT_ID` and `PRODUCTION_ENVIRONMENT_ID` outside the checkout.
   Choose positive `EVIDENCE_TTL_SECONDS` and
   `RESERVATION_SECONDS` before rollout. Budget for PR review, isolated checks,
   approval and recovery. The earlier deadline wins. Missing evidence blocks use.
   [The download template](../../pipelines/download.yml) selects
   [one explicit run](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/download-pipeline-artifact-v2?view=azure-pipelines).
   Retain that identity for retries. Failed or expired evidence requires review.

### Prepare the slots (8A)

Follow the [slot preparation guide](slot-preparation.md) before enabling
deployment. Require an administrator's review of both slots, service connections
and sandbox denials, including warm-up. The offline check cannot establish
Azure permissions. Keep deployment disabled while that evidence is missing.

### Check the previous build

Before reserving the pair, the operator must establish which build is live,
retain its verified rollback archive and confirm its root and health contract.
The application owner must identify any monitors or clients that still parse
`GET /` as JSON. Move build checks to `/healthz` and agree on replacements
for any other JSON fields before promotion.

| Evidence | Decision |
| --- | --- |
| Known previous build serves Home HTML and its pinned health ID | Follow the normal reservation and two-slot checks below. |
| Previous root serves JSON | Hold. Full probes require Home HTML, including for the retained release. Review an exact response tied to that previous ID and test both slot positions, forward swap and recovery before enabling compatibility. |
| Empty pair | Hold for a separately approved first deployment with a known-good baseline and recovery plan. |
| Unknown history or conflicting IDs | Freeze writes until the operator reconciles both slots and the journal. |

The marker-only checks in [recovery](#rehearse-recovery-9a) identify a
failed candidate. They cannot qualify a healthy previous release.

### Maintain one reservation (8B)

Use one dedicated, persistent Linux coordinator for the pair. The proposed
`thread-release` pool must have exactly one protected host with a local disk,
isolated from all application validation. Never use a shared network filesystem,
multiple independent copies of the journal or a fresh agent per release. SQLite
is used by the coordinator only. It gives separate processes a durable owner
record and serializes each operation without holding a job open during review.

- Lock down pool use, service connections, environments and definition edits.
  Enforce protected branches and reviewed templates outside application YAML.
  Do not permit arbitrary YAML or PR scripts on this host. Use separate isolated
  identities for policy reads, staging and production. If the organization cannot
  protect this boundary, keep the pool disconnected and use a protected coordinator
  service before rollout.
- An administrator installs the reviewed scripts, matching requirements and locks
  under `/opt/thread-release` with a private Python 3.12 environment and Azure CLI.
  Keep that copy read-only to jobs. Set `RELEASE_JOURNAL` to a private absolute
  path on durable local storage outside the checkout and agent work directories.
  From the protected copy, initialize once on a confirmed idle pair with
  `.venv/bin/python -c "import os,pathlib; from scripts.reservation import initialize; initialize(pathlib.Path(os.environ['RELEASE_JOURNAL']))"`.
  Never initialize over a lost journal. Back it up and audit changes independently.
- [The journal](../../scripts/reservation.py) keeps one active row and records
  transitions. The same pin must be presented by staging, PR verification,
  promotion and recovery. A competing job fails closed and may queue again after
  release. Expiration stops progress without freeing the pair. A completed or
  aborted run cannot reacquire it. A lost host, unexpected lock or unresolved
  writer requires an operator freeze and reconciliation.
- Keep the resource group, app name, two hostnames and staging definition ID
  identical on the coordinator throughout the release. The journal binds their
  fingerprint and the staging run to the candidate. Verify that both service
  connections target the approved subscription. Do not upgrade the protected
  copy during a reservation. Older active records lack the new fields. Drain
  and reconcile under the original version before upgrading an idle host.

For cancellation, rejection, a stalled PR or supersession, disable further
dispatch for that candidate and call `reservation.invalidate(path, pin)` from
the protected operator copy before releasing anything. The invalidated row
still owns the pair. If a writer holds the transaction, stop it, check for
pending remote operations and retry invalidation after it drains. For an
already invalidated row, proceed to reconciliation. Preserve `swapping`,
`health_failed` and `recovering` rows for incident review. Follow the
[recovery steps](#rehearse-recovery-9a)
before calling `reconcile`. An operator must confirm all writers have stopped
and the previous production identity is healthy. Never edit SQLite by hand.

### Deploy and probe staging (8C and 8D)

Register [staging.yml](../../pipelines/staging.yml) as **TTK Staging**.
Before enabling **Queue builds**, restrict the `staging` environment and
`thread-staging` connection to **TTK Staging** and protected `refs/heads/dev`.
Reject unknown branch protection. In **staging → Approvals and checks** select
`ttk_contributor`, allow members to approve their own runs and set a timeout within the evidence
lifetime. Prove that branch checks on the connection and protected pool block
untrusted runs even if the submitted YAML omits the environment. Keep the
queue closed until the [access checks](branch-governance.md#limit-access-to-this-repository-and-its-pipelines) pass.

One member queues **TTK Staging** on `dev` with the [fixed inputs](#pin-the-candidate-7c).
The requester or another member compares the run ID, commit and digest to
the protected record before approving the build. A rejection or timeout must leave both slots unchanged.
This decision covers staging only.

1. The job downloads only the selected dev run. It verifies the pinned
   dev commit, successful CI record, manifest, ZIP, inventory, reports and
   locks. It acquires the reservation and checks the previous production
   marker. It repeats
   integrity checks under the lock before uploading the same ZIP to staging.
2. [Slot operations](../../scripts/slots.py) require a deployment ID and read
   [that deployment's log](https://learn.microsoft.com/en-us/cli/azure/webapp/log/deployment#az-webapp-log-deployment-show).
   Confirm the installed CLI returns the matching ID and a nonempty array of
   [Kudu log levels](https://github.com/projectkudu/kudu/blob/master/Kudu.Contracts/Deployment/LogEntryType.cs)
   in the sandbox. Messages and warnings pass. Errors, unknown levels and
   missing evidence stop promotion. Review warnings and startup logs privately.
3. The read-only HTTPS checks require HTML with `<main data-page="home">` at
   `/` and the exact build ID in uncached JSON from `/healthz` over a verified
   TLS connection. Each probe allows
   three attempts with an eight-second socket timeout and two seconds between
   attempts. A redirect, login challenge, incorrect marker or failed startup
   cannot pass. The app has no login or backing services. Add authenticated,
   read-only connectivity checks before introducing them.
4. Record the [five-screen checks](#check-the-five-screens-in-the-extracted-zip)
   separately against the pinned staging host over HTTPS. Compare assets to
   the pinned artifact. The automated slot probe covers Home and build identity.
   After swap it checks production and the retained build in staging.
   The journal releases ownership at `verified`. If broader checks must
   gate that transition, have the maintainer review and test the change
   before rollout. A manual check afterwards cannot extend the reservation.
5. Inspect the `staging-smoke` artifact. Its `staging-smoke.json` contains
   only identifiers, hashes, completed checks, result and UTC finish time.
   The production check runs again even if deployment, log review or staging
   health fails. A missing check means it did not complete successfully.
   Retain the report and both run links. A failed, canceled or incomplete
   staging run is ineligible even if the slot looks healthy. Freeze and
   reconcile the reservation before attempting another candidate.

### Gate and revalidate the promotion (8E and 8F)

After proving the flow in a sandbox, add a separate automatic, required, no-filter
build validation for `main` with immediate expiration. Use an administrator-owned
Classic definition on the protected coordinator with read-only access to build
and PR metadata, no service connection and no persisted credentials. Fetch the
proposed merge as Git data only. Disable checkout hooks and never run files from
the PR. From that clean repository, use an isolated interpreter and protected code.

```bash
/opt/thread-release/.venv/bin/python -I -S -c 'import sys; sys.path.insert(0, "/opt/thread-release"); from scripts.release import run; run("gate")'
```

Map the job token only to metadata steps. The gate repeats 5A, withdraws the
previous pass for that PR before rechecking the merge and verifies both
successful pipeline runs, reservation, PR ID, tree, dev commit and live marker.
A confirmed changed source on an already gated PR invalidates the reservation.
On any source update, cancel the old release, reconcile it and qualify the new
source from its own dev build. Include `--staging` and the independent definition ID in
the main policy export check. Verify the effective gate in Azure separately.

Register [main.yml](../../pipelines/main.yml) with CI on protected `main` only.
The isolated hosted job checks both parents and trees, runs the shared suite
and retests the existing ZIP without building. It verifies the package before
and after startup and writes `merge.json` only after success. Inspect that file,
`tests.xml` and `summary.md` in `main-validation`. The protected job downloads
[only this run's evidence](https://learn.microsoft.com/en-us/azure/devops/pipelines/tasks/reference/download-pipeline-artifact-v2?view=azure-pipelines).
It checks both parents against the [completed PR](https://learn.microsoft.com/en-us/rest/api/azure/devops/git/pull-requests/get-pull-request?view=azure-devops-rest-7.1),
requires `noFastForward`, and compares the recorded source, merge, tree, run IDs,
manifest and tested ZIP digest with the protected pin and reservation. It
rechecks both build records and both live markers before recording qualification.
The current dev tip is irrelevant. Only complete success can enter the externally
approved production stage.

### Rehearse recovery (9A)

Run `python -m pytest -q tests/test_release.py -k recovery --tb=short` offline.
Each case gets a temporary journal and simulated slots. The previous ZIP contains
a test marker only. For a separately authorized operator drill, use an isolated
nonproduction pair and fresh run IDs for each case. Keep one reservation from
before staging through recovery. Keep the production pipeline disabled.

**Before staging**, the release operator retains the previous successful
`dev-candidate` directory intact in protected storage outside the workspace.
Preserve its original [pin](#pin-the-candidate-7c), both commit IDs, run links,
ZIP and manifest hashes, original locks, settings references, approval and health
evidence separately. Keep them through the recovery window agreed with the
release owner. Never copy secrets into the drill record. Confirm `PREVIOUS_RUN`
against healthy production. Run `provenance.verify_retained(retained, previous.run,
previous.manifest)` with the archived directory and the independently recorded
`Pin`. Stop on missing or inconsistent evidence. The old lock hashes come from
the pinned manifest. Recovery verification cannot qualify a new candidate.

| Who | Decision and evidence to record in the incident log |
| --- | --- |
| Release operator | Freeze dispatch, alert on-call staff and record UTC time, acknowledgment, run IDs, journal phase, both slot identities and pending writes. |
| Application owner | Check the old app against current settings, schema and writes. Record evidence and a yes or no. This app has no database. Treat unknown compatibility as unsafe. |
| Independent release approver | Authorize or deny one swap-back for this specific pair and both builds. Record the decision separately from forward approval. |
| Release operator | Verify restored routes and build IDs, record the final journal state and notify on-call staff of the outcome. |

Record each person's name, time and evidence link. Use the following fault
cases in separate runs and attach the redacted results to the [handoff](acceptance.md).

1. **Fail staging.** Make the staging probe fail. Check the failed smoke report,
   blocked promotion and unchanged healthy production. Invalidate the reservation,
   drain all writers and confirm both identities. Only then reconcile as
   `aborted`. Expect zero swaps.
2. **Fail production health after a confirmed swap.** Simulate a broken root
   route with a readable candidate marker. Expect `health_failed`. Confirm no
   pending writers, healthy previous release in staging and the failed candidate
   in production. After compatibility and independent approval, the protected
   operator calls `slots.restore(db, pin, previous=previous, retained=retained,
   compatible=True, authorized=True)` once. These flags attest to recorded
   decisions. They grant no permissions. The helper rechecks the archive and
   both slots, then swaps back without redeploying. Require HTTP 200 and the
   Home HTML at production `/`, the old build's JSON marker at `/healthz` and
   the candidate marker in staging. Only `restored` completes this path.
3. **Withhold approval or report an incompatible schema.** Expect no swap-back.
   Also simulate a lost swap response (`swapping`) and a failed recovery probe
   (`recovering`). Leave ownership in place. Never replay a write, clear an
   uncertain reservation or automatically reverse database changes.

**If unsafe**, keep the freeze, preserve both slots and escalate to the incident
lead. The application owner plans a compatible forward fix through the protected
dev and main flow. Resume only after the incident lead reconciles actual slot
state, outstanding writes and ownership. A timer or a new build cannot free the pair.

### Approval and recovery drill (9A through 9D)

#### Check for schema changes (9B)

The Flask factory, runtime locks and ZIP have no application database, migration
tool or seed step. SQLite belongs only to the coordinator. Recheck this decision
for every change to storage or startup. If a schema is introduced, block promotion
until an isolated database rehearsal covers conflicting migration heads,
compatibility with both builds, repeatable seeders and exclusion of test data.
Use expand-and-contract changes. Apply the approved migration once under the
reservation before the dependent swap, separately from startup. A slot swap
leaves the schema in place. Never automate a destructive database rollback.

#### Configure swap approval (9C)

Keep the definitions disabled until a separately authorized sandbox passes
[9A](#rehearse-recovery-9a) and the checks below. Install the reviewed
`pyproject.toml` with the coordinator scripts and include the locked
`defusedxml` dependency in its private environment. Pin `PREVIOUS_RUN` for
both staging and promotion. Drain any older reservation before upgrading.

1. An Azure administrator opens **Pipelines → Environments → production →
   Approvals and checks**. Add [approval and branch control](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals?view=azure-devops).
   Choose `ttk_contributor`, allow members to approve their own runs,
   allow only protected `refs/heads/main` and fail on unknown protection.
   Set a timeout shorter than the reservation. Allow time for all checks,
   verification and recovery before the earlier journal or evidence deadline.
2. Add an **Exclusive lock** on the environment. The production stage uses
   `sequential`. Keep the 8B reservation throughout the wait. Restrict
   [environment pipeline permissions](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/environments?view=azure-devops)
   to the reviewed main definition. Under **Project settings → Service
   connections → thread-production**, restrict [pipeline permissions](https://learn.microsoft.com/en-us/azure/devops/pipelines/policies/permissions?view=azure-devops#set-service-connection-security)
   to that same definition. Require `ttk_contributor` approval, enable
   self-approval and apply the same branch controls. The PR author or
   staging requester may approve both production checks after revalidation. Review inherited rights, check bypass, queue overrides and group
   membership. Members approve the swap. Only the pipeline identity can execute it.
3. After 8F, the protected job publishes `promotion-review/review.json`.
   Compare the printed SHA-256 with the download. Check the PR, source and
   merge SHAs, tree, dev and promotion run IDs, manifest and ZIP hashes, old
   production ID and deadline. Match test counts, coverage, secrets and audit
   results to `main-validation`, the dev inventory and the recorded staging
   run's `staging-smoke.json`. Require successful deployment logs and live
   checks. Reject stale, incomplete or conflicting evidence. Record the decision,
   approver, UTC time and review hash in the protected release record.
4. In separate sandbox runs reject, withhold until timeout and attempt an
   unauthorized run. Verify no production job or swap started, production
   stayed healthy on the same ID and the reservation remained active.
   Stop dispatch, invalidate, drain all writers and reconcile per [8B](#maintain-one-reservation-8b).
   Retain check decisions and before/after slot histories. Use a fresh candidate
   for another attempt. A retry must never inherit a rejected decision.

**Offline configuration review.** Transcribe only enabled checks and effective
permissions into this redacted format. The numbers and group GUID below are
fixtures. Compare with independently approved values. This check cannot
authenticate an export, inspect group membership or grant approval.

Use the same independently verified `ttk_contributor` GUID as the branch
review. Record effective access for each member, including inherited grants.
List every definition they can queue. Count creation, editing, deletion and
permission changes as pipeline modification. Check queue overrides and
administration or bypass of checks separately. Record the staging deployment
definition ID, distinct from the PR staging gate. Older production-only
records lack this evidence and must be collected again.

```json
{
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
python -m scripts.production_checks review.json --definition 8 --environment 5 --staging-definition 9 --staging-environment 6 --approvers aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa --reservation-seconds 3600
```

#### Swap and verify (9D)

Use a separately approved sandbox pair first. With external checks satisfied,
the protected deployment job downloads the current run's review and the exact
dev artifact. It checks ownership, previous ID, merge, promotion, both successful
runs, both live slots, ZIP, manifest, review digest and deadline. A mismatch
blocks the swap. Do not rebuild, reinstall, redeploy or retry a swap.

Inspect `swap-outcome/swap-outcome.json` and the protected journal together.
Require `verified`, matching before/after IDs, successful production `/` and
`/healthz` probes, and the healthy old build in staging. Save the release and
review hashes, run links, UTC time and slot history. The following outcomes
require operator attention.

| Evidence | Operator action |
| --- | --- |
| Preflight failed or no report | Freeze dispatch. Check job logs, both slots and the journal. No report alone proves nothing about execution. |
| Production health failed | Follow [9A](#rehearse-recovery-9a). Only a confirmed `health_failed` record can start separately approved recovery. |
| Swap uncertain, retained health failed or journal uncertain | Preserve the reservation. Reconcile both identities and all writes with the incident lead. Never replay the request. |

Cancellation, agent failure or failed publication can leave missing or partial
evidence. Preserve the journal and inspect the actual pair before proceeding.

## 1. Validate changes and build on dev

- Require Azure Repos build validation for PRs into both protected branches. Use shared checks
  for locked dependencies, formatting, lint, typing, tests, coverage, startup and security.
  Keep PR jobs isolated from deployment credentials and release publication.
- After an approved merge, run the checks on the exact integrated `refs/heads/dev` commit.
  Build one Linux-compatible ZIP with verified runtime dependencies, the correct ZIP root
  and a non-sensitive build marker. Test the packaged application with Gunicorn serving
  `main:app` and run the [ZIP and SBOM check](../development/dependencies.md#check-a-release-zip)
  with the exact build ID. Retain its CycloneDX report alongside the manifest. Publish only
  after all required checks pass.
- Only a successful, trusted, non-PR `dev` build may supply a candidate. Bind the ZIP to a
  separate trusted manifest with repository and CI definition IDs, run ID, source ref, commit
  and Git tree SHAs, version, artifact name, UTC time, ZIP and lockfile SHA-256 values and
  links to test and scan evidence. Retain releases and rollback artifacts. Never deploy caches.

## 2. Reserve and validate staging

- Require [explicit build approval](#deploy-and-probe-staging-8c-and-8d) before deployment.
- Acquire one shared exclusive lock before any staging write. Bind the reservation to the
  candidate's repository, commit, build run and digest. Reject stale or superseded runs.
  Download by explicit run ID and verify the manifest and checksum. Pin retries to that same
  candidate. Missing, expired or invalid evidence stops the release. Never select “latest”.
- Use a staging-only identity to deploy the verified ZIP to the App Service staging slot on
  a slot-capable plan. Disable remote builds and automatic swaps. Isolate staging settings,
  data and jobs from production. Confirm production is unchanged.
- Verify startup, health, expected response content, assets where applicable and the exact
  build marker using safe, authenticated probes where needed, with bounded retries. Record
  results against the candidate. Block promotion if staging fails.

## 3. Revalidate on main

- Require a same-repository `dev` to `main` PR with a successful staging result for its exact
  source commit. Require a two-parent merge with a tree identical to the source tree. If
  the PR source changes, invalidate the previous result and qualify the new candidate.
- Trigger promotion only from protected `refs/heads/main`. Verify the completed PR, merge
  parents and Git tree against trusted metadata. Use the recorded PR source commit even if
  `dev` has advanced. The merge SHA and source SHA may differ. Verify the pinned build run,
  manifest, checksum and live staging identity again.
- Repeat the shared quality checks on the exact merged `main` commit in an isolated validation
  job with locked dependencies. Retest the existing package and staging health. Publish the
  results. Any failed check or mismatch blocks promotion. Do not rebuild, repackage, install
  dependencies in either slot or redeploy the application for promotion.

## 4. Approve, swap and recover

- Require explicit production approval outside editable YAML after revalidation. Present
  the merge and source commits, run ID, digest, test, coverage, security and staging results.
  Restrict production access to the authorized protected-`main` pipeline. Use least privilege,
  protected variables and workload identity federation where supported. Keep validation,
  staging and production permissions separate. Service connection changes require authorization.
- Immediately before swapping, verify lock ownership, release eligibility, approved artifact
  identity, staging health and the previous production identity. Stop on any discrepancy.
  Swap staging into production once. Record both identities and verify production health,
  critical routes and the expected build ID. Never deploy directly to production.
- If the swap outcome is unclear, inspect both slots before acting. Alert operators on failure.
  Under the approved recovery procedure, check schema compatibility and verify the previous
  known-good build in staging before swapping back. Otherwise use a retained verified release
  through staging when safe. Verify restored health and identity. Never reverse schema
  changes automatically.

## Lock lifetime and failure handling

Keep the same reservation continuously from before staging deployment through PR review,
`main` revalidation, approval, swap, production verification and any recovery. All writers
and rollback paths must honor it. New builds may run while staging is reserved. They must
wait to deploy. Only the matching promotion may continue the existing reservation.

Before enabling deployment, prove the lock spans jobs, pipeline runs and approval waits
without a gap or a second acquisition that blocks the matching promotion. A production-only
lock is insufficient. The cross-run mechanism and timeout values require administrator review.

Bound the wait for PR completion and approval. On cancellation, supersession, rejection,
timeout or failed validation before swap, leave production unchanged, invalidate the candidate
and release the reservation only after its writers have stopped. Block stale retries. If lock
ownership is lost or slot state is uncertain, stop writes and reconcile before resuming.

Test competing runs, a changed PR source, wrong commit/tree/hash, failed or missing builds,
unhealthy staging, failed `main` checks, expired approval, stale retries and safe rollback in
nonproduction. Changes to provenance, policies, permissions, deployment or recovery require
explicit maintainer review. Record Azure-side evidence separately from repository checks.
