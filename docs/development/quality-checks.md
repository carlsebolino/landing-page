# Run and troubleshoot quality checks

Run checks from the repository root after [setting up CPython 3.12 x64](setup.md).
Stop the local Flask server. On Windows, the VS Code task **Quality: Check All**
runs the same command as the PowerShell example.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe scripts/check.py all
```

**Linux or WSL**

```bash
.venv/bin/python scripts/check.py all
```

Expect exit 0 after `runtime`. The [local runner](../../scripts/check.py)
prints each check name and stops at the first failure. Replace `all` with
that name to investigate. Below, `python` means the project interpreter
shown above. The audit needs PyPI access and the runtime install needs
access to the pinned wheels.

## The eight checks in order

| Check | What must pass | First step on failure |
| --- | --- | --- |
| `format` | Ruff checks Python formatting without editing files. | Run `python -m ruff format --diff .` to preview the changes. |
| `lint` | Ruff checks imports, errors and the [configured rules](../../pyproject.toml). | Read the reported rule with `python -m ruff rule B006`, substituting the actual code. |
| `types` | Strict mypy checks the application, entry point, config, scripts and tests. | Run `python -m mypy` and trace the first incompatible value to its source. |
| `dependencies` | Both systems' runtime and development locks agree, installed development pins match this OS and `pip check` passes. | Compare declarations and locks with the revision. Repeat [locked setup](dependencies.md#install-a-reviewed-environment) if the environment is stale. |
| `secrets` | Gitleaks scans locally available Git history and a copy of tracked and nonignored untracked files. | Check that the scanner is installed. Investigate findings locally with [redaction](dependencies.md#check-source-for-secrets). Keep values out of logs and PRs. |
| `audit` | pip-audit returns complete results for this platform's runtime and development locks. Unapproved findings and expired exceptions block the run. | Distinguish an incomplete scan from an advisory. Follow the [audit procedure](dependencies.md#handle-a-blocked-audit). |
| `coverage` | Pytest passes and combined statement and branch coverage reaches 90%. | Read the first failure and missing lines in the terminal. Inspect `coverage.xml` and isolate a case with the [test guide](testing.md). |
| `runtime` | A temporary environment installs the hashed runtime lock, passes `pip check` and loads a clean application copy. Linux also checks Gunicorn. | Compare `startup` with `runtime`. If only the isolated check fails, inspect runtime dependencies, wheel access and imports of development tools. |

Coverage runs the suite once. The [coverage configuration](../../pyproject.toml)
measures application Python, including `main.py` and `config.py`, and omits
`scripts/`, `tests/` and `.venv/`. The runtime check produces no release ZIP.

## Reproduce a failure

For an incomplete audit, restore access to PyPI, then run these commands
one at a time. Expect a package count for each of the two sets before
running the full sequence again.

```text
python scripts/check.py audit
python scripts/check.py all
```

If access is still blocked, run individual checks for feedback and record
which ones you ran. A partial run leaves the full check unresolved. Keep
the first redacted failure and the retry result with the reviewed commit.

## Choose a faster check while editing

| Command | When to use it |
| --- | --- |
| `python scripts/check.py test` | Run pytest without coverage enforcement. For one feature, use [focused tests](testing.md#pick-a-starting-point). |
| `python scripts/check.py startup` | List Flask routes in the current environment. Expect five pages, health and static. This command does not start an HTTP server. |
| `python scripts/check.py maintenance` | Generate the advisory [maintenance report](dependencies.md#review-maintenance-signals) at `build/maintenance.json`. This runs separately from `all`. |

For Jinja edits, run **Jinja: Check Formatting** or `python scripts/format_templates.py`
separately from `all`. To apply formatting, run **Jinja: Format and Lint** and review
the [template changes](../features/jinja-formatting.md). Use the
[browser walkthrough](setup.md#check-the-five-pages) for interactions.

## Why local and PR results can differ

| Where it ran | What it examined |
| --- | --- |
| [Pre-commit](../../scripts/pre_commit.py) | Whole staged files, including size, whitespace, conflict markers, JSON/YAML syntax, Python checks and secret scanning. Inspect `git diff --cached`. |
| [Pre-push](../../scripts/pre_push.py) | Each distinct outgoing commit tip in a temporary checkout. The hook blocks any push targeting `dev` or `main`, including deletions. |
| Local `all` | Your current checkout. An unstaged fix can pass here while the staged or committed version still fails. |
| [PR validation](../operations/azure-pipelines.md) | The proposed merge. Once setup succeeds, [the reporting runner](../../scripts/pr_checks.py) attempts all eight checks and records failures in `summary.md`. |

Check the [hook configuration](setup.md#enable-pre-commit-checks) once per
clone. When a PR reports a case such as `test_chapter_12`, the suffix is a
report index. Run `python -m pytest -q tests/test_site.py::test_chapter`
locally to see the parameter values. If reports are missing, inspect the
proposed merge and environment setup before assuming pytest ran.
