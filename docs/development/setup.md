# Local development

Use Git and CPython 3.12 x64. Run commands from the repository root. Keep Windows
and Linux checkouts separate, each with its own `.venv`. After setup,
[enable the Git hooks](#enable-pre-commit-checks) once per clone.

Before adding or moving files, follow the
[required folder structure](../application/architecture.md#required-folder-structure).
Keep the root free of loose feature files and duplicate folders. Run the
[path checks](../application/architecture.md#check-paths-before-handoff)
before opening a PR, including for new and renamed files.

Include a guide for every new feature in the same PR. Use the
[feature documentation template](../features/README.md#write-a-feature-guide)
and link the guide in the feature index. On every change, check for
[documentation that needs updating](../features/README.md#keep-documentation-current).

## Independent checkout walkthrough

The second developer should use a fresh clone of the reviewed revision.
Do not reuse an existing virtual environment, copy uncommitted files or
run a push. If the changes exist only in a working tree, record the missing
revision and leave sign-off open.

1. Run `git rev-parse HEAD` and `git status --short --untracked-files=all`.
   Match the full SHA to the review and require empty status. Check that
   `git ls-files .githooks pipelines scripts/check.py` lists both hooks,
   the four definitions and three YAML templates and the check runner.
2. Follow [PowerShell setup](#optional-powershell-setup-and-launch) or
   [Linux setup](#linux-setup). Expect matching installed pins and a clean
   `pip check`. Use the new environment's Python for the remaining commands.
3. Run `python -m flask run` and visit [the root](http://127.0.0.1:5173/).
   Expect HTTP 200 and the Home page with the configured project name in the title.
   Follow the [five-page walkthrough](#check-the-five-pages) and verify
   that all [package inputs](../../scripts/package.py) are tracked.
   [Health](http://127.0.0.1:5173/healthz) returns 503 in a source checkout.
   Stop with Ctrl+C. A packaged server must return 200 and the pinned ID.
4. [Enable both hooks](#enable-pre-commit-checks) in the new clone. Run
   `python -m pytest -q tests/test_pre_commit.py tests/test_pre_push.py`
   to exercise real staged blobs and rejected pushes in disposable fixtures.
   An empty hook invocation alone provides no evidence.
5. Run [all checks](#run-local-quality-checks). Expect exit 0, at least 90%
   application coverage, five page routes, `/healthz` and the static endpoint
   at startup. Recheck Git status.
   If a command fails, save the exit code and first redacted error, follow
   [troubleshooting](#troubleshooting-and-updates) and record the retry.
6. Add the reviewer, date, OS, Python version, SHA, commands, outcomes,
   coverage and redacted evidence link to the [handoff](../operations/acceptance.md#independent-review).
   Report missing steps even if a workaround succeeds.

## First-time setup in VS Code

Install Python 3.12 for Windows with **Add python.exe to PATH** enabled, then open VS Code.
If you just installed Python, restart VS Code so it picks up the change.

1. Choose **File → Open Folder…** and open the folder containing `main.py` and `.vscode`.
2. Open **Extensions** with **Ctrl+Shift+X**, search for `@recommended` and install the
   [workspace recommendations](../../.vscode/extensions.json) for **Python**, **Python Debugger**,
   **Ruff**, **Jinja** (`wholroyd.jinja`) and **djLint** (`monosans.djlint`).
3. Choose **Terminal → Run Task… → Flask: Set Up Project**. VS Code opens an output panel.
   You don't need to type any commands.
4. Wait for **Setup complete**. If VS Code asks you to select an interpreter, press
   **Ctrl+Shift+P**, choose **Python: Select Interpreter** and select
   `.venv\Scripts\python.exe`.
5. Choose **Terminal → Run Task… → Flask: Run** or [debug with F5](#debug-with-breakpoints).

The [setup task](../../.vscode/tasks.json) creates or reuses `.venv`, installs the
[Windows development lock](../../locks/windows-dev.txt) and verifies the Gitleaks archive
before installing it in the environment. Rerun setup when the lock or scanner version
changes. For a terminal-only setup, use the [PowerShell commands](#optional-powershell-setup-and-launch).

The [workspace settings](../../.vscode/settings.json) format Python and Jinja files on save.
In Python files, **Ctrl+S** also applies safe Ruff fixes and organizes imports.

## Linux setup

Use a Linux filesystem for the checkout, including in WSL. Check that Python has
`venv` and `ensurepip` support. On Ubuntu, the matching package is `python3.12-venv`.
Run each command only after the previous one succeeds.

```bash
python3.12 -m venv .venv
.venv/bin/python -m scripts.locks install dev
.venv/bin/python -m scripts.secret_scan install
.venv/bin/python scripts/check.py dependencies
```

For the rest of the guide, run `source .venv/bin/activate` in Bash or use
`.venv/bin/python` in place of `python`. Run `python -m flask run` to launch.

If `ensurepip` is missing, install the matching venv package or use a Python 3.12
installation that includes it. Recreate the environment before continuing.

If you cannot install system packages, you can bootstrap a fresh environment from
a trusted, verified `pip-*-py3-none-any.whl` bundled with CPython 3.12. Set
`wheel` to its absolute path, then resume at `scripts.locks install dev` above.

```bash
python3.12 -m venv --without-pip .venv
PYTHONPATH="${wheel:?Set wheel to the verified pip wheel}" .venv/bin/python -m pip \
    --isolated install --ignore-installed --no-index --no-deps "$wheel"
```

## Run local quality checks

After setup, choose **Terminal → Run Task… → Quality: Check All** or run this command
from the repository root.

```powershell
.\.venv\Scripts\python.exe scripts/check.py all
```

On Linux, use `.venv/bin/python scripts/check.py all`. The runner stops at the first
failure and returns the failing command's exit code. Replace `all` with an individual
check to investigate a failure.

| Check | What it verifies |
| --- | --- |
| `format`, `lint`, `types` | Ruff formatting, Ruff linting and strict mypy checks, respectively. |
| `dependencies` | Check all four locks, installed versions and compatibility with `pip check`. |
| `secrets` | Scan locally available Git history and current source with Gitleaks. |
| `audit` | Audit runtime and development locks against PyPI with pip-audit. |
| `maintenance` | Generate the advisory report separately from `all`. |
| `test` | Pytest discovery and execution without coverage enforcement. |
| `coverage` | The same tests with branch coverage, a terminal summary and `coverage.xml`. |
| `startup` | Flask loads `main:app` and lists routes. Linux also checks Gunicorn configuration and application loading. |
| `runtime` | Install the hashed runtime lock in a temporary environment, check dependencies and run startup on a clean copy of the application. |

`all` runs the tests once via `coverage` and checks startup via `runtime`. It needs
PyPI access for vulnerability data. A local wheel directory can support offline installation,
but an incomplete audit still fails. The command creates no release artifact.

The first application tests measured 91.67% combined statement and branch coverage.
The initial floor is 90%. Coverage measures application code, including `main.py` and
`config.py`, and excludes tests, check scripts and the virtual environment.
The Flask test client exercises the WSGI app without launching the local development server.

### Check the five pages

Start `python -m flask run` in the configured environment. Open
[Home](http://127.0.0.1:5173/) and use the navigation to visit each page.
Try every [selection](../../README.md#explore-the-site). Reload a selected
URL and check Back and Forward. An unknown selection should return 404.
Check the [VPN notice and recovery link](../features/http-errors.md#how-to-verify-it)
at desktop and mobile widths.

Check the distinct posters and seek in the video on Home and chapter 1.
Chapter 2 still says Live but has no recording. Check the pending interviews,
sample figures and disabled Send button. Switch contribution types using
dummy text with JavaScript on. The text should remain on screen and no
submission should occur. Stop Flask before running the focused tests.

```text
python -m pytest tests/test_app.py tests/test_site.py tests/test_package.py tests/test_pre_commit.py tests/test_dev_build.py tests/test_release.py
python scripts/check.py all
```

Check `git status --short --untracked-files=all`. A local render can use
untracked files that a fresh checkout lacks. The Linux package builder
rejects untracked, ignored or unstaged application inputs. Confirm the
reviewed revision includes all [application inputs](../features/package-inputs.md) before signing off.

### Rehearse release controls locally

Run `python -m pytest -q tests/test_dev_build.py tests/test_release.py` in the
project environment. The tests use temporary Git objects, retained staging reports
and simulated cloud operations. For a real Linux package and loopback server,
follow [the ZIP rehearsal](../operations/release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a).
No cloud account is needed. A local checkout normally has no build marker, so
use `/` to check local availability. Packaged builds also check `/healthz`.

## Enable pre-commit checks

Run `git config --show-origin --get core.hooksPath`. If it already reports
`.githooks`, both hooks are configured. If it prints nothing, check `.git/hooks`
for active hooks. Preserve any custom hooks and coordinate with their owner before
changing the path. An empty configuration with only sample hooks, or a stale path
to a missing `.husky/_` folder, can use the commands below.

On Linux, run `chmod +x .githooks/pre-commit .githooks/pre-push` first if needed.
Stage your intended changes before testing. An empty index diff checks no files.

```text
git config --local core.hooksPath .githooks
git config --show-origin --get core.hooksPath
git hook run pre-commit
```

The [hook](../../.githooks/pre-commit) runs [staged checks](../../scripts/pre_commit.py)
on a temporary copy of added, modified and renamed files. It checks whole staged
files, leaves partial edits intact and reports elapsed time. Each file may be up to
1 MiB. Gitleaks scans the staged contents. Text files must have no trailing spaces,
tabs or conflict markers and nonempty files must end with one newline. The hook
also parses JSON and YAML and checks Python formatting and lint with Ruff.

Fix reported issues, stage the intended edits and rerun the hook. Restore the
previous local hooks path to undo installation, or run
`git config --local --unset core.hooksPath` if none was set.

## Pre-push checks

The same hooks path enables [pre-push](../../.githooks/pre-push). A push that
updates or deletes `dev` or `main` is blocked in full, even if it also targets
other branches. Push a feature branch and open a pull request instead.

For each distinct outgoing commit, [the hook](../../scripts/pre_push.py) runs
`python scripts/check.py all` in a temporary checkout with the project interpreter.
This requires PyPI access. A failure blocks the push. Uncommitted fixes stay in
your working tree, so commit the fix and retry with the corrected branch tip.

### Check the current commit without pushing

Git supplies updates on standard input. An empty input checks no commits.
These examples simulate a new feature branch at `HEAD` without contacting a Git
remote or creating a branch. Expect `Checking outgoing commit` followed by the
full checks. Use only commits you trust because the runner executes their code.

**Windows PowerShell**

```powershell
$tip = git rev-parse --verify HEAD
$record = [System.IO.Path]::GetTempFileName()
try {
    $update = "HEAD $tip refs/heads/feature/check $('0' * $tip.Length)`n"
    [System.IO.File]::WriteAllText($record, $update)
    git hook run --to-stdin="$record" pre-push
} finally {
    Remove-Item -LiteralPath $record
}
```

**Linux Bash**

```bash
tip=$(git rev-parse --verify HEAD)
printf 'HEAD %s refs/heads/feature/check %s\n' "$tip" "${tip//?/0}" | .githooks/pre-push
```

### Troubleshooting and updates

| Symptom | Action |
| --- | --- |
| Git skips a hook | Recheck the effective hooks path and executable permissions. Keep the LF line endings specified in `.gitattributes`. |
| Project Python or Gitleaks is missing | Rerun setup for this checkout. Both hooks look for Python inside `.venv`. |
| A lock is stale | Check that the declarations and both platforms' locks came from the same revision. Restore the matching files and rerun the dependency check. |
| A staged check fails after editing | Inspect `git diff --cached` locally, stage the corrected lines and rerun `git hook run pre-commit`. Keep possible secrets out of logs. |
| The audit is incomplete | Restore PyPI access and rerun the check. See [blocked audits](dependencies.md#handle-a-blocked-audit). |
| A protected destination blocks the push | Check every destination in the push. Remove protected destinations and open a PR from a feature branch. |

Hook code updates with the checkout. After a reviewed lock or scanner change,
rerun the two install commands and the dependency check for your platform.
Check the scanner version with `.\.venv\Scripts\gitleaks.exe version` on Windows
or `.venv/bin/gitleaks version` on Linux. Repeat the staged and committed checks.
For a tool version change, follow the
[lock update procedure](dependencies.md#update-a-dependency). For Gitleaks,
review the version and both archive hashes in [the installer](../../scripts/secret_scan.py)
together. Stop on a checksum mismatch.

### What the server must enforce

Developers can disable or edit local hooks. Azure Repos must independently protect
`dev` and `main` against direct and force pushes, deletion and unauthorized bypass.
Require a `TTK_Maintainers` vote, resolved comments and fresh TTK PR checks.
A maintainer may explicitly approve their own PR. Check the
[reviewer rules](../operations/branch-governance.md#reviewer-decisions).
Only same-repository dev can promote to main with matching staging evidence.
See the [release safeguards](../operations/release-runbook.md).

## Run or debug in VS Code

Open the repository root in VS Code. Both options use `.venv\Scripts\python.exe` and
[`.flaskenv`](../../.flaskenv). You don't need to activate the environment or type a command.
Stop the running server before switching modes because both use the same port.

### Run without attaching the VS Code debugger

1. Choose **Terminal → Run Task… → Flask: Run**.
2. **Ctrl+click** the URL in the task output or open [http://127.0.0.1:5173/](http://127.0.0.1:5173/).
   The root route renders the Home page as HTML.
3. To stop, choose **Terminal → Terminate Task…** and select **Flask: Run** if prompted.

The [run task](../../.vscode/tasks.json) reads the app, host and port from `.flaskenv`.
It enables Flask's local debug mode and automatic reload.

### Debug with breakpoints

1. Open [app/main/routes.py](../../app/main/routes.py) and click beside the line number of
   the `return` statement in `index()` to set a breakpoint.
2. Open **Run and Debug** with **Ctrl+Shift+D**, select **Flask: Debug** and press **F5**.
3. Open or refresh the local URL to hit the breakpoint. Press **F5** to continue.
4. Use **Ctrl+Shift+F5** to restart after editing Python code, or **Shift+F5** to stop.

The [debug configuration](../../.vscode/launch.json) enables debug mode for this session only.
It disables Flask's built-in debugger and reloader so VS Code controls breakpoints and restarts.

## Lint and format Python in VS Code

Save your work and choose **Terminal → Run Task… → Ruff: Fix and Format** to clean up
Python files across the project in one step. Review edits in **Source Control** and check
the task output for issues that need manual fixes.

| Task | What it does | Changes files? |
| --- | --- | --- |
| **Ruff: Fix and Format** | Applies safe fixes, formats files, then checks for remaining lint issues. | Yes |
| **Ruff: Lint** | Reports lint issues, including unsorted imports. | No |
| **Ruff: Check Formatting** | Lists files that need formatting. | No |
| **Ruff: Fix Lint Issues** | Applies safe fixes and reports issues that still need attention. | Yes |
| **Ruff: Format** | Formats files across the project. | Yes |

If VS Code cannot find Python or Ruff, rerun **Flask: Set Up Project**.

### Optional PowerShell commands

Ruff uses [pyproject.toml](../../pyproject.toml) for Python 3.12 and an 88-character
line length. Run both checks from the repository root without changing source files.

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

`ruff check .` exits with code 1 on lint violations. Each finding includes a location and
rule code. For example, run `.\.venv\Scripts\python.exe -m ruff rule B006` to learn why
a mutable default argument can cause bugs. Review any remaining findings after applying
safe fixes.

`ruff format --check .` exits with code 0 when formatting passes and 1 when files need
formatting. It leaves source files unchanged. Use `ruff format .` to apply formatting
only, then review the diff and repeat the check.

To apply both safe lint fixes and formatting, run the following commands.

```powershell
.\.venv\Scripts\python.exe -m ruff check --fix .
.\.venv\Scripts\python.exe -m ruff format .
```

### Lint rules and verification

The project extends Ruff's defaults with error and import checks (`E4`, `E7`, `E9`, `F`,
`I`), common mistakes (`B`), Python modernization (`UP`) and security checks (`S`).
`C901` flags functions with cyclomatic complexity above 10 for refactoring.

The Blueprint must exist before its routes are imported (`E402`). The formatting test
and check scripts invoke controlled commands without a shell (`S603`). These
exceptions apply only at the relevant calls. Pytest assertions are allowed in test
modules (`S101`). Application code must use explicit checks for required configuration.

Run the regression tests from the repository root. They check that Ruff reports the
expected violations without changing temporary files. The formatting test also verifies
that an explicit format fixes its sample.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_formatting.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_linting.py
```

## Check Python types

Choose **Terminal → Run Task… → mypy: Check Types** in VS Code, or run the equivalent
command from the repository root. If mypy is missing, rerun **Flask: Set Up Project**.

```powershell
.\.venv\Scripts\python.exe -m mypy
```

[pyproject.toml](../../pyproject.toml) enables strict checking for `app/`, `config.py`,
`main.py`, `scripts/` and `tests/` on Python 3.12. A type error exits with code 1. For example,
`[return-value]` means a returned value conflicts with the function's declared type.
Use Flask's test client to verify the actual response, since mypy cannot verify values
loaded into Flask's configuration at runtime.

Run the following regression test to confirm that an incorrect return type and missing
annotations both fail in a temporary example.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_type_checking.py
```

## Lint and format Jinja in VS Code

1. Open the repository root and install **Python**, **Jinja** and **djLint** from the
   [workspace recommendations](../../.vscode/extensions.json). Complete the
   [Windows setup](#first-time-setup-in-vs-code) or [Linux setup](#linux-setup).
2. Run **Python: Select Interpreter** from the Command Palette and select
   `.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on Linux or WSL.
   The [djLint extension](https://github.com/djlint/djlint-vscode#which-djlint-is-used)
   can then use the same version as the project tasks.
3. Open [home.html](../../app/templates/home.html). Check for **Jinja HTML** in the
   status bar. **Shift+Alt+F** on Windows runs **Format Document**. **Ctrl+S** formats
   the whole file. Open **Problems** with **Ctrl+Shift+M** to see lint findings.

For a read-only preview, choose **Terminal → Run Task… → Jinja: Check Formatting**.
See [Jinja formatting](../features/jinja-formatting.md) for the write task, terminal
commands, a format-on-save example and help with Restricted Mode.

## Optional PowerShell setup and launch

If you prefer PowerShell, open it in the repository root. Skip the first command if `.venv`
already exists. Run each command only if the previous one succeeded.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m scripts.locks install dev
.\.venv\Scripts\python.exe -m scripts.secret_scan install
.\.venv\Scripts\python.exe scripts/check.py dependencies
```

Run Flask from the repository root. The CLI reads [`.flaskenv`](../../.flaskenv)
for the `main:app` entry point, host and port. Keep secrets out of this file.

```powershell
.\.venv\Scripts\python.exe -m flask run
```

Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/) to see the Home page.
Press Ctrl+C to stop the server.

For local debugging with automatic reload, add `--debug`.

```powershell
.\.venv\Scripts\python.exe -m flask run --debug
```
