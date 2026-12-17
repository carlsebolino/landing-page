# Diagnose staging and promotion failures

Release operators can identify the failed check without sharing credentials,
hostnames, response bodies or command arguments.

## How to use it

In **TTK Staging**, open **StageDev** and the first failed task. In
**Deploy the pinned ZIP and probe both slots**, look for a line like this.

```text
Release blocked - Production /healthz baseline failed (healthz HTTP 403).
```

Record the sanitized line, source commit, staging run ID and numeric Dev build
ID. Check the `failure` field in `staging-smoke/staging-smoke.json` when available.
If deployment and the production recheck both fail, `deploymentFailure` preserves
the earlier error. A failure before the script starts can leave no report.
Inspect checkout, artifact download and Azure sign-in in that order.

## What can go wrong

| Diagnostic | Next check |
| --- | --- |
| Staging run identity | Compare the named variable with the [definition and environment IDs](../operations/azure-pipelines.md). Queue a new manual run on protected dev. Job or stage retries fail the first-attempt check. |
| Release checkout or Dev candidate manifest.json | Confirm the checkout matches the Dev build and the downloaded `dev-candidate` contains the manifest. |
| Slot configuration or host validation | Require distinct bare DNS names and the approved app and resource group. |
| Production /healthz baseline | Check access from the hosted agent, HTTP 200, JSON, `Cache-Control: no-store` and a numeric build string distinct from the candidate. Keep access restrictions enabled. |
| Dev build lookup or Dev candidate verification | Check read permissions, successful run, exact source commit, manifest age and ZIP integrity. After a new merge, use the new Dev build ID. |
| Staging ZIP deployment or deployment log | Check the staging connection and the private deployment history. Establish what completed before another deployment. |
| Home and health | Verify Home HTML and the build marker on each slot. Production must retain its previous ID. |

For a main PR or promotion, check the latest successful staging report,
the two producing runs, source tree and ZIP. A mismatch blocks promotion.
For an uncertain swap or failed post-swap probe, pause both writers and follow
[recovery](../operations/release-runbook.md#rehearse-recovery-9a).
Never retry a swap blindly.

## How to verify it

Run `python -m pytest -q tests/test_release.py -k diagnostics` with the project
interpreter and Bash or Git for Windows. The [offline tests](../../tests/test_release.py)
exercise failure reports, redaction, exit status and missing files.
An authorized operator must check the hosted logs and artifact conditions in
an isolated sandbox before rollout. Verify success still publishes the full report.

## Where to change it

[Release checks](../../scripts/release.py) and [slot operations](../../scripts/slots.py)
use [shared diagnostics](../../scripts/diagnostics.py). Keep diagnostic labels
and reasons limited to reviewed text and numeric status codes. Check the
[staging filter](../../pipelines/staging.yml) and the
[publication template](../../pipelines/publish.yml) together.
