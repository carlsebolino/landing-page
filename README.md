# The Thread to Knowledge

A small Flask JSON service for CPython 3.12 x64 on Windows and Linux.
[`main.py`](main.py) exposes `main:app`. A local `GET /` returns
`{"name":"The Thread to Knowledge"}`. Expect HTTP 503 from `/healthz` until
the Linux package supplies its build marker.

## Start locally

In VS Code, choose **Terminal → Run Task… → Flask: Set Up Project** once, then
**Terminal → Run Task… → Flask: Run**. Open [the app](http://127.0.0.1:5173/).
For terminal setup, use [PowerShell](docs/development/setup.md#optional-powershell-setup-and-launch)
or [Bash](docs/development/setup.md#linux-setup). Before review run
`.\.venv\Scripts\python.exe scripts/check.py all` on Windows or
`.venv/bin/python scripts/check.py all` on Linux. The audit needs PyPI access.

## Develop and review

- [Windows setup](docs/development/setup.md) · [Linux setup](docs/development/setup.md#linux-setup)
- [Enable and test Git hooks](docs/development/setup.md#enable-pre-commit-checks)
- [Run all local quality checks](docs/development/setup.md#run-local-quality-checks)
- [Pull request validation and tamper tests](docs/operations/release-runbook.md#pull-request-build-validation-5b-and-5c)
- [Build once on dev and promote the same ZIP](docs/operations/release-runbook.md#build-once-on-protected-dev-7b)
- [Independent checkout walkthrough](docs/development/setup.md#independent-checkout-walkthrough)
- [Phase 10 handoff](docs/operations/acceptance.md) · [25 acceptance scenarios](docs/operations/acceptance.md#acceptance-criteria-in-original-order)
- [Manage dependencies, audit findings and release inventories](docs/development/dependencies.md)
- [Run or debug in VS Code](docs/development/setup.md#run-or-debug-in-vs-code)
- [Lint and format Python in VS Code](docs/development/setup.md#lint-and-format-python-in-vs-code)
- [Check Python types](docs/development/setup.md#check-python-types)
- [Lint and format Jinja in VS Code](docs/development/setup.md#lint-and-format-jinja-in-vs-code)
- [Application structure](docs/application/architecture.md)
- [Coding agent instructions](docs/agents/instructions.md)

## Release path

Open a feature PR into `dev`. Build once after merge. Reserve the slot pair
and test the ZIP in staging. Promote the recorded `dev` source through a
two-parent PR merge to `main`. Recheck that same ZIP before independent
approval, swap and health verification. Keep the reservation through recovery.

**Azure rollout remains unverified.** Administrators own the
[branch policies](docs/operations/branch-governance.md), [slot setup](docs/operations/slot-preparation.md)
and [release controls](docs/operations/release-runbook.md#administrator-setup-and-verification).
For a failed or uncertain swap, freeze writes and follow the
[recovery procedure](docs/operations/release-runbook.md#rehearse-recovery-9a).
