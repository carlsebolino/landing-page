# Release safeguards

There is no active deployment configuration in this Windows development project.
These requirements apply if maintainers authorize a future Azure deployment.
Restoring the delivery process requires maintainer review, validation and administrator setup.

The release unit is an immutable package produced by successful `dev` CI. A merge to `main` authorizes promotion of that package, not a rebuild.

## CI

- PR validation and `dev` updates run clean lockfile installation, type checking, pipeline tests with coverage, production build and dependency/security gates. Share check templates with local scripts; avoid divergent policies. Azure Repos PR triggers are configured via required branch policies.
- Only a fully successful non-PR run on `refs/heads/dev` may supply a release artifact. Bundle verified dependencies and verify application startup in CI. Package the approved build with the correct ZIP root and include a non-sensitive deployed version marker. Publish ZIP plus separate manifest with repository, CI definition/run IDs, source ref, commit and Git tree SHAs, artifact name, UTC timestamp and final ZIP SHA-256.
- Retain release and rollback artifacts; caches are never deployment sources. PR jobs must not receive deployment credentials.

## Release

- Release pipeline triggers only on authorized `main` updates. Verify a completed dev-to-main PR and expected two-parent merge; use its source commit, not current `dev` HEAD. Check full Git tree equality. Select an eligible successful trusted `dev` run matching exact source commit and verify manifest and checksum. Download by explicit run ID, record selection, and pin retries. Never use an unqualified latest build, fall back to another commit, rebuild, repackage or run install/build commands during release. Fail closed on missing/expired/invalid artifacts.
- Use authorized workload identity federation service connections where supported, least privilege, protected variables, approved environments and externally configured checks. Keep validation and release privileges separate. Do not provision or change service connections without authorization.
- Serialize the entire staging-deploy/validate/swap/verify/rollback transaction with a shared exclusive lock. Reject superseded releases after lock acquisition and immediately before swap; prevent stale retries overwriting newer production deployments. All release and rollback paths share the lock. Require any organizational approvals.
- Deploy the exact ZIP to App Service `staging` on a slot-capable plan. No direct production deployment, remote build or automatic slot swap. Validate status, content, assets and expected version using a suitable authenticated/network-aware smoke check with bounded retries. Never swap on failed staging checks.
- Explicitly swap staging to production only after gates pass. Verify production version and behavior, record prior/current identities and release evidence, and surface failures. Roll back only according to the approved runbook: verify previous known-good content still in staging before swap-back, or promote a retained previous artifact through staging. If swap outcome is ambiguous, inspect before acting. Verify rollback and alert on failure.

Changes to pipeline provenance, gates, branch rules, service connection scopes, deployment or rollback behavior are high-risk and require explicit maintainer review. Tests must cover wrong commit/tree/hash, failed or missing build, stale release, staging failure, and rollback safety. Keep pipeline setup and runbook current; do not claim that YAML alone enforces Azure-side policies.
