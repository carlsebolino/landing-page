# Test guide

Run from the repository root after [setup](setup.md). Use
`.\.venv\Scripts\python.exe` on Windows or `.venv/bin/python` on Linux
in place of `python` below. The Flask client runs without a server.

## Pick a starting point

| Change | First command |
| --- | --- |
| Routes, copy, templates or static files | `python -m pytest -q tests/test_app.py tests/test_site.py` |
| Python or [Jinja formatting](../features/jinja-formatting.md) tools | `python -m pytest -q tests/test_formatting.py` |
| Git hooks | `python -m pytest -q tests/test_pre_commit.py tests/test_pre_push.py` |
| Locks, audits or inventories | `python -m pytest -q tests/test_dependencies.py tests/test_package.py` |
| PR validation | `python -m pytest -q tests/test_pr_checks.py tests/test_git_checks.py tests/test_validate_main_pr.py tests/test_branch_policies.py` |
| ZIP, build or promotion | `python -m pytest -q tests/test_package.py tests/test_dev_build.py tests/test_release.py` |
| Slot configuration or approval examples | `python -m pytest -q tests/test_slot_preparation.py tests/test_production_checks.py` |

For example, if chapter 2 shows a recording, isolate that parameter, then
run the neighboring cases. Quotes protect the brackets from shell expansion.

```text
python -m pytest -vv -x "tests/test_site.py::test_chapter[2]"
python -m pytest -q tests/test_site.py::test_chapter
python -m pytest -q tests/test_site.py
```

The Live badge comes from [chapter data](../../app/main/content.py).
[The template](../../app/templates/story.html) selects the recording by chapter
number. Chapter 2 should show “Video unavailable” even when its badge says Live.

Use `python -m pytest --collect-only -q` to find the exact case name.
Use `-qq` instead for totals by file. One parameterized function can
produce many cases.

## Interpret the result

For failures outside pytest, see the [quality checks guide](quality-checks.md)
for the order of checks and how to investigate each one.

- `python scripts/check.py test` runs the suite without enforcing coverage.
- `python scripts/check.py coverage` runs it with branch coverage, prints
  missing lines and writes `coverage.xml`. The [90% floor](../../pyproject.toml)
  combines statements and branches for the application, including `main.py`
  and `config.py`. It excludes tests, scripts and the virtual environment.
