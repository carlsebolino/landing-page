# Branch policies for contributors and reviewers

## What a PR needs

| Target | Source | Completion |
| --- | --- | --- |
| `dev` | Short-lived feature, fix or maintenance branch | Squash only |
| `main` | `dev` in the same repository, with the staged commit | Basic merge only, with main first and dev second |

Both targets require one explicit vote credited to `TTK_Maintainers`, resolved
comments and a passing **TTK_PR_Checks** build of the current proposed merge.
A maintainer may approve their own PR under the temporary exception. Being a
contributor alone is insufficient. Source changes reset approvals. Target
changes invalidate the build immediately. Never push directly or bypass a failure.

Review changes to YAML, scripts, tests, dependencies, locks and tool settings
before voting. A PR can change the checks that run on it. A green build alone
cannot establish that those checks are intact.

## Diagnose a blocked PR

- Run `python scripts/check.py all` with the [project interpreter](../development/setup.md).
  Use the sanitized summary and [test guide](../development/testing.md) to isolate failures.
- For missing votes, check group membership and both author-vote settings.
  Reapprove after changes. A PR approval never authorizes deployment.
- On main, check that the proposed tree matches dev and that the latest staging
  report matches the PR source. Reconcile changes on dev, stage the intended
  successful dev run and request fresh validation. Never rebuild on main.

See [policy setup and offline checks](branch-governance.md) and the
[deployment guide](../features/azure-deployment.md).
