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

The [setup task](../../.vscode/tasks.json) creates `.venv` if needed and installs
[requirements-dev.txt](../../requirements-dev.txt), including Flask, dotenv support, Ruff and djLint.
Run it again after either requirements file changes. It reuses the existing virtual environment.

The [workspace settings](../../.vscode/settings.json) format Python and Jinja files on save.
In Python files, **Ctrl+S** also applies safe Ruff fixes and organizes imports.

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

Ruff uses [pyproject.toml](../../pyproject.toml) for Python 3.12, an 88-character line length
and import sorting. Run both checks from the repository root without changing files.

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

To apply safe fixes and format files, run the following commands and review the changes.

```powershell
.\.venv\Scripts\python.exe -m ruff check --fix .
.\.venv\Scripts\python.exe -m ruff format .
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
already exists.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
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