- Before review, run `python scripts/check.py all`. The [runner](../../scripts/check.py)
  stops at the first failure. Coverage includes the suite and runtime includes
  isolated startup. If the [audit is blocked](dependencies.md#handle-a-blocked-audit),
  record the failure and rerun `all` when access returns. A separate passing
  coverage run only answers the testing question.
- The [PR runner](../../scripts/pr_checks.py) attempts the remaining checks
  after a failed check and reports the failure in its sanitized summary.
  Inspect each result even when a test report exists.

## Flask and the five screens

| Test module | What it checks |
| --- | --- |
| [test_app.py](../../tests/test_app.py) | The factory registers both Blueprints, isolates configuration and rejects invalid `APP_NAME` values. Home renders through WSGI. Health exposes only a valid build ID and disables caching. |
| [test_site.py](../../tests/test_site.py) | Checks navigation, selections, chapter links, static responses, posters and the contribution preview. Exercises routing failures, error headers, the standalone VPN page and production error handling. |

## Local checks and Git hooks

| Test module | What it checks |
| --- | --- |
| [test_checks.py](../../tests/test_checks.py) | A failing assertion reaches the caller. A formatting failure stops `all` before lint and leaves the sample untouched. |
| [test_formatting.py](../../tests/test_formatting.py) | Ruff and djLint checks preserve unformatted samples. Explicit formatting fixes them. The Jinja task skips ordinary HTML outside template folders. |
| [test_linting.py](../../tests/test_linting.py) | Ruff flags a deliberately invalid Python sample and preserves its contents. |
| [test_type_checking.py](../../tests/test_type_checking.py) | Strict mypy rejects a wrong return type and missing annotations. |
| [test_dependencies.py](../../tests/test_dependencies.py) | Rejects stale locks, incompatible installs, incomplete scans and expired exceptions. Checks secret redaction and the packaged dependency inventory. |
| [test_pre_commit.py](../../tests/test_pre_commit.py) | Checks staged bytes despite unstaged edits, import grouping in a partial tree, malformed files and the exact MP4 size exception. The video still goes through scanning. |
| [test_pre_push.py](../../tests/test_pre_push.py) | Uses disposable Git repositories and a stand-in runner. Checks distinct outgoing tips, dirty files, malformed input and rejection of an entire push targeting a protected branch. |

## Pull requests and branch rules

| Test module | What it checks |
| --- | --- |
| [test_branch_policies.py](../../tests/test_branch_policies.py) | Flags policy records with the wrong scope, missing enforcement, incorrect author or last-pusher settings, missing all-path maintainer reviews, stale build validation or disallowed merge strategies. |
| [test_pr_checks.py](../../tests/test_pr_checks.py) | Checks pipeline step order, sanitized test reports and summaries after failures. Missing or unsafe reports fail validation. |
| [test_git_checks.py](../../tests/test_git_checks.py) | Builds local Git merge objects and rejects wrong repositories, a mismatched checkout or a proposed `main` tree different from `dev`. |
| [test_validate_main_pr.py](../../tests/test_validate_main_pr.py) | Compares the same-repository `dev` to `main` promotion with simulated PR metadata. Rejects forks, conflicting revisions, missing fields and lookup failures. |

## Packaging and release

| Test module | What it checks |
| --- | --- |
| [test_package.py](../../tests/test_package.py) | Uses a simulated install to check new tracked templates and assets, original asset hashes and build identity. Rejects unsafe inputs, modified files and invalid archive entries before extraction. |
| [test_dev_build.py](../../tests/test_dev_build.py) | Checks the pinned checkout and completed PR evidence, including the blocking policy and maintainer credit for all votes. Stops publication after failed checks, a failed scan or startup, or a changed package. |
| [test_slot_preparation.py](../../tests/test_slot_preparation.py) | Reads the slot guide’s example and checks host names, runtime, traffic, job isolation, permissions, probes and pipeline connections. |
| [test_production_checks.py](../../tests/test_production_checks.py) | Reads the runbook’s access review. Rejects excessive queue or edit rights, disabled member self-approval, mismatched groups across staging and production, missing locks and invalid time limits. |
| [test_release.py](../../tests/test_release.py) | Checks all pipeline definitions and templates for the run form workaround. Exercises output filters in all four pipelines, build ID handoff, the publication guard, automatic staging triggers, VPN decision records, exact producer IDs, promotion of the same ZIP and uncertain swaps. Separate journal fixtures cover the inactive coordinator. |

## What still needs a separate check

- Follow the [browser walkthrough](setup.md#check-the-five-pages) for playback,
  focus, history, responsive layout and input retention. Flask can serve
  the script successfully even when the browser fails to execute it.
- Follow the [Linux ZIP rehearsal](../operations/release-runbook.md#rehearse-the-extracted-linux-zip-locally-7a)
  for a real packaged process and byte-range request. The archive fixtures
  use synthetic package metadata.
- Check the [acceptance record](../operations/acceptance.md) for independent
  review and operator evidence. Local fixtures cannot demonstrate Azure enforcement.

## Add a regression case

Start in the module that owns the behavior. Reproduce the failure before
the fix, then exercise the valid case and the rejected input together.
For a new selection, check the omitted default, explicit value, empty value,
unknown value and repeated key. Inspect the rendered link as well as the
response code. For a rejected release action, assert that no write happened.
Use temporary repositories, synthetic IDs and redacted fixture data.
Update this guide when a test module or its responsibilities change.
