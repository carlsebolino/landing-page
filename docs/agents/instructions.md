# The Thread to Knowledge

Read the [application structure](../application/architecture.md) and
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

## Git and release safeguards

Branch from `dev` into short-lived `feature/*`, `fix/*`, `chore/*` or equivalent branches. Open PRs into `dev`; promote `dev` into `main` only through an approved PR. Keep `dev` and `main` protected. Do not directly push or force-push protected branches, bypass policies, auto-approve your own changes or delete long-lived branches. Prefer small focused commits and descriptive Conventional Commit messages when committing is authorized.

Require independent review, resolved comments and passing automatic build validation for both protected branches. Configure Azure Repos branch policies and required status checks outside YAML. Main promotion requires `dev` as source, no-fast-forward merge strategy, equality of proposed main and source dev trees, and an eligible successful CI artifact for that exact dev commit. Do not squash or rebase the promotion. Reconcile branch divergence in `dev` and validate again. Treat production hotfixes as expedited changes through the same protected flow; an emergency exception requires explicit approval and reconciliation before normal releases resume.

After a merge into `dev`, run the quality checks, build once and validate that exact package
in staging. Require matching staging evidence for the `dev` to `main` PR. After merge, repeat
the checks on `main` and verify the staged build before independent production approval and
slot swap. Never rebuild for promotion. Hold one shared exclusive lock from staging deployment
through review, approval, swap, verification and any recovery.

The definitions in `pipelines/` implement the [release safeguards](../operations/release-runbook.md)
for local review. Keep the protected coordinator, external approval configuration and
independent policy guards outside contributor control. Changes to governance or enforcement
require maintainer review. Record local and server results separately in the
[acceptance record](../operations/acceptance.md#acceptance-criteria-in-original-order).
Keep the original scenario numbers and wording. Require independent evidence
from the target environment before reporting enforcement.
