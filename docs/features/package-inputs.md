# Adding files to the deployment ZIP

Developers can add application files without updating a list in the builder.

## How to use it

Follow the [folder conventions](../application/architecture.md#required-folder-structure).
For example, add a template under `app/templates/` and an illustration under
`app/static/assets/images/`. Reference them from the application and include
both in the reviewed Git change. Files under `app/static/` are directly
accessible to anyone who can reach the site.

Assembly and verification use Git’s index for `main.py`, `config.py` and
regular files below `app/`. The two root files and `app/__init__.py` must
exist. Files outside these locations stay out of the application payload.
The builder adds the locked dependencies and build marker separately.

## What can go wrong

Untracked, ignored or unstaged inputs can make a local preview differ from
the reviewed ZIP. Inspect `git status --short --ignored -- app main.py config.py`
and review the index before staging intended files. Python cache bytecode
under `__pycache__/` is ignored when untracked. Keep links, hidden files,
bytecode and local configuration out of the index. Existing Git hook limits
and secret scanning still apply.

## How to verify it

Run `python -m pytest -q tests/test_package.py tests/test_dev_build.py tests/test_release.py`.
The [ZIP tests](../../tests/test_package.py) add a nested template and a new
image in a disposable checkout and check their extracted bytes. Follow the
[Linux rehearsal](../operations/release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a)
for a real installation and HTTP checks of every packaged static file.

## Where to change it

See `application_files()` and `check_static()` in the
[builder](../../scripts/package.py) and the pinned checkout check in
[dev_build.py](../../scripts/dev_build.py). Keep the [development setup](../development/setup.md)
and [test guide](../development/testing.md) aligned with changes.
