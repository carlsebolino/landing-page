# Basic Azure deployment

Developers and release operators use one dev ZIP from staging through production.
Start with the [administrator setup](../operations/release-runbook.md#administrator-setup-and-verification)
in an authorized sandbox. Azure enforcement is still unverified.

## How to use it

1. Open a feature PR into `dev`. Pass **TTK_PR_Checks**, resolve comments,
   obtain a maintainer vote and squash merge.
2. Wait for **TTK_Dev_Build** to start **TTK_Staging** automatically.
   Follow the [VPN checklist](vpn-release-checks.md) to approve deployment on `ttk-staging`
   and confirm both websites. No build number entry or ZIP upload is needed.
3. After staging succeeds, open dev → main. Obtain fresh checks and a
   maintainer vote. Complete by Basic merge. **TTK_Main_Promotion** retests
   the same ZIP. Review the evidence, approve `ttk-production` and the `InsightsEngineAzureServiceConnection` connection and
   follow the VPN prompts before and after the swap.

## What can go wrong

If **Confirm the completed dev PR and exact checkout** fails, use the
[Dev Build diagnostics](dev-build-diagnostics.md) to identify the failed check.

For a failed staging job, main PR evidence check or promotion, start with
[release diagnostics](release-diagnostics.md).

A stale report or replaced staging build blocks promotion. Stop and arrange
a fresh reviewed Dev build if necessary. If the swap result is uncertain,
pause both pipelines and follow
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
