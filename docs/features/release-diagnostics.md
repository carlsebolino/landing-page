# Diagnose staging and promotion failures

Release operators can identify the failed check without sharing credentials,
hostnames, response bodies or command arguments.

## How to use it

Check the first failed task. In **StageDev → Verify the Dev build and deploy
to staging**, look for a message such as
`Release blocked - Dev completion trigger failed (Dev and staging must use the same commit).`
Retain the run link and safe error message. A failure before Python starts
can leave no report. A deployment report alone cannot prove manual acceptance.

## What can go wrong

| Symptom | What to check |
| --- | --- |
| No automatic staging run | Confirm Dev succeeded on protected dev. Verify the exact resource source name and folder, default branch YAML and pipeline authorization. Never select a run manually. |
| Run identity or trigger mismatch | Check the named variable, definition and source commit. Only the triggering build qualifies. Job retries are blocked. |
| Invalid STAGING_HOST or PRODUCTION_HOST | In both deployment groups use distinct bare DNS names without `https://`, slashes, paths, ports or spaces. |
| Missing manifest or expired evidence | Check artifact retention, build read rights and evidence lifetime. Use a fresh reviewed Dev build after expiry. |
| Staging ZIP deployment or log failure | Have the administrator inspect deployment endpoint access, service connection scope and private logs. Verify the actual slot state before another write. |
| Waiting for review or browser 403 | Connect to the company VPN and follow the [review prompts](vpn-release-checks.md). Reject if either page stays inaccessible. Keep network restrictions enabled. |
| Staging VPN review failed | Check the successful run’s timeline, job token read rights and the single successful first attempt of CheckStaging. Old manual runs cannot qualify. |
| Reviewed build differs | Stop. Compare the validation output, downloaded staging report and approved run. Never override the ID. |
| Uncertain swap or failed final check | Freeze both writers and follow [recovery](../operations/release-runbook.md#rehearse-recovery-9a). Rejection cannot reverse a swap. |

## How to verify it

Run `python -m pytest -q tests/test_release.py -k diagnostics` with the project
interpreter and Bash or Git for Windows. To investigate a skipped test, run
`python -m pytest -q -rs tests/test_release.py::test_release_shell_diagnostics`.
On Windows the test looks for `bin/bash.exe` under the Git installation even
when the push hook finds Git in `mingw64/bin` or `mingw64/libexec/git-core`.
The [offline tests](../../tests/test_release.py)
exercise failure reports, redaction, exit status and missing files.
`test_ci_shell_diagnostics` and `test_main_shell_diagnostics` check the
[PR, Dev and Main output filters](../operations/azure-pipelines.md#if-the-run-form-reports-taskvariablerestrictions)
with simulated variable commands and setup failures.
An authorized operator must check the hosted logs and artifact conditions in
an isolated sandbox before rollout. Verify success still publishes the full report.

## Where to change it

[Release checks](../../scripts/release.py) and [slot operations](../../scripts/slots.py)
use [shared diagnostics](../../scripts/diagnostics.py). Keep diagnostic labels
and reasons limited to reviewed text and numeric status codes. Check the
[staging filter](../../pipelines/staging.yml), [evidence gate](../../pipelines/evidence.yml),
[Main review and swap](../../pipelines/main.yml) and the
[publication template](../../pipelines/publish.yml) together.
