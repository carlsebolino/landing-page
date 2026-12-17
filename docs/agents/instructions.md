# The Thread to Knowledge

Read and follow the [required folder structure](../application/architecture.md#required-folder-structure) and
[development setup](../development/setup.md) before editing. Inspect `git status` and preserve user work.

## Project scope

- Keep one Flask application factory in `app/__init__.py`. Use feature Blueprints and keep
  configuration in `config.py`. Declare runtime dependencies in `requirements.txt` and
  development tools in `requirements-dev.txt`. Use Ruff for Python linting and formatting.
- Keep local development simple. Add UI, build tooling, databases, authentication or deployment
  infrastructure only when explicitly requested and approved. Never implement custom authentication.
- Keep secrets out of source control. Do not request credentials or connect to Azure.
- Follow the [dependency guide](../development/dependencies.md). Install from the platform
  locks. Regenerate them only for a reviewed dependency change. Keep findings visible and
  never approve your own security exception.
- Make focused changes. Follow the user's instructions about verification and report exactly
  what ran, what remains unverified and any manual follow-up.
- Do not commit, push, merge, rewrite history, change protected settings or provision resources
  without explicit authorization.

## Work on a change

1. From the repository root, run `git rev-parse HEAD` and
   `git status --short --untracked-files=all`. Check staged and unstaged
   changes separately. Preserve unrelated edits and the user's staging choices.
   Match each planned path to its documented location before writing.
   If a path falls outside the layout, flag it for review and continue
   work that fits the existing structure. Never create a parallel tree.
2. Trace the behavior before editing. For a page, start with
   [routes](../../app/main/routes.py), [content](../../app/main/content.py)
   and the matching [template](../../app/templates/). Keep the server-rendered
   links working. Check [site.js](../../app/static/js/site.js) for history,
   panel replacement and local contribution type switching. Contribute is a
   preview. It has no submission endpoint.
3. For new templates or static assets, inspect `application_files()` in
   [package.py](../../scripts/package.py) and the [package tests](../../tests/test_package.py).
   Report untracked or unstaged inputs that prevent assembly. A successful
   local render alone cannot establish what ships.
4. Use the checkout's CPython 3.12 environment. Substitute
   `.\.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on Linux
   for `python`. For page changes, start with
   `python -m pytest -q tests/test_app.py tests/test_site.py`.
   Choose other checks from the [test guide](../development/testing.md).
   Use the [browser walkthrough](../development/setup.md#check-the-five-pages)
   for interactions. Run `python scripts/check.py all` before review and
   report any blocked step. The audit requires PyPI access.
5. Document every new feature in `docs/features/<feature-name>.md` using
   the [template and index](../features/README.md). Include the guide with
   the implementation. For every change, search for references to affected
   behavior, commands and paths. Update existing guides and team references
   wherever they become inaccurate. Check examples against the code and tests.
6. Review `git diff --check`, the final diff and untracked paths. Complete
   the [path checks](../application/architecture.md#check-paths-before-handoff)
   and correct any placement errors introduced by your work. Follow the
   [project map instructions](../../AGENTS.md#project-map) and summarize
   the [handoff evidence](../maintainers.md#hand-off-a-change). List the
   documentation you changed or explain why it remains accurate. Distinguish
   observed results from checks that still need an independent reviewer.

## Git and release safeguards

Branch from `dev` into short-lived `feature/*`, `fix/*`, `chore/*` or equivalent branches. Open PRs into `dev`; promote `dev` into `main` only through an approved PR. Keep `dev` and `main` protected. Do not directly push or force-push protected branches, bypass policies, auto-approve your own changes or delete long-lived branches. Prefer small focused commits and descriptive Conventional Commit messages when committing is authorized.

Require one explicit `TTK_Maintainers` vote for every PR into these targets,
resolved comments and fresh automatic TTK PR checks. A human maintainer may
approve their own PR. Contributor membership alone is insufficient. Never
approve on a person's behalf. Maintainers must inspect changes to pipelines,
scripts, dependencies, test settings and governance. PR YAML can change itself.

Squash into dev. Run all eight checks, build once and verify the package in
staging. For main, require the same-repository dev source, identical proposed
and source trees, and matching successful staging evidence. Use Basic merge
only. Reconcile divergence on dev and repeat validation. Apply this workflow
to expedited changes too. Retest the staged ZIP after merge. Never rebuild for
promotion or substitute a PR vote for external deployment approvals.

Keep PR jobs isolated from deployment access. Serialize both writes through
the shared protected Azure environment. Recheck the evidence and both live
identities before swap. Stop on replacement, uncertain state or failed health.
Keep the old coordinator inactive and preserve unresolved legacy reservations.
Follow the [release runbook](../operations/release-runbook.md). Record local and
server results separately in the [acceptance record](../operations/acceptance.md#acceptance-criteria-in-original-order).
Keep original scenario numbers and wording. Require independent target evidence
before reporting enforcement.
