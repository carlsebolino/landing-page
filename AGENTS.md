# Repository instructions

Before making changes, read and follow
[the full repository instructions](docs/agents/instructions.md). They apply throughout this
repository along with any compatible directory-specific `AGENTS.md` files.

Use the [agent workflow](docs/agents/instructions.md#work-on-a-change) to
trace a change, the [test guide](docs/development/testing.md) to pick checks
and the [maintainer guide](docs/maintainers.md) to prepare the handoff.

## Required folder structure

Follow the [file placement rules](docs/application/architecture.md#required-folder-structure)
on every task. Check destinations before creating, moving or renaming files.
Do not add unplanned root files, parallel source trees or duplicate modules.
Keep `app/`, `tests/`, `scripts/`, `pipelines/` and `docs/` separate.
Only reorganize the layout when explicitly requested. Verify every changed
path, including untracked files, and correct any misplaced files you
introduced before handoff. Preserve unrelated user files.

## Feature documentation

Create and index a [feature guide](docs/features/README.md) for every new
feature in the same change. Review documentation on every task and update
affected guides, examples and links before handoff. Report what changed
and any verification or team documentation updates still pending.

## Release safeguards

For pipeline changes, read the [release runbook](docs/operations/release-runbook.md)
and [acceptance record](docs/operations/acceptance.md). Keep PR jobs isolated.
Build once on protected `dev` and retest the pinned package on `main`. Never
replace external approval with a YAML variable or retry an uncertain swap. Check retained staging evidence and live slot identity.
Use offline fixtures unless the operator explicitly authorizes a sandbox rollout.

For review evidence, follow the [handoff](docs/operations/acceptance.md).
Identify the tested commit and any uncommitted changes, platform, exact commands,
exit results and remaining owner. Keep failed or incomplete checks visible.
Only an independent developer can sign off the
[clean checkout](docs/development/setup.md#independent-checkout-walkthrough).
Leave Azure administration and release decisions to the authorized operators.

## Project map

Use [Flask project structure and file locations](https://chatgpt.com/space/page_a1a48bd7682081918123c10e9c05b2f1)
as the reference for expected paths. Investigate unexpected moves before recording
them as intentional.

Whenever you change project files, update that same Page before finishing the task.
Check the working tree, including new untracked files. Reflect additions, moves,
renames and removals in the tree and update affected descriptions. Refresh the
date and latest change summary even for content-only edits. Keep generated files
grouped separately and omit secrets. Verify the saved Page. If Pages access is
unavailable, tell the user which updates remain pending.
