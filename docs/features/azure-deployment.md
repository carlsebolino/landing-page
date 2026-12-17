# Basic Azure deployment

Developers and release operators use one dev ZIP from staging through production.
Start with the [administrator setup](../operations/release-runbook.md#administrator-setup-and-verification)
in an authorized sandbox. Azure enforcement is still unverified.

## How to use it

1. Open a feature PR into `dev`. Wait for **TTK PR checks**, resolve comments
   and obtain a maintainer vote. Squash merge. Record the **TTK Dev build** ID.
2. Run **TTK Staging** on the same dev commit. For example, enter `701` as
   `devRun` for successful dev run 701. Approve staging and check Home and
   `/healthz` for build `701`. Production must be unchanged.
3. Open dev → main. Obtain fresh checks and a maintainer vote. Complete by
   Basic merge. **TTK Main promotion** retests the same ZIP. Review the
   evidence, approve both production checks and verify both slots.

## What can go wrong

If **Confirm the completed dev PR and exact checkout** fails, use the
[Dev Build diagnostics](dev-build-diagnostics.md) to identify the failed check.

For a failed staging job, main PR evidence check or promotion, start with
[release diagnostics](release-diagnostics.md).

A stale report or replaced staging build blocks promotion. Restage and validate
again. If the swap result is uncertain, pause both pipelines and follow
[recovery](../operations/release-runbook.md#rehearse-recovery-9a).

## How to verify it

```text
python -m pytest -q tests/test_pr_checks.py tests/test_branch_policies.py tests/test_dev_build.py tests/test_release.py
python scripts/check.py all
```

Expect passing offline fixtures and all eight checks. The administrator must
separately demonstrate [sandbox denials and approvals](../operations/acceptance.md#before-activation).

## Where to change it

See the [pipeline and variable map](../operations/azure-pipelines.md),
[release steps](../../scripts/release.py), [run verification](../../scripts/provenance.py)
and [release tests](../../tests/test_release.py).
