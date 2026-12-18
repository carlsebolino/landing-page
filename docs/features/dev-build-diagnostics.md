# Diagnose Dev Build authorization failures

Maintainers can identify which Azure lookup or approval check stopped a
protected dev build before it created a ZIP.

## How to use it

Open the automatic **TTK_Dev_Build** for the completed squash PR. In
**BuildDev**, open **Confirm the completed dev PR and exact checkout**.
Read the diagnostic above the shell exit code. On success the log shows
`Confirmed completed dev PR for` followed by the build commit.

The merge query accepts HTTP 200 and 201. Both responses must identify
exactly one PR for the build commit. If you see `Merge query failed (HTTP 201).`,
check whether the run used an older revision of `scripts/dev_build.py`.
The separate PR details and policy requests still require HTTP 200.

If authorization passed, open the assembly task. Its
[output filter](../operations/azure-pipelines.md#if-the-run-form-reports-taskvariablerestrictions)
drops lines containing `#` to block Azure logging commands. Its diagnostic identifies
quality checks, ZIP creation, scanning and inventory, startup probes or
manifest generation. Use the first failed check to reproduce the issue
locally. A later deployment failure belongs in the
[release diagnostics guide](release-diagnostics.md).

## What can go wrong

| Example message | What to check |
| --- | --- |
| `CI context and checkout failed (missing VALIDATOR_PROJECT_ID).` | Check the variable name and availability in [TTK-Shared](../operations/azure-pipelines.md). |
| `Merge query found no PR for the build commit.` | Compare the run's source commit with the completed PR's merge commit on dev. Check that Azure returned exactly one match. |
| `PR details lookup failed (HTTP 401).` | Verify the job token mapping in the authorization step. Never print the token. |
| `Dev PR authorization failed (missing mergeStrategy).` | Check whether the completed PR explicitly records the squash strategy in `completionOptions`. |
| `PR votes do not confirm maintainer approval.` | Check the vote and its group attribution against `TTK_MAINTAINERS_ID`. |
| `Branch policy evaluation failed (HTTP 403).` | Have the administrator verify the job identity's access to read policy evaluations. |

Keep the run ID and sanitized diagnostic. Leave credentials and response bodies
out of logs. After a fix, verify a fresh automatic build from a reviewed squash
merge. The job rejects manual runs and retries.

## How to verify it

Run `python -m pytest -q tests/test_dev_build.py tests/test_validate_main_pr.py tests/test_release.py`
with the project interpreter. The [offline tests](../../tests/test_dev_build.py)
simulate Azure and check that failures leave no approval file. An operator
must verify the hosted result separately.

## Where to change it

See [Dev Build verification](../../scripts/dev_build.py), the
[diagnostic formatter](../../scripts/diagnostics.py), the
[shared Azure lookup](../../scripts/validate_main_pr.py) and the
[pipeline definition](../../pipelines/dev.yml).
