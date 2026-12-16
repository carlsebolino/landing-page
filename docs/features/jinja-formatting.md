# Jinja formatting

After [VS Code setup](../development/setup.md#lint-and-format-jinja-in-vs-code),
save a Jinja template to format it with djLint. The project uses the Jinja profile,
two spaces per level and an 88-character line length.

## How to use it

Save open files before running a task from **Terminal → Run Task…**. For the
terminal equivalents, activate the project's `.venv` and run from the repository root.

| VS Code task | Terminal command | Result |
| --- | --- | --- |
| **Jinja: Check Formatting** | `python scripts/format_templates.py` | Preview the diff and lint findings without editing files. |
| **Jinja: Format and Lint** | `python scripts/format_templates.py --write` | Apply formatting, then check formatting and lint again. |

Both tasks search under `app/` for `.html` files in `templates/` folders and
for `.jinja`, `.jinja2` and `.j2` files. With no matches they print a message
and exit successfully. Review edits in **Source Control** and fix any remaining
lint findings by hand.

## What can go wrong

If VS Code shows **Restricted Mode**, [djLint](https://github.com/djlint/djlint-vscode#configuration-files)
skips the project configuration. Formatting may use four spaces or fail to run
on save. Check **Workspaces: Manage Workspace Trust** and only trust a checkout
whose contents you have reviewed.

If saving does nothing, check the language mode in the status bar. Select **Jinja HTML**
and run **Format Document With… → djLint**. If djLint is missing, check that both
recommended template extensions are enabled. If editor and task results differ,
check the djLint status bar item and reselect the project interpreter.

## How to verify it

Create a temporary `.j2` file under `app/templates/`, paste this sample and
press **Ctrl+S**.

```jinja
{% if title %}
<div>{{ title }}</div>
{% endif %}
```

The `<div>` should move two spaces to the right. **Format Document** should
leave it there. Remove the sample file after the check.
Run `python -m pytest -q tests/test_formatting.py` for the
[automated checks](../../tests/test_formatting.py) on disposable files.

## Where to change it

[Workspace settings](../../.vscode/settings.json) select Jinja HTML and djLint.
[Tasks](../../.vscode/tasks.json) call the [template runner](../../scripts/format_templates.py).
Edit [pyproject.toml](../../pyproject.toml) to change the shared formatting rules.
