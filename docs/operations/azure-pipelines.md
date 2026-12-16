# Azure Pipelines from PR to production

Use this guide to trace a change through the reviewed pipeline definitions.
**Rollout remains on hold.** The [acceptance record](acceptance.md) lists
the evidence still needed before activation. The [release runbook](release-runbook.md)
covers administrator setup, sandbox rehearsals and recovery.

The key identifier is the successful **dev build run ID**. The protected
`dev` build creates one Linux ZIP. Staging deploys it and the `main` pipeline
retests it before a separate production decision. Keep the run ID,
source commit, tree and manifest digest together throughout the review.

## Who can run and approve

Use the project security group `ttk_contributor`. Members can view approved
pipelines and runs. Only **TTK Staging** allows a manual queue. Administrators
control definitions, settings and checks. See the [access review](../features/pipeline-access.md)
and [branch permissions](branch-governance.md#limit-access-to-this-repository-and-its-pipelines).
Members may approve their own PRs, staging builds and production swaps.
Each decision requires an explicit action. Group membership grants no direct
slot access. An administrator pins the group GUID as `TTK_CONTRIBUTOR_ID`
on dev and main so both can verify the author's vote.

## Find the right run

| Event | Definition and job | Result to inspect |
| --- | --- | --- |
| Active PR into `dev` or `main` | [pr.yml](../../pipelines/pr.yml) runs on the proposed merge through a target branch policy. | Sanitized pytest results in `tests.xml` and the eight check results in `summary.md`. No release package. |
| Approved merge into `dev` | [dev.yml](../../pipelines/dev.yml) runs `BuildDev` for individual CI on the protected branch. | The `dev-candidate` artifact from that exact run. |
| Authorized manual staging run on `dev` | [staging.yml](../../pipelines/staging.yml) runs `StageDev` on the protected pool with `thread-staging`. | Inspect the result inside `staging-smoke/staging-smoke.json` and confirm the reservation. A failed run may also publish a report. |
| PR from `dev` into `main` | Shared PR checks plus the independent guard, source check and [staging gate](release-runbook.md#gate-and-revalidate-the-promotion-8e-and-8f). | Require matching PR source, merge tree, staged run, reservation and live build identity. |
| Approved merge into `main` | [main.yml](../../pipelines/main.yml) runs `CheckMerge`, then `ConfirmStaging` in the Validate stage. | Inspect `main-validation` and `promotion-review/review.json` from the same run. |
| Production checks pass | The Production stage uses `Promote` with `thread-production` to recheck evidence, swap and verify both slots. | Inspect `swap-outcome/swap-outcome.json`, the run result and both slot identities. Treat any uncertain outcome as a recovery case. |

[download.yml](../../pipelines/download.yml) is a shared step template.
Staging and main use it to fetch `dev-candidate` by the selected project,
definition and `DEV_RUN`. It rejects failed and partially successful builds.

## Follow the evidence

1. **PR validation.** The [Azure Repos build policy](https://learn.microsoft.com/en-us/azure/devops/pipelines/repos/azure-repos-git?view=azure-devops#pr-triggers)
   queues the proposed merge even though `pr.yml` disables standalone
   triggers. The YAML runs the checkout's guard before installing development
   tools. An independent administrator-controlled guard is also required.
   Keep PR jobs isolated from deployment credentials and production resources.
2. **Build once.** [The dev builder](../../scripts/dev_build.py) verifies
   the completed PR and checkout, then runs shared checks, assembles, scans
   and starts the ZIP. A successful candidate contains `release.zip`,
   `runtime.cdx.json`, `tests.xml`, `summary.md` and `manifest.json`.
   The release manager checks the unsigned manifest against the
   [independent record](release-runbook.md#pin-the-candidate-7c).
3. **Approve and stage.** A member queues **TTK Staging** on `dev` with the
   pinned inputs. The requester or another member checks the build ID, commit
   and digest before approving on the `staging` environment. The coordinator reserves the slot pair
   before deployment. Check that staging serves Home and the candidate
   build ID, while production still serves the recorded previous build.
   Keep the reservation through review, approval, verification and recovery.
   See [slot preparation](slot-preparation.md) for isolation requirements.
4. **Recheck on main.** [The release validator](../../scripts/release.py)
   checks the two-parent merge and source tree, repeats the shared checks
   and verifies the ZIP before and after retesting. Successful validation
   adds `merge.json` alongside `tests.xml` and `summary.md`. The coordinator
   then ties this evidence to the completed PR and staged release.
5. **Review the swap.** Resource owners configure [approvals and checks](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/approvals?view=azure-devops)
   outside YAML. After main validation, require a separate `ttk_contributor`
   decision on both `production` and `thread-production`. Allow members to approve
   their own runs on both checks. The approver reviews the exact candidate and
   retained previous build. After the swap, production should report the
   candidate ID and staging the previous ID. See the
   [operator checklist](release-runbook.md#swap-and-verify-9d).

## When a run stops

| Observation | Next check |
| --- | --- |
| No PR build appears | Confirm the PR is active, the target is correct and the required [branch policies](branch-policies.md) point at the expected definitions. |
| No test report appears | Inspect checkout, guard and tool installation first. If setup succeeded, inspect the [quality checks](../development/quality-checks.md) and report publication steps. |
| No candidate or the wrong package | Confirm the protected dev definition, successful run, commit, tree and digest. Stop on a mismatch. Never substitute the latest artifact or rebuild on `main`. |
| Staging evidence is missing or stale | Ask the release operator to check the reservation, source SHA, run IDs, expiry and observed slot markers before continuing. |
| Swap response was lost or a slot reports the wrong ID | Freeze writes, retain the reservation and preserve redacted evidence. The operator follows [recovery](release-runbook.md#rehearse-recovery-9a) before any further action. |

## Rehearse locally

From the repository root with the [project environment](../development/setup.md),
run the relevant group. These tests use local fixtures and simulated cloud
operations. They cannot confirm live policy or deployment behavior.

```text
python -m pytest -q tests/test_pr_checks.py tests/test_pr_guard.py tests/test_validate_main_pr.py
python -m pytest -q tests/test_dev_build.py tests/test_package.py
python -m pytest -q tests/test_slot_preparation.py tests/test_production_checks.py tests/test_release.py
```

For a real local package process, follow the
[extracted Linux ZIP rehearsal](release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a).
Keep rehearsal artifacts separate from protected release candidates.
