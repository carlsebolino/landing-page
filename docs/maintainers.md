# Maintainer guide

Use this checklist when taking over a change or reviewing a pull request.
Start with the [application structure](application/architecture.md),
[local setup](development/setup.md) and [test guide](development/testing.md).
For work with a coding agent, read [AGENTS.md](../AGENTS.md).

For a failed PR, identify the [required branch policies](operations/branch-policies.md),
locate the [pipeline job and reports](operations/azure-pipelines.md) and
[reproduce the failing check](development/quality-checks.md) locally.

## Establish what you are reviewing

```text
git branch --show-current
git rev-parse HEAD
git status --short --untracked-files=all
git diff --stat
git diff --cached --stat
```

Compare the revision with the handoff. A commit ID alone cannot reproduce
uncommitted changes. Inspect both diffs and account for new files separately.
The [acceptance record](operations/acceptance.md) describes specific historical
checkouts. Use the current Git index for today's file list.

## Review by area

### File placement

Check every added, moved and renamed path in the PR against the
[required folder structure](application/architecture.md#required-folder-structure).
Request changes for misplaced files, duplicate trees or unrelated layout
changes. Do not approve until the author fixes them or the review explicitly
covers a deliberate layout change, its affected references and updated
documentation. Check package inputs for new templates and static assets.

### Flask pages and media

1. Trace a URL from [routes](../app/main/routes.py) through
   [shared records](../app/main/content.py) to the [template](../app/templates/).
   Changing record order can change the default selection. Check cross-links
   from Home and between chapters and voices.
2. Keep direct links usable without JavaScript. Check [site.js](../app/static/js/site.js)
   alongside the templates when changing `data-choice`, `data-panel` or
   `data-step`. Try keyboard navigation, Back and Forward, a reload and a narrow
   viewport. Switch contribution types with dummy text and confirm Send stays
   disabled. See the [browser walkthrough](development/setup.md#check-the-five-pages).
3. Check [package inputs](../scripts/package.py) for new or renamed files.
   The builder compares `app/`, `main.py` and `config.py` with the Git index.
   Untracked or ignored inputs and unstaged differences can break the build
   even when local Flask renders correctly. Review `REQUIRED` for templates
   and static files, and check the [ZIP tests](../tests/test_package.py).
4. For a media change, review the asset hashes and the
   [staged file check](../scripts/pre_commit.py). Only the pinned MP4 at its
   exact path, mode, size and digest qualifies for the size exception.
   Confirm [audience and media rights](operations/slot-preparation.md#confirm-the-internal-audience)
   because anyone with site access can request the files directly.

### Dependencies and validation

- Review [dependency changes](development/dependencies.md#update-a-dependency)
  together with both platforms' runtime and development locks. Investigate
  hash mismatches. Keep failed audits visible for independent review.
- For a hook failure, inspect the staged diff for pre-commit and the outgoing
  commit for pre-push. An unstaged correction changes neither. See
  [hook setup and troubleshooting](development/setup.md#enable-pre-commit-checks).
- Coordinate changes to protected validation files with the validation owner
  and pipeline administrator. The [PR guard](../scripts/pr_guard.py) compares
  a fingerprint over paths, modes and Git objects. Even a new root file can
  affect it. Follow the [validation runbook](operations/release-runbook.md#pull-request-build-validation-5b-and-5c).
- Treat two documentation examples as test inputs. The
  [slot test](../tests/test_slot_preparation.py) reads the first JSON block
  in the [slot guide](operations/slot-preparation.md). The
  [production test](../tests/test_production_checks.py) reads the first JSON
  block after “Configure swap approval (9C)” in the
  [runbook](operations/release-runbook.md#configure-swap-approval-9c).
  Run both tests after moving a heading, fence or example.

## Hand off a change

Run [focused tests](development/testing.md#pick-a-starting-point) and
`python scripts/check.py all` with the project interpreter. Review
`git diff --check` and the final status. For a PR into `dev`, include
the following evidence.

- **Scope** — branch, full commit, local changes, affected behavior and files.
- **Documentation** — require an [indexed guide](features/README.md) for
  every new feature in the same PR. Check the usage example and expected
  result against the implementation. For every change, confirm that affected
  guides and links are current before approving.
- **Verification** — OS, Python version, exact commands, exit codes, coverage
  and any manual observations. Include the first redacted failure and retry.
- **Remaining work** — checks still open, the next owner and links to redacted
  evidence. An independent developer owns the
  [clean checkout walkthrough](development/setup.md#independent-checkout-walkthrough).

Keep [README](../README.md), [agent guidance](agents/instructions.md) and
the test guide aligned with behavior. Follow the [project map instructions](../AGENTS.md#project-map)
when files change. Preserve dated results and original scenario numbers in
the acceptance record.

## Release decisions

Use the [open decisions](operations/acceptance.md#release-decisions-still-open)
and [release runbook](operations/release-runbook.md) before considering rollout.
Only authorized operators can verify live controls. A local ZIP is for rehearsal.

A `ttk_contributor` member may explicitly approve their own PRs, staging
requests and swaps. Keep the separate maintainer review for sensitive paths.
Build once on protected `dev`. Keep the reservation while testing in staging,
reviewing the two-parent promotion to `main`, retesting the same pinned ZIP,
obtaining swap approval and verifying both slots. Home must serve HTML.
A source checkout normally returns 503 from `/healthz`. A deployed package
must return 200 with the expected build ID and caching disabled.

If slot identity or a swap result is uncertain, freeze writes, retain the
reservation and hand the evidence to the release operator for
[recovery](operations/release-runbook.md#rehearse-recovery-9a). Never retry a
swap blindly.
