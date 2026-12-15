# Windows development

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
changes. See [dependency management](dependencies.md) for Linux and lock updates.

The [workspace settings](../../.vscode/settings.json) format Python and Jinja files on save.
In Python files, **Ctrl+S** also applies safe Ruff fixes and organizes imports.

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

## Run or debug in VS Code

Open the repository root in VS Code. Both options use `.venv\Scripts\python.exe` and
[`.flaskenv`](../../.flaskenv). You don't need to activate the environment or type a command.
Stop the running server before switching modes because both use the same port.

### Run without attaching the VS Code debugger

1. Choose **Terminal → Run Task… → Flask: Run**.
2. **Ctrl+click** the URL in the task output or open [http://127.0.0.1:5173/](http://127.0.0.1:5173/).
   The root route returns the project name as JSON.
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
`main.py` and `tests/` on Python 3.12. A type error exits with code 1. For example,
`[return-value]` means a returned value conflicts with the function's declared type.
Use Flask's test client to verify the actual response, since mypy cannot verify values
loaded into Flask's configuration at runtime.

Run the following regression test to confirm that an incorrect return type and missing
annotations both fail in a temporary example.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_type_checking.py
```

## Lint and format Jinja in VS Code

If you already set up the project, install the **Jinja** and **djLint** workspace
recommendations and rerun **Terminal → Run Task… → Flask: Set Up Project**. This installs
djLint in the existing `.venv`.

Open an HTML file in a `templates` folder or a file ending in `.jinja`, `.jinja2` or `.j2`.
The language mode in the status bar should say **Jinja HTML**. Press **Ctrl+S** to format
the file and **Ctrl+Shift+M** to see lint findings in **Problems**.

To process all matching templates under `app/`, save your work and choose
**Terminal → Run Task… → Jinja: Format and Lint**. The task exits successfully if there
are no templates yet. [djLint](https://djlint.com/docs/getting-started/) formats templates
using the Jinja profile in [pyproject.toml](../../pyproject.toml). Review the changes in
**Source Control** and fix any remaining lint findings by hand.

## Optional PowerShell setup and launch

If you prefer PowerShell, open it in the repository root. Skip the first command if `.venv`
already exists. Run each command only if the previous one succeeded.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m scripts.locks install dev
.\.venv\Scripts\python.exe -m scripts.secret_scan install
```

Run Flask from the repository root. The CLI reads [`.flaskenv`](../../.flaskenv)
for the `main:app` entry point, host and port. Keep secrets out of this file.

```powershell
.\.venv\Scripts\python.exe -m flask run
```

Open [http://127.0.0.1:5173/](http://127.0.0.1:5173/) to see the project name as JSON.
Press Ctrl+C to stop the server.

For local debugging with automatic reload, add `--debug`.

```powershell
.\.venv\Scripts\python.exe -m flask run --debug
```
