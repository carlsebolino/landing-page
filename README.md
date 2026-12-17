# The Thread to Knowledge

A Flask application for CPython 3.12 x64 on Windows and Linux.
[`main.py`](main.py) exposes `main:app`. A local `GET /` renders the Home page
as HTML. Expect HTTP 503 from `/healthz` until
the Linux package supplies its build marker.

## Start locally

In VS Code, choose **Terminal → Run Task… → Flask: Set Up Project** once, then
**Terminal → Run Task… → Flask: Run**. Open [the app](http://127.0.0.1:5173/).
For terminal setup, use [PowerShell](docs/development/setup.md#optional-powershell-setup-and-launch)
or [Bash](docs/development/setup.md#linux-setup). Before review run
`.\.venv\Scripts\python.exe scripts/check.py all` on Windows or
`.venv/bin/python scripts/check.py all` on Linux. The audit needs PyPI access.

With the project environment active, run `python -m flask run` from the
repository root. Stop it with **Ctrl+C** before running checks.

## Explore the site

| Screen | Example link | Selections, default first |
| --- | --- | --- |
| Home | [/](http://127.0.0.1:5173/) | Links to all four sections |
| The story | [/story?chapter=1](http://127.0.0.1:5173/story?chapter=1) | `1`, `2`, `3`, `4` |
| Domain voices | [/voices?domain=finance](http://127.0.0.1:5173/voices?domain=finance) | `finance`, `manufacturing`, `customer`, `lab-verification` |
| Progress | [/progress?view=pipeline](http://127.0.0.1:5173/progress?view=pipeline) | `workstreams`, `pipeline` |
| Contribute | [/contribute?type=idea](http://127.0.0.1:5173/contribute?type=idea) | `idea`, `pov`, `suggestion` |

Only chapter 1 has video. The interviews are pending and the progress figures
are examples. Contribute previews the fields for each choice. Sending is
disabled. The application has no login and saves or emails nothing.

Preview the [standalone 403 VPN notice](http://127.0.0.1:5173/static/403.html)
or [try a 404](http://127.0.0.1:5173/story?chapter=0).
See [HTTP errors](docs/features/http-errors.md) for the Azure access restriction page.

Edit [shared content](app/main/content.py) and [Jinja templates](app/templates/).
The [ZIP builder](docs/features/package-inputs.md) discovers files under `app/` from Git.
Flask serves [site.css](app/static/css/site.css), [site.js](app/static/js/site.js)
and eight original assets from [app/static/assets/](app/static/assets/).
The four fonts, logo, two posters and shared MP4 live in `fonts/`, `images/`
and `video/`. Anyone with site access can request those files directly.
Keep the site internal pending [audience and media review](docs/operations/slot-preparation.md#confirm-the-internal-audience).

The original design export, when present, is reference material. Its five
HTML files, `FrontEnd/`, root `assets/` and `_runtime/` stay outside the ZIP.
Use Flask for local viewing. No frontend build or export scripts are needed.

## Develop and review

**Follow the [required folder structure](docs/application/architecture.md#required-folder-structure).**
Check each destination before adding, moving or renaming a file. Keep
application code, tests, tooling, pipelines and documentation in their
designated folders. Fix misplaced files in your change before review.

**Document every new feature in the same PR.** Create a guide in
`docs/features/` using the [feature template and index](docs/features/README.md).
Review documentation on every change and update affected guides, examples
and links before requesting review.

Start with the [test guide](docs/development/testing.md) to choose a focused
command and see what each module verifies. Use the
[maintainer guide](docs/maintainers.md) for review and handoff, or
[AGENTS.md](AGENTS.md) for coding agents.

In the team space, see [developer onboarding](https://chatgpt.com/space/page_ca04feff83a88191858c0eb59c94127f)
and [Flask tests explained](https://chatgpt.com/space/page_aff4ad7d9480819196d360c907fb04fc).

| Task | Repository guide |
| --- | --- |
| Reproduce a failed check or understand the eight checks run before review | [Quality checks](docs/development/quality-checks.md) |
| Choose a PR target, check reviewer eligibility or diagnose a blocked merge | [Branch policies](docs/operations/branch-policies.md) |
| Trace a build from PR validation through staging and production review | [Azure Pipelines](docs/operations/azure-pipelines.md) |

### Setup and detailed procedures

- [Windows setup](docs/development/setup.md) · [Linux setup](docs/development/setup.md#linux-setup)
- [Enable and test Git hooks](docs/development/setup.md#enable-pre-commit-checks)
- [Run all local quality checks](docs/development/setup.md#run-local-quality-checks)
- [Pull request validation and reports](docs/operations/release-runbook.md#pull-request-build-validation-5b-and-5c)
- [Build once on dev and promote the same ZIP](docs/operations/release-runbook.md#build-once-on-protected-dev-7b)
- [Independent checkout walkthrough](docs/development/setup.md#independent-checkout-walkthrough)
- [Phase 11J handoff](docs/operations/acceptance.md#phase-11j-handoff) · [Phase 10 evidence](docs/operations/acceptance.md#phase-10-handoff) · [25 acceptance scenarios](docs/operations/acceptance.md#acceptance-criteria-in-original-order)
- [Manage dependencies, audit findings and release inventories](docs/development/dependencies.md)
- [Run or debug in VS Code](docs/development/setup.md#run-or-debug-in-vs-code)
- [Lint and format Python in VS Code](docs/development/setup.md#lint-and-format-python-in-vs-code)
- [Check Python types](docs/development/setup.md#check-python-types)
- [Set up Jinja in VS Code](docs/development/setup.md#lint-and-format-jinja-in-vs-code) · [Preview and apply template formatting](docs/features/jinja-formatting.md)
- [Application structure](docs/application/architecture.md)
- [Coding agent instructions](docs/agents/instructions.md)

## Release path

Follow the [basic Azure deployment guide](docs/features/azure-deployment.md).
One **TTK_PR_Checks** pipeline runs the eight checks on both branches.
Every PR requires a `TTK_Maintainers` vote. A maintainer can approve their
own PR. Squash into `dev`, build once and queue that run for staging.
Promote the staged commit through a Basic merge to `main`. Retest the same
ZIP and approve production separately. A replaced staging build blocks the swap.

**Azure rollout remains unverified.** Administrators own the
[branch policies](docs/operations/branch-governance.md), [slot setup](docs/operations/slot-preparation.md)
and [release controls](docs/operations/release-runbook.md#administrator-setup-and-verification).
For a failed or uncertain swap, freeze writes and follow the
[recovery procedure](docs/operations/release-runbook.md#rehearse-recovery-9a).
