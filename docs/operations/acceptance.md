# Release implementation and acceptance record

**18 December 2026 · Local review only. Keep rollout disabled.**
Of the [25 acceptance criteria](#acceptance-criteria-in-original-order),
8 are verified locally, 17 are unverified and 0 have a demonstrated failure.
The outstanding scenarios are 1, 3, 8–15 and 17–23. An expected rejection
counts as a passing test only when the unsafe action was actually blocked.

## Dedicated deployment environments on 18 December 2026

Windows CPython 3.12.10 on `dev-frontend` at
`73222d87bcafc8286277a021f3d115a659ebf90a` with local pipeline naming,
form compatibility, deployment YAML, access checker, test and guide changes.
Use `.\.venv\Scripts\python.exe` for `python` from the project root.

- `python -m pytest -q tests/test_production_checks.py tests/test_slot_preparation.py tests/test_release.py --tb=short`
  exited 0 with 271 passes, including rejection of the previous environment names.
- `python scripts/check.py all` exited 0 with all eight checks passing,
  531 tests, 98.48% application coverage and one pytest cache warning (WinError 5).

The Azure administrator still needs to verify the [dedicated environment IDs](azure-pipelines.md#register-the-four-definitions),
permissions, approvals and locks for `ttk-staging` and `ttk-production`.
No Azure configuration or acceptance status changed.

## PR and Dev form compatibility on 18 December 2026

Windows, CPython 3.12.10, `dev-frontend` at
`73222d87bcafc8286277a021f3d115a659ebf90a` with local pipeline naming and
Main changes plus PR and Dev filters, shared evidence, tests and guides.
Use `.\.venv\Scripts\python.exe` for `python` from the project root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_pr_checks.py::test_pr_pipeline tests/test_dev_build.py::test_dev_pipeline tests/test_release.py::test_pipeline_run_form_compatibility tests/test_release.py::test_ci_shell_diagnostics tests/test_release.py::test_pipelines_pin_download_and_protected_swap --tb=short` | Exit 1 with five failures before updating PR and Dev. Exit 0 with five passes afterward. |
| `python -m pytest -q tests/test_pr_checks.py tests/test_git_checks.py tests/test_validate_main_pr.py tests/test_branch_policies.py tests/test_dev_build.py tests/test_release.py --tb=short` | Exit 0, 350 passed. |
| `python scripts/check.py all` | Exit 0 with PyPI access. All eight checks passed with 529 tests, 98.48% application coverage and one pytest cache permission warning (WinError 5). |

Local tests checked all four YAML definitions and five templates. Git Bash
simulations verified command filtering and error propagation. The PR and Dev
changes are preventive. An Azure operator still needs to [check the run forms](azure-pipelines.md#if-the-run-form-reports-taskvariablerestrictions)
and observe automatic validation and CI in the sandbox. No live run or
acceptance status change occurred.

## Main form compatibility on 18 December 2026

Windows, CPython 3.12.10, `dev-frontend` at
`73222d87bcafc8286277a021f3d115a659ebf90a` with uncommitted pipeline naming
changes and the Main, evidence and PR YAML, tests and guides for this fix.
Use `.\.venv\Scripts\python.exe` for `python` from the project root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_release.py::test_pipelines_pin_download_and_protected_swap tests/test_release.py::test_main_shell_diagnostics tests/test_pr_checks.py::test_pr_pipeline --tb=short` | Exit 1 with three failures on the original YAML. Exit 0 with three passes after the change. |
| `python -m pytest -q tests/test_release.py tests/test_pr_checks.py tests/test_slot_preparation.py tests/test_dev_build.py tests/test_package.py --tb=short` | Exit 0, 307 passed, including a further setup failure case. |
| `python scripts/check.py all` | Exit 1 at the sandboxed PyPI audits. The network-enabled rerun exited 0. All eight checks passed with 527 tests, 98.48% application coverage and one pytest cache permission warning (WinError 5). |

Git Bash simulations checked the build ID outputs, blocked unexpected
variable commands and preserved failures. The Azure operator still needs
to [validate the expanded Main definition](azure-pipelines.md#if-the-run-form-reports-taskvariablerestrictions)
and check the run form without queuing a deployment. No Azure run or swap
was attempted. No acceptance status changed.

## Automatic staging and VPN reviews on 18 December 2026

Local Windows CPython 3.12.10 on `dev-frontend` at
`bfc1e869a9879be1279e0fb31c937653e852d42d` with uncommitted changes to
the hosted pipeline definitions, review template, scripts, tests and documentation.
Run the following from the project root with `.\.venv\Scripts\python.exe`
in place of `python`.

- `python -m pytest -q tests/test_release.py --tb=short` exited 0 with 186
  tests before adding the lost-response case. The follow-up
  `python -m pytest -q tests/test_release.py -k "swap_blocks_replacement or real_merge or review or manual_job" --tb=short`
  exited 0 with 30 tests.
- `python scripts/check.py all` initially exited 1 with 525 passing tests.
  The connection test assumed deployment was the last job. It now selects
  the deployment by name and checks the new template for connection access.
  `python -m pytest -q tests/test_slot_preparation.py -k service_connections --tb=short`
  exited 0. Pytest also reported a Windows cache permission warning.

- With `$env:PYTEST_ADDOPTS='-p no:cacheprovider'` in the test process,
  `python scripts/check.py all` exited 0. All eight checks passed, including
  the 9 runtime and 57 development package audits, 526 tests, 98.48%
  application coverage and isolated Flask startup.

For scenarios 12 and 17–23, record the linked Dev and staging runs, both
browser observations and the Azure decisions. Verify the exact
[trigger, timeline and group settings](azure-pipelines.md#connect-dev-to-staging-once)
in an authorized sandbox. Rehearse wrong versions, denied deployment access,
rejected and expired checks, concurrent runs and an uncertain swap. A reviewer
now checks live identity. Neither the deployment receipt nor swap command
response certifies website health. Earlier automated probe evidence is historical.
No Azure control or acceptance status was verified by the local changes.

## Release diagnostics on 17 December 2026

Local Windows CPython 3.12.10 on `dev-frontend` at
`6cd5997726681a1fcbe7f54f57fd36613d79b487` with uncommitted changes to the
release checks, publication template, tests and documentation. Use
`.\.venv\Scripts\python.exe` for `python` in the repository root.

| Command | Result |
| --- | --- |
| `python scripts/check.py all` | Exit 1 on the sandboxed PyPI audits. The network-enabled rerun exited 0. Both audits, 524 tests and isolated startup passed. Pytest reported a cache permission warning. |
| `python -m pytest -q tests/test_release.py -k diagnostics --tb=short` | Exit 0, 20 passed on the final code. An earlier fixture hit denied access during pytest temporary directory cleanup. Reusing the disposable candidate directory resolved it. |
| `python scripts/check.py coverage` | Exit 0 after adding two more identity cases. 526 tests passed and application coverage was 98.48%. |
| `python -m ruff format --check .`, `python -m ruff check .`, `python -m mypy` | Exit 0 after correcting initial lint findings. |

In a temporary directory with synthetic job variables and no staging
environment ID, `python -B -m scripts.release stage` exited 1 as expected.
The log and failed report both identified `missing STAGING_ENVIRONMENT_ID`.
This exercise does not establish the cause of any hosted failure.
An authorized operator still needs to verify [diagnostics](../features/release-diagnostics.md),
failure publication and successful artifact retention in a sandbox. No live
acceptance status changed.

## Staging form compatibility on 17 December 2026

Windows, CPython 3.12.10, `dev-frontend` at
`5d2846d8cfd9271d5bdfd3ff30b674bf6db193ea` with local changes to staging
YAML, release tests and operations guides. Use `.\.venv\Scripts\python.exe`
for `python` from the project root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_release.py::test_pipelines_pin_download_and_protected_swap tests/test_slot_preparation.py::test_service_connections_match_the_reviewed_deployment_jobs --tb=short` | Exit 1 with one failure against the original task. Exit 0 with two passes after removing the Staging variable restriction and filtering output. |
| `python scripts/check.py all` | Exit 0, all eight checks passed, 499 tests passed and 98.26% application coverage. Pytest reported a cache write warning (WinError 5). |

The reported form error names `target.settableVariables`. A Git Bash simulation
of the updated inline script kept numeric probe messages and discarded simulated
agent commands on both streams. Exit codes 0 and 17 from the stub produced
task exits 0 and 1 respectively. See the [restriction change](azure-pipelines.md).
The Azure operator still needs to verify the manual form loads the reviewed
dev revision. No Azure run or deployment was performed locally.

## Staging service connection on 17 December 2026

Windows, CPython 3.12.10, `dev-frontend` at
`8faabb2f723adc13dfa0a3540cce6cd0c2f7101c` with uncommitted staging YAML,
tests and operations guides. Use `.\.venv\Scripts\python.exe` for `python`
at the repository root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_release.py::test_pipelines_pin_download_and_protected_swap tests/test_slot_preparation.py::test_service_connections_match_the_reviewed_deployment_jobs --tb=short` | Exit 1 with two failures against the former connection name. Exit 0 with two passes after updating the staging task. |
| `python scripts/check.py all` | Exit 0, eight checks and 499 tests passed with 98.26% application coverage. Pytest reported a cache write warning (WinError 5). |

The checks confirm the service connection reference and task-level placement
of `target`. The Azure operator still needs to validate the expanded YAML,
investigate the reported editor warning and verify staging-only permissions.
No pipeline ran against Azure during these local checks.

## Merge query HTTP 201 on 16 December 2026

The reported hosted error was `Merge query failed (HTTP 201).` The POST
handler rejected the status before parsing the response. It now checks
for a unique PR on both HTTP 200 and 201. GET requests still require 200.

Windows, CPython 3.12.10, `dev-frontend` at
`db23f31b98dda548db6c3723c329374ffcc2c555` with local script, test and guide
changes. Use `.\.venv\Scripts\python.exe` for `python` at the repository root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_dev_build.py -k "member_can_approve_own_dev_pr or no_unique_completed_pr" --tb=short` | Before the fix, exit 1 with three HTTP 201 failures and five passes. After the fix, exit 0 with all eight passing. |
| `python scripts/check.py all` | Exit 0, eight checks passed, 499 tests passed and 98.26% application coverage. Pytest reported a cache write warning (WinError 5). |

The tests use simulated responses. The operator still needs to confirm the
actual response body passes validation in a fresh automatic dev build.

## Dev Build diagnostics on 16 December 2026

Windows, CPython 3.12.10, `dev-frontend` at
`705678742214b8282c94dddbbd83814381252b53` with uncommitted changes to the
Dev Build script, shared lookup, tests and [documentation](../features/dev-build-diagnostics.md).
Use `.\.venv\Scripts\python.exe` for `python` at the repository root.

| Command | Local result |
| --- | --- |
| `python -m pytest -q tests/test_dev_build.py tests/test_validate_main_pr.py tests/test_release.py --tb=short` | Exit 0, 275 passed with simulated Azure responses. |
| `python scripts/check.py all` | Exit 1 on Ruff SIM905, corrected with a literal list. Next exit 1 on incomplete sandbox audits. With PyPI access, exit 0 for all eight checks, 495 tests and 98.26% application coverage. Pytest reported a cache write warning (WinError 5). |

The Azure operator still needs to verify the first automatic run after a
reviewed squash merge. The original hosted failure remains undiagnosed.

## Basic hosted deployment on 16 December 2026

Windows x64, CPython 3.12.10, `dev-frontend` at
`fb2cc74b3a3d75a271b9856a50ee4a79cbe6a2ae` with uncommitted pipeline,
script, test and documentation changes. Cached GitHub `origin/main` at
`683b8415c5e030af0689beb8d75903b77c702f74` had the same pipeline and script
files before editing. No Azure Repos remote or exact local dev branch was
available. The administrator still owns the comparison with Azure Repos.

The [basic workflow](../features/azure-deployment.md) supersedes earlier setup
and activation instructions. The previous coordinator remains inactive.
Only maintainers can satisfy the required PR vote. The existing deployment
approval settings remain separate. The older dated records below describe
their own revisions. Scenario 13 remains open because PR authors can edit YAML.

Run from the project root using `.\.venv\Scripts\python.exe` for `python`.

| Command | Result |
| --- | --- |
| `python -m pytest -q tests/test_branch_policies.py tests/test_dev_build.py tests/test_git_checks.py --tb=short` | Exit 0, 89 passed. |
| `python -m pytest -q tests/test_pr_checks.py tests/test_git_checks.py tests/test_validate_main_pr.py tests/test_branch_policies.py tests/test_dev_build.py tests/test_package.py tests/test_release.py tests/test_production_checks.py tests/test_slot_preparation.py --tb=short` | First exit 1, 403 passed and 3 failed. Two invalid-context fixtures reached Git and the slot test expected the old job structure. After correcting the ID fixture, validating the commit format and updating job checks, exit 0 with 413 passed. |
| `python scripts/check.py all` | Exit 1 on incomplete PyPI audits in the sandbox. With network access, exit 0. Eight checks passed, including audits of 9 runtime and 57 development packages, 488 tests, 98.26% application coverage and isolated runtime startup. Pytest reported a cache write warning on Windows (WinError 5). |

The tests simulate Azure. No hosted Linux job, policy change, real approval
or deployment was performed. See [before activation](#before-activation).

## Member self-approval on 16 December 2026

Windows x64, CPython 3.12.10, `dev-frontend` at
`daa76b6e6480670fbecfe1a456ca52125fad6a80` with uncommitted PR validation,
policy checks, tests, a main pipeline display label and documentation.
This supersedes the earlier restriction on members approving their own PRs,
staging builds and swaps. Approval remains explicit at each step.

| Command | Result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_dev_build.py::test_member_can_approve_own_dev_pr --tb=short` | Exit 1 before the fix. The dev guard rejected an author vote credited to the group. |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_branch_policies.py tests/test_production_checks.py tests/test_release.py tests/test_slot_preparation.py tests/test_dev_build.py --tb=short` | Exit 0, 306 passed using offline fixtures. |
| `.\.venv\Scripts\python.exe scripts/check.py all` | Exit 0, 472 tests passed, 98.26% application coverage. Both audits and isolated startup passed. One pytest cache write warning (WinError 5). |

The [current reviewer rules](branch-governance.md#reviewer-decisions) supersede
the contributor-only PR vote recorded here. Deployment approval settings remain separate.

## Pipeline access review on 16 December 2026

Windows x64, CPython 3.12.10, `dev-frontend` at
`daa76b6e6480670fbecfe1a456ca52125fad6a80` plus uncommitted access checkers,
tests and guides. Pipeline YAML was unchanged. Run from the project root.

| Command | Result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_branch_policies.py tests/test_production_checks.py -x --tb=short` | Exit 1 before implementation. The old CLI rejected `--maintainer`. |
| `.\.venv\Scripts\python.exe -m pytest -q tests/test_branch_policies.py tests/test_production_checks.py tests/test_release.py tests/test_slot_preparation.py` | Exit 0, 264 passed. |
| `.\.venv\Scripts\python.exe scripts/check.py all` | Exit 1 at the incomplete PyPI audits. With network access, exit 0, 466 tests passed, 98.26% application coverage and isolated runtime passed. Pytest reported one cache write warning (WinError 5). |

The [sandbox access rehearsal](#before-activation) remains open.
No live permission or deployment evidence was collected.

## Phase 11J handoff

**16 December 2026 · Local rehearsal passed. Staging and production remain
on hold.** These checks cover the five-page Flask working tree on
`dev-frontend` at `b5bfaadf7057f2742b46e54200c796c6246b4a27` plus local
changes. They leave the historical 25-scenario record below unchanged.

### Tested source and design

Before these six documentation edits, 15 tracked files were modified and
25 files were untracked. The eight untracked application files are
`app/main/content.py`, `app/static/js/site.js` and six templates under
`app/templates/` (`home.html`, `story.html`, `voices.html`, `progress.html`,
`contribute.html` and `_missing_video.html`). The maintainer must include
these and the related tracked changes in the reviewed revision. HEAD alone
cannot reproduce the site. The Windows index was unchanged.

All 17 export files matched the separate temporary backup and Phase 11I
inventory by SHA-256. Inspection including hidden files found no extras
in the export folders. Preserve the originals until cleanup is authorized.
Keep a verified durable copy before deleting anything. The export README's
build instructions are obsolete. Use the [Flask guide](../../README.md#start-locally).

Phase 11I's local `phase-11i/review.html` compares all 14 states, including
the 390 and 768 px checks. Visible changes identify missing media, pending
interviews, sample data, inactive sign-in and preview-only contributions.
Minor text, control and edge rendering differences await design review.
11J changed no UI. Both local servers passed navigation through all five
defaults in the Windows browser with no console errors and Send disabled.

### Commands and results

Windows used the project environment. Ubuntu used a separate WSL clone
with all 114 working files copied over, both hooks marked executable and
`git add -- app config.py main.py` **in the disposable clone only** to meet
the package input checks. The 103 non-Markdown files matched byte for byte.
Their combined SHA-256 using the [Phase 10 method](#linux-verification) was
`7ab66ddb8a0a6ca04c36cf2cd489015c9c26f541defba2e778e61e60e4661fcb`.
The suites ran before the documentation edits. This is local evidence only.

From the project root, `python` means `.\.venv\Scripts\python.exe` on
Windows and `.venv/bin/python` on Ubuntu. Stop each server after review.

```text
python -m flask run
python -m pytest tests/test_app.py tests/test_site.py tests/test_package.py tests/test_pre_commit.py tests/test_dev_build.py tests/test_release.py
python scripts/check.py all
```

| Platform | Flask on 127.0.0.1:5173 | Focused tests | Full checks including startup and 90% coverage floor |
| --- | --- | --- | --- |
| Windows x64, Python 3.12.10 | Served all five pages. Stopped manually, exit 1. | 258 passed, exit 0 | 439 passed, 98.26%, exit 0. Pytest warned it could not write the node ID cache (WinError 5). |
| Ubuntu 24.04.3 x64, Python 3.12.3 | Served all five pages. Stopped with SIGTERM, exit 143. | 258 passed, exit 0 | 439 passed, 98.26%, exit 0. |

The Windows server required targeted termination after Ctrl+C and
Stop-Process did not stop it. WSL initially denied sandbox access. A first
shell invocation lost its output path and the temporary clone later became
unavailable. The successful run used direct Bash execution in a fresh
private home-directory clone, the [pip fallback](../development/setup.md#linux-setup),
locked development install and verified Gitleaks 8.30.1. Both platforms
passed source and local history scans. Audits covered nine runtime packages
each and 57 Windows or 56 Linux development packages.

### Linux ZIP evidence

The following [7A rehearsal](release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a)
commands exited 0. Here `$out` is the separate local `phase-11j/` evidence
folder beside `phase-11i/` in the project workspace. Its logs, probe and
inventory are outside the repository and absent from a fresh clone.

```bash
python -m scripts.package build build/phase11j.zip --build-id local-11j
python -m scripts.artifact build/phase11j.zip --build-id local-11j --output build/phase11j.cdx.json
python3.12 -m venv --without-pip build/probe
build/probe/bin/python -m scripts.package verify build/phase11j.zip --build-id local-11j
sha256sum build/phase11j.zip build/phase11j.cdx.json
build/probe/bin/python "$out/probe.py" build/phase11j.zip "$out/../phase-11i/inventory.json"
```

The same verify command with `--build-id wrong-id` exited 1 as expected.
Gitleaks passed and the CycloneDX inventory matched nine locked distributions.

| Local evidence | SHA-256 |
| --- | --- |
| `build/phase11j.zip` | `16a63266d85a7b02b64c130d0fa19d0e68d4c65a0625bedf64dd3881f217acc9` |
| `build/phase11j.cdx.json` | `2bc3d20aef910e9135439bb8541926af453b3333a490e54f379687449fd29ad7` |

Isolated Gunicorn served the five defaults and all 13 explicit selections
as HTML with the expected active links. Four invalid choices returned 404.
Home included `main[data-page="home"]`. Health returned 200,
`{"build":"local-11j"}` and `Cache-Control: no-store`. All ten static hashes
matched, including all eight original assets. The MP4 returned 206 and
the exact first 32 bytes of 19,073,708. The ZIP excluded all export paths.
See `zip.log`, `windows-{focused,all}.log` and `linux-{focused,all}.log`.

### Release decisions still open

| Owner | Evidence needed before rollout |
| --- | --- |
| Design, content and licensing owners | Accept the visible differences and confirm the [internal audience and direct asset rights](slot-preparation.md#confirm-the-internal-audience). |
| Application owner and operator | No remaining root JSON consumer was found in the application, scripts or tests. External clients, previous build ID, response and retained package are unknown. Resolve the [previous build check](release-runbook.md#check-the-previous-build), including a separate bootstrap decision for empty slots. |
| Maintainer and independent developer | Review the exact MP4 exception and complete revision. Repeat the [clean checkout](../development/setup.md#independent-checkout-walkthrough) and ZIP rehearsal independently. |
| Validation owner and pipeline administrator | Review all changes to validation. Prove target image, branch policies, access and slot controls in an authorized sandbox. |
| Release operator and swap approver | Use the [protected dev build](release-runbook.md#build-once-on-protected-dev-7b), validate it in staging and recheck the same pinned artifact after the approved main merge. Require external approval, verify both slots and freeze writers on uncertainty. |

No Azure connection, deployment or release approval occurred. Never promote
the local ZIP. The [earlier open decisions](#azure-decisions-still-open) still apply.

## Phase 10 handoff

**Review pending.** The source is the uncommitted `codex/restructure` tree
based on `ed70da1b94e351cca0209810222798adf5615e0a`. The base alone omits
the hooks and pipelines. There are 14 modified and 37 untracked files.
No commit, remote policy change, deployment or independent approval took place.

| Step | Deliverable | Who closes the remaining work |
| --- | --- | --- |
| 10A | [README](../../README.md), [agent instructions](../../AGENTS.md) and [detailed instructions](../agents/instructions.md) now point to the [setup walkthrough](../development/setup.md#independent-checkout-walkthrough), [dependency troubleshooting](../development/dependencies.md#handle-a-blocked-audit) and [operator responsibilities](release-runbook.md#administrator-setup-and-verification). | A second developer follows the walkthrough once a reviewed revision is available. |
| 10B | This record preserves section 15 in order. Each row identifies the evidence, its scope and the next owner. | Assign people to the roles below. Attach redacted, dated PR and run links before changing external results. |
| 10C | The commands, outcomes and decisions below distinguish local fixtures from required Azure evidence. These seven documentation files are the entire Phase 10 change. | Maintainer reviews the diff. Administrators rehearse the controls in a separately authorized sandbox. |

### Independent review

**Unverified.** No second developer or clean revision containing this work was
available. A fresh local clone plus a working-tree overlay can exercise setup,
but cannot establish that the reviewed commit includes every needed file.
The reviewer should record their name, date, full SHA, clean status before and
after setup, platform, command results, coverage, deviations and evidence link here.

### Windows verification

On 16 December, CPython 3.12.10 used the existing project environment.
The first full check stopped at incomplete PyPI audits. With network access
the runtime audit was still incomplete on the first retry. The separate
checks and final full run below passed without exceptions or changed pins.

```powershell
git rev-parse HEAD
git status --short --untracked-files=all
git ls-tree -r --name-only HEAD -- .githooks pipelines scripts/check.py
.\.venv\Scripts\python.exe scripts/check.py all
.\.venv\Scripts\python.exe scripts/check.py coverage
.\.venv\Scripts\python.exe scripts/check.py audit
.\.venv\Scripts\python.exe scripts/check.py runtime
.\.venv\Scripts\python.exe scripts/check.py all
```

The final run exited 0. Ruff checked 54 files for formatting, lint passed,
strict mypy passed on 44 files, and the locks and installed pins matched.
Gitleaks passed local history and current source. Audits covered 9 runtime
and 57 development packages. All 380 tests passed. Coverage was 95.45%
(37/38 statements and 5/6 branches, minimum 90%). Pytest warned that it
could not write the node ID cache. The separate coverage run passed without
that warning. Clean runtime installation, pip check and both Flask routes passed.

### Linux verification

On 16 December, Ubuntu 24.04.3 under WSL used CPython 3.12.3. A new local
clone of the base received all 76 tracked and nonignored working files before
the documentation edits. The 66 non-Markdown files matched Windows byte for
byte. Their combined SHA-256 was
`95983434ae537f733d5e400a97855fd1f9a8f8ec78b669be506bac570917b68e`
(sorted repository paths, each UTF-8 path followed by NUL and its binary SHA-256).
This identifies the tested input for review only.

Ubuntu lacked ensurepip. With `wheel` set to the verified CPython 3.12
pip 25.0.1 wheel, the [fallback setup](../development/setup.md#linux-setup)
and these checks succeeded in the disposable clone.

```bash
python3.12 -m venv --without-pip .venv
PYTHONPATH="$wheel" .venv/bin/python -m pip --isolated install --ignore-installed --no-index --no-deps "$wheel"
.venv/bin/python -m scripts.locks install dev
.venv/bin/python -m scripts.secret_scan install
.venv/bin/python scripts/check.py dependencies
chmod +x .githooks/pre-commit .githooks/pre-push
git config --local core.hooksPath .githooks
git hook run pre-commit
.venv/bin/python scripts/check.py all
.venv/bin/python -m scripts.package build build/phase7a.zip --build-id local-7a
python3.12 -m venv --without-pip build/probe
build/probe/bin/python -m scripts.package verify build/phase7a.zip --build-id local-7a
.venv/bin/python -m scripts.artifact build/phase7a.zip --build-id local-7a --output build/phase10.cdx.json
sha256sum build/phase7a.zip build/phase10.cdx.json
.venv/bin/python -m scripts.pr_checks build/phase10
```

The standard installer verified Gitleaks 8.30.1. A parallel download retry
timed out and ended with a broken pipe. No bytes from that retry were used.
Both runners passed all eight checks. Audits covered 9 runtime and 56
development packages. All 380 tests passed with 95.45% coverage. The empty
pre-commit invocation checked installation only. The suite exercised staged
content and rejected pushes in disposable repositories. The Flask test client
returned 200 at `/` and 503 at `/healthz` in the unpackaged checkout.

The local ZIP loaded the native extension and served both expected responses
under Gunicorn. As a negative control,
`build/probe/bin/python -m scripts.package verify build/phase7a.zip --build-id wrong-id`
exited 1 with an incorrect marker. A separate Gitleaks scan passed and
the inventory matched all nine locked distributions. The ZIP SHA-256 was
`6ad0a6932183a60e308c1bf801baea2e8e920662e4a761e8266beefdf7e69181`.
This was a local test package. It has no Azure release identity.

The Windows checkout retains the sanitized Linux `summary.md`, `tests.xml`
and `phase10.cdx.json` under ignored `build/phase10/`. The inventory SHA-256
is `c3794c16561fb366e441e0286a5c3ee0ffc57f10a56856837f685243b4bdece3`.
These local files will be absent from a fresh clone.

### Azure decisions still open

1. Confirm repository and project IDs, branch tips, effective permissions,
   group and sensitive-path reviewer rules and required builds using the [administrator guide](branch-governance.md).
   Record actual denials, successful PRs and expired validation results.
2. Follow the [current sandbox rehearsal](#before-activation) for definition,
   retention, approval, serialization and recovery evidence.

To undo Phase 10, reverse just the seven documentation changes above, including
this record. Preserve earlier uncommitted work and all release evidence.
No application, tooling, pipeline or Azure rollback is needed for this edit.
If using the separate `phase-10.patch`, run `git apply --reverse --check PATH`
from the repository root first. Only use `git apply --reverse PATH` after
reviewing the patch and confirming no later edits would be lost.

## Decisions and files

The [incremental plan](https://chatgpt.com/space/page_0c13bc73530081919b45286c26670f7a)
and [confirmed decisions](https://chatgpt.com/space/page_843c6e2767b081918b2d03300869b618)
move the single build to protected dev. Main verifies the recorded source, tree
and same ZIP after the reviewed merge. This keeps approval tied to the version
actually tested. A prepared ZIP works on Ubuntu. App Service compatibility is
still open. No application database, migrations, seeders or login exist.

| Phase | Repository changes and rationale |
| --- | --- |
| 1–4 | `pyproject.toml`, `scripts/check.py`, both requirements files, `locks/`, the audit and scanning modules and `.githooks/` share local checks. The staged hook is fast. Checking each outgoing tip costs more and needs PyPI. Local hooks can be bypassed. |
| 5–6 | `pipelines/pr.yml` and `scripts/pr_checks.py` report results from untrusted PR code. The hosted replacement uses `scripts/git_checks.py` and `scripts/validate_main_pr.py` in the PR checkout. `scripts/branch_policies.py` reviews exports only. |
| 7A–7B | `pipelines/dev.yml`, `scripts/dev_build.py`, `scripts/package.py` and `scripts/artifact.py` assemble and probe a Linux ZIP once. Bundled wheels avoid slot installs but tie the package to a compatible Python ABI and host. |
| 7C | Added `scripts/provenance.py`. Updated `scripts/dev_build.py`, `scripts/pr_checks.py` and `tests/test_dev_build.py` to retain redacted results from the existing eight checks. SHA-256 pins are small and auditable but require independent trusted storage. |
| 8A–8F | Added `pipelines/download.yml`, `pipelines/staging.yml`, `pipelines/main.yml`, `scripts/reservation.py`, `scripts/release.py` and `scripts/slots.py`. Updated `app/main/routes.py`, `scripts/package.py` and `tests/test_app.py` for package health. Extended `scripts/branch_policies.py` and `tests/test_branch_policies.py` for the additional main gate. |
| 9A–9D | `scripts/production_checks.py` reviews approval settings offline. `scripts/promotion.py` and the release modules bind approval evidence and swap results to the candidate. `tests/test_release.py` exercises expiry and recovery. One protected host keeps a SQLite record across approvals. Host loss requires manual reconciliation. |
| 10A–10C | See the [handoff](#phase-10-handoff) for the seven documentation changes. The existing architecture, branch governance and slot preparation guides remain the detailed references. |

Ruff combines formatting and lint, strict mypy checks interfaces and pytest
exercises behavior. Hashed pip locks preserve the existing package manager.
Gitleaks scans source and ZIPs, pip-audit checks advisories, and CycloneDX records
the packaged distributions. Scanners cannot establish provenance alone.
The [dependency guide](../development/dependencies.md) covers scanner failures,
lock review and independent exceptions.

## Earlier Linux and Windows evidence from 15 December

Follow [setup](../development/setup.md). Use the project interpreter in an
activated environment from a clean checkout. The full `all` check requires PyPI.
Use the [Linux ZIP rehearsal](release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a)
for the real Gunicorn probe. Never run a downloaded untrusted ZIP.

```text
python -m ruff format --check .
python -m ruff check .
python -m mypy
python -m pytest -q tests/test_dev_build.py tests/test_release.py
python scripts/check.py coverage
python scripts/check.py secrets
python scripts/check.py all
```

The Windows tests ran on CPython 3.12.10 in the uncommitted
`codex/restructure` tree based on `ed70da1b94e351cca0209810222798adf5615e0a`.
Ubuntu 24.04 used CPython 3.12.3, locked dependencies, verified Gitleaks and
a disposable Git fixture. Windows and both successful Linux suites ran
238 tests with 95.45% application coverage. The full Linux checks ran through
`scripts.pr_checks` in both build and revalidation. No real PR, approval,
cloud API call or deployment took place. The fixture IDs below are local only.

| Local evidence | Result |
| --- | --- |
| 801 · dev `5b2008eaedfe628c56c329b6f4b935112eb951c8` | All eight checks passed. Gitleaks, inventory, Gunicorn and both HTTP probes passed. |
| 803 · main `0b2cdefaa7504ddc2562629da8d58a0901cecd95` | Real two-parent Git fixture and second full test run. Same package retested. Azure metadata, slot calls and approval context simulated. |
| 802 · invalid `9ff981e048d8f49dea55d4c4eb79704160702461` | Ruff formatting failed. Assembly exited 1 and exposed no candidate. |
| ZIP SHA-256 | `0918d2a10b3bec5910f9aaae30cd18b7fd0d78752c0a4df29d554b13fe55a077` |
| Manifest SHA-256 | `1ca995184453e2594c072f2a2d13754192dc94b3ae2a463491ef82980907810f` |

Ignored local evidence in `build/release-rehearsal/` includes `manifest.json`,
`runtime.cdx.json`, `summary.md`, `tests.xml`, `main-summary.md` and
`main-tests.xml`. These reports describe the disposable snapshot before the
final documentation and additional policy export check. No fixture ZIP is
provided for deployment. The 8E export test passed separately on Windows.

## Phase 8B–8F follow-up on 15 December 2026

Windows CPython 3.12.10 on the same uncommitted branch and base. The 154
focused tests and all 315 tests passed. Application coverage was 95.45%.
The new evidence supplements the earlier Linux rehearsal. The current changes
still need Linux and Azure verification. No acceptance status changed.

| Step | Local evidence from [test_release.py](../../tests/test_release.py) |
| --- | --- |
| 8B | A second process invalidated the candidate. A competing writer remained blocked until reconciliation. Stale retries, timeouts, changed slot settings and missing ownership failed. |
| 8C | A changed ZIP under the reservation stopped the upload. Only the staging slot was targeted. The production marker was checked again after simulated deployment failures. |
| 8D | Unhealthy staging, a wrong marker and missing or failed deployment logs blocked the gate. The synthetic report omitted raw responses and logs. |
| 8E | A new source on a previously gated PR invalidated the pass and kept the reservation. Failed, canceled and unrelated staging runs were rejected. |
| 8F | A temporary Git repository supplied a real two-parent merge. The dev ref advanced after PR validation. The matching main job used one reservation, one package retest and zero builds. Wrong parent, strategy, digest and run evidence failed. |

The integration test simulated Azure metadata, slot operations, the nested
quality run and package startup. The commands below exercised the actual local
suite separately. They do not prove remote locking, log format, permissions,
required PR policy, artifact transfer or approval enforcement.

```powershell
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest -q tests/test_release.py tests/test_slot_preparation.py tests/test_branch_policies.py --tb=short
.\.venv\Scripts\python.exe scripts/check.py coverage
.\.venv\Scripts\python.exe scripts/check.py secrets
```

Before enabling [staging](release-runbook.md#deploy-and-probe-staging-8c-and-8d),
review the current protected IDs and shared lock.
To undo this follow-up, keep the definitions disabled and restore only the
8B–8F changes in `pipelines/staging.yml`, `pipelines/main.yml`, the reservation,
provenance, slots and release scripts, the release test and these two operations
documents. Preserve earlier uncommitted files. Never downgrade an active journal.

## Phase 9A recovery rehearsal on 15 December 2026

Windows CPython 3.12.10, uncommitted `codex/restructure` based on
`ed70da1b94e3`. **Pending maintainer review.** The [operator drill](release-runbook.md#rehearse-recovery-9a)
assigns notification and verification to the release operator, compatibility
to the application owner and swap-back approval to a separate release approver.

| Offline case in [test_release.py](../../tests/test_release.py) | Observed outcome |
| --- | --- |
| Staging failed for 701 | Production stayed on 700. Zero swaps. The reservation stayed active until invalidation, drainage and reconciliation. |
| Production health failed for 701 | After simulated approval and compatibility checks, one swap-back restored 700. The full production probe and staging marker check passed. A replay failed. |
| Unsafe or incomplete evidence | Missing or altered files, wrong identities, an unhealthy old slot and invalid decisions blocked swap-back. Retain ownership and plan a forward fix. |
| Response lost in either direction or restored health failed | The reservation remained active. A second write was blocked even when the slots had already switched. |

The previous ZIP was a temporary marker fixture. The tests used real hashes
and SQLite transactions with simulated slots and decisions. Named participants,
alert delivery, retention policy, live permissions and a sandbox drill remain
open. Repeat on Linux. No acceptance status changed.

```powershell
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest -q tests/test_release.py -k recovery --tb=short
.\.venv\Scripts\python.exe -m pytest -q tests/test_release.py tests/test_dev_build.py --tb=short
.\.venv\Scripts\python.exe scripts/check.py coverage
.\.venv\Scripts\python.exe scripts/check.py secrets
```

Ruff, mypy, 23 recovery cases and 153 combined release and build tests passed.
The initial coverage run caught a redaction assertion matching `777` inside a
valid manifest hash. The test now uses a distinctive marker and checks that the
failed production result is absent. The rerun passed all 337 tests with
95.45% application coverage. Gitleaks passed on local history and current source.

To undo 9A, restore only its changes in `scripts/provenance.py`,
`scripts/reservation.py`, `scripts/slots.py`, `tests/test_release.py`, the runbook
and this record. Preserve the earlier uncommitted work. Never change versions during a legacy reservation.

## Phase 9B–9D review on 15 December 2026

Windows CPython 3.12.10 on the uncommitted `codex/restructure` tree based on
`ed70da1b94e3`. **Pending maintainer review.** See the [administrator procedure](release-runbook.md#approval-and-recovery-drill-9a-through-9d).
The same eight local criteria remain verified. All 17 external criteria remain open.

| Step | Evidence and remaining work |
| --- | --- |
| 9B | The Flask factory, routes, configuration, requirements, locks and release definitions have no application database, migrations or seeds. Reassess at the first storage change. |
| 9C | [Configuration tests](../../tests/test_production_checks.py) checked the example and rejected unsafe settings. [Release tests](../../tests/test_release.py) rejected failing or inconsistent evidence, simulated rejection and expiry, and blocked wrong job identities. Production stayed on fixture build 700. An administrator must still demonstrate explicit approval, timeout, access restrictions and locking in Azure. |
| 9D | A temporary two-parent merge, staging run 801 and promotion run 901 used one reservation. The simulated swap put 701 in production and 700 in staging. No rebuild, installation or second deployment occurred. Changed reports, ineligible runs and mismatched ZIPs blocked the swap. Lost responses and unhealthy slots exercised the [9A procedure](release-runbook.md#rehearse-recovery-9a). |

The integration test simulated Azure, the nested checks, package startup and
slot probes. The report reader also accepted the previous Linux fixture's
238-test main reports. That check does not rerun Linux or establish the current
build's eligibility. Repeat on Linux and on separately authorized sandbox slots.
Retain the actual review, approval log, journal and swap outcome before rollout.

```powershell
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m mypy
.\.venv\Scripts\python.exe -m pytest -q tests/test_production_checks.py tests/test_release.py tests/test_slot_preparation.py --tb=short
.\.venv\Scripts\python.exe scripts/check.py coverage
.\.venv\Scripts\python.exe scripts/check.py secrets
```

Ruff formatting, lint, mypy, 191 focused tests and all 380 tests passed.
Application coverage was 95.45%. Gitleaks passed for local history and source.

To undo these changes, keep the definitions disabled and reconcile any active
reservation under the original coordinator version first. Restore only the
9B–9D edits in `pipelines/main.yml`, the release, reservation and slots scripts,
the release tests and both operations documents. Remove the new
`scripts/production_checks.py`, `scripts/promotion.py` and
`tests/test_production_checks.py` together. Preserve 9A and the earlier uncommitted work.

## Acceptance criteria in original order

Source wording from section 15 of [Create CI CD Prompt](https://chatgpt.com/c/6b202742-d850-83ec-bd08-7f7b9e1e1f7c).
Verified applies only to the environment and evidence shown. Unverified includes
partial local evidence where the criterion depends on a live control. Mark a
criterion **Failed** if the observed behavior contradicts it. Preserve the
failing run and retest link. Owners are roles awaiting assignment.

Windows refers to the [16 December working tree](#windows-verification) at
base `ed70da1b94e3`. Ubuntu 801–803 refer to the [15 December fixture commits](#earlier-linux-and-windows-evidence-from-15-december).
An arrow points to the environment still awaiting proof. No Azure run links
are available. Add the target SHA, run URL, date and reviewer to the relevant
row as evidence arrives.

| # | Original criterion | Status | Environment | Base or local run | Evidence and remaining action | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Incorrectly formatted code fails local and pipeline validation. | Unverified | Windows → Azure CI | [802](#earlier-linux-and-windows-evidence-from-15-december) and [ed70da1 + edits](#windows-verification) | [Formatting](../../tests/test_formatting.py) and [runner](../../tests/test_checks.py) rejected bad input. Linux fixture 802 stopped before packaging. Retain the failed Azure PR build and policy decision. | CI owner |
| 2 | Linting violations prevent successful validation. | Verified | Windows | [ed70da1 + edits](#windows-verification) | [Lint tests](../../tests/test_linting.py) rejected temporary violations. Keep a failing PR log for rollout. | Developer |
| 3 | Failing tests prevent pull request completion. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | [Runner tests](../../tests/test_checks.py) propagated an assertion failure. Capture blocked PR completion and the successful rerun after a fix. | Repos admin |
| 4 | Blocking dependency vulnerabilities prevent successful validation. | Verified | Windows | [ed70da1 + edits](#windows-verification) | [Audit tests](../../tests/test_dependencies.py) blocked a synthetic advisory and incomplete results. Both real locks passed on retry. Retain the equivalent CI failure. | Security owner |
| 5 | Dependency conflicts prevent successful validation. | Verified | Windows | [ed70da1 + edits](#windows-verification) | [Conflict fixture](../../tests/test_dependencies.py) made pip check fail. Capture the equivalent failed CI job. | Developer |
| 6 | Detected secrets prevent successful validation. | Verified | Windows | [ed70da1 + edits](#windows-verification) | [Synthetic secret](../../tests/test_dependencies.py) blocked plaintext and ZIP scans without disclosure. Retain redacted CI rejection. | Security owner |
| 7 | Pre-push hooks reject changes that fail mandatory quality checks. | Verified | Windows | [ed70da1 + edits](#windows-verification) | [Pre-push tests](../../tests/test_pre_push.py) blocked a failing non-HEAD tip on a disposable remote. Repeat after hook changes. | Developer |
| 8 | Direct pushes to dev and main are rejected by Azure Repos. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | [Local hook](../../tests/test_pre_push.py) blocked both refs. Capture server denials and unchanged tips for both with local hooks absent in the sandbox. | Repos admin |
| 9 | Valid feature branch pull requests into dev can be completed. | Unverified | Azure Repos | No Azure run | Complete a reviewed feature PR into dev. Save the PR, vote, successful build links and resulting commit. | Repos admin |
| 10 | Feature branch pull requests into main are blocked. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | [Source tests](../../tests/test_validate_main_pr.py) rejected a feature branch. Retain the source policy failure and denied completion. | Repos admin |
| 11 | Pull requests from unauthorized repositories into main are blocked. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | [Source tests](../../tests/test_validate_main_pr.py) rejected foreign and fork sources. Test a second repository and save denial evidence. | Repos admin |
| 12 | Valid dev to main pull requests can be completed. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | [Merge rehearsal](../../tests/test_release.py) checked the recorded source. Capture a passed staging gate, approved PR, ordered parents and equal trees. | Release owner |
| 13 | Changes to validation configurations cannot bypass mandatory policies. | Unverified | Windows → Azure Repos | [ed70da1 + edits](#windows-verification) | Deferred for the basic workflow. PRs can change their own YAML. Maintainers must review controls and administrators must restrict pipeline editing. | Validation owner |
| 14 | Pull request validation cannot trigger production deployment. | Unverified | Windows → Azure Pipelines | [ed70da1 + edits](#windows-verification) | [Isolation tests](../../tests/test_pr_checks.py) checked the definition. Save effective PR identity permissions, denied resource access and absence of deployments. | Pipeline admin |
| 15 | Failed release validation prevents artifact publication and deployment. | Unverified | Ubuntu 802 → Azure CI | [802](#earlier-linux-and-windows-evidence-from-15-december) | Formatting failed with exit 1 and no local candidate. Retain the failed run and empty artifact and deployment histories. | CI owner |
| 16 | A successful release generates exactly one deployable application build. | Verified | Ubuntu 801 and 803 | [801 and 803](#earlier-linux-and-windows-evidence-from-15-december) | One Linux ZIP with nine locked distributions. Main retested the same bytes. Recheck publication count in Azure. | CI owner |
| 17 | Staging receives the artifact generated by that release. | Unverified | Windows → App Service | [ed70da1 + edits](#windows-verification) | [Staging rehearsal](../../tests/test_release.py) supplied pinned bytes to a simulated writer. Match the real download digest, deployment ID and staging marker. | Slot operator |
| 18 | Failed staging validation prevents production deployment. | Unverified | Windows → App Service | [ed70da1 + edits](#windows-verification) | [Unhealthy slot](../../tests/test_release.py) blocked promotion locally. Save failed smoke evidence, unchanged production ID and zero swaps. | Slot operator |
| 19 | Production deployment cannot proceed without approval. | Unverified | Windows → Azure Pipelines | [ed70da1 + edits](#windows-verification) | The earlier profile rejected self-approval. The [current profile](../../tests/test_production_checks.py) allows member self-approval and rejects open access. Prove missing approval and unauthorized runs cannot dispatch a swap. | Release approver |
| 20 | Rejected or expired approvals leave production unchanged. | Unverified | Windows → Azure Pipelines | [ed70da1 + edits](#windows-verification) | [Rejection and expiry](../../tests/test_release.py) kept fixture 700 active. Retain both external decisions, no swap and unchanged health and ID. | Release approver |
| 21 | Concurrent releases cannot promote the wrong artifact. | Unverified | Windows → Azure Pipelines | [ed70da1 + edits](#windows-verification) | [Competing writers](../../tests/test_release.py) stayed blocked. Overlap two runs through review and approval. Match the staging report, shared lock history and final digest. | Release owner |
| 22 | Production receives the exact application version validated in staging. | Unverified | Windows → App Service | [ed70da1 + edits](#windows-verification) | [Swap simulation](../../tests/test_release.py) matched the staged ZIP and review. Compare the approved digest, staging ID and resulting production ID on sandbox slots. | Slot operator |
| 23 | Production health checks verify the deployed release. | Unverified | Windows → App Service | [ed70da1 + edits](#windows-verification) | [Post-swap tests](../../tests/test_release.py) checked both IDs and caught bad health. Save production root and health responses and the old marker in staging. | Slot operator |
| 24 | Rollback procedures are documented and validated where possible. | Verified | Windows 700 and 701 | [ed70da1 + edits](#windows-verification) | [Recovery drill](#phase-9a-recovery-rehearsal-on-15-december-2026) covered failed staging, unsafe decisions, lost responses and restoration. Run the independent operator drill on sandbox slots. | Recovery lead |
| 25 | No secrets are committed to version control or included in artifacts. | Verified | Windows and Ubuntu | [ed70da1 + edits, local-7a](#linux-verification) | Gitleaks passed available history, source and a separate scan of the local-7a ZIP. Repeat on full Azure history and each candidate. | Security owner |

## Before activation

The Azure administrator owns the [sandbox rollout](release-runbook.md#administrator-setup-and-verification).
A second developer owns the [independent checkout](../development/setup.md#independent-checkout-walkthrough).
Record real PRs, effective permissions, approval decisions, run IDs, digests
and both slot identities against the scenarios above.

1. Confirm exact Azure Repos refs, definition IDs, restricted groups, hosted
   agent access and [policy exports](branch-governance.md#check-policy-exports-offline).
   Deny direct pushes, PR access to deployment resources, contributor edits
   and unauthorized queues. Prove an incorrect ID blocks the relevant job.
2. Use a small feature PR to dev. Demonstrate maintainer self-vote, a peer
   vote, contributor-only rejection, approval reset on push and fresh builds
   after target updates. Prove a failing test blocks an approved PR.
3. Squash and stage that single successful ZIP. Check Home, health and
   unchanged production. Reject feature → main and a mismatched report.
   Verify source and merged trees on the approved Basic merge.
4. Rehearse rejection and expiry before a fresh approval. Overlap a staging
   write and promotion, replace the candidate during review and verify no
   wrong swap. Prove the approved ZIP arrives in production, retain the
   previous build and rehearse [recovery](release-runbook.md#rehearse-recovery-9a).
   Keep unresolved outcomes visible and pause both writers until reconciled.
