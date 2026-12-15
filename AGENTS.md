# Repository instructions

Before making changes, read and follow
[the full repository instructions](docs/agents/instructions.md). They apply throughout this
repository along with any compatible directory-specific `AGENTS.md` files.

For pipeline changes, read the [release runbook](docs/operations/release-runbook.md)
and [acceptance record](docs/operations/acceptance.md). Keep PR jobs isolated.
Build once on protected `dev` and retest the pinned package on `main`. Never
replace external approval with a YAML variable or clear an uncertain reservation.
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
