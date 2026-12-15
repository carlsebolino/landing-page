# Release safeguards

This project has no active deployment configuration. These requirements guide future Azure
Pipelines work and require maintainer review, administrator setup and validation before use.

Build once after a merge into `dev`. Test that package in staging. After the matching merge
into `main`, repeat the quality checks and obtain independent production approval before
swapping the already tested staging slot into production.

## 1. Validate changes and build on dev

- Require Azure Repos build validation for PRs into both protected branches. Use shared checks
  for locked dependencies, formatting, lint, typing, tests, coverage, startup and security.
  Keep PR jobs isolated from deployment credentials and release publication.
- After an approved merge, run the checks on the exact integrated `refs/heads/dev` commit.
  Build one Linux-compatible ZIP with verified runtime dependencies, the correct ZIP root
  and a non-sensitive build marker. Test the packaged application with Gunicorn serving
  `main:app` and run the [ZIP and SBOM check](../development/dependencies.md#check-a-release-zip)
  with the exact build ID. Retain its CycloneDX report alongside the manifest. Publish only
  after all required checks pass.
- Only a successful, trusted, non-PR `dev` build may supply a candidate. Bind the ZIP to a
  separate trusted manifest with repository and CI definition IDs, run ID, source ref, commit
  and Git tree SHAs, version, artifact name, UTC time, ZIP and lockfile SHA-256 values and
  links to test and scan evidence. Retain releases and rollback artifacts. Never deploy caches.

## 2. Reserve and validate staging

- Acquire one shared exclusive lock before any staging write. Bind the reservation to the
  candidate's repository, commit, build run and digest. Reject stale or superseded runs.
  Download by explicit run ID and verify the manifest and checksum. Pin retries to that same
  candidate. Missing, expired or invalid evidence stops the release. Never select “latest”.
- Use a staging-only identity to deploy the verified ZIP to the App Service staging slot on
  a slot-capable plan. Disable remote builds and automatic swaps. Isolate staging settings,
  data and jobs from production. Confirm production is unchanged.
- Verify startup, health, expected response content, assets where applicable and the exact
  build marker using safe, authenticated probes where needed, with bounded retries. Record
  results against the candidate. Block promotion if staging fails.

## 3. Revalidate on main

- Require a same-repository `dev` to `main` PR with a successful staging result for its exact
  source commit. Require a two-parent merge with a tree identical to the source tree. If
  the PR source changes, invalidate the previous result and qualify the new candidate.
- Trigger promotion only from protected `refs/heads/main`. Verify the completed PR, merge
  parents and Git tree against trusted metadata. Use the recorded PR source commit even if
  `dev` has advanced. The merge SHA and source SHA may differ. Verify the pinned build run,
  manifest, checksum and live staging identity again.
- Repeat the shared quality checks on the exact merged `main` commit in an isolated validation
  job with locked dependencies. Retest the existing package and staging health. Publish the
  results. Any failed check or mismatch blocks promotion. Do not rebuild, repackage, install
  dependencies in either slot or redeploy the application for promotion.

## 4. Approve, swap and recover

- Require independent production approval outside editable YAML after revalidation. Present
  the merge and source commits, run ID, digest, test, coverage, security and staging results.
  Restrict production access to the authorized protected-`main` pipeline. Use least privilege,
  protected variables and workload identity federation where supported. Keep validation,
  staging and production permissions separate. Service connection changes require authorization.
- Immediately before swapping, verify lock ownership, release eligibility, approved artifact
  identity, staging health and the previous production identity. Stop on any discrepancy.
  Swap staging into production once. Record both identities and verify production health,
  critical routes and the expected build ID. Never deploy directly to production.
- If the swap outcome is unclear, inspect both slots before acting. Alert operators on failure.
  Under the approved recovery procedure, check schema compatibility and verify the previous
  known-good build in staging before swapping back. Otherwise use a retained verified release
  through staging when safe. Verify restored health and identity. Never reverse schema
  changes automatically.

## Lock lifetime and failure handling

Keep the same reservation continuously from before staging deployment through PR review,
`main` revalidation, approval, swap, production verification and any recovery. All writers
and rollback paths must honor it. New builds may run while staging is reserved. They must
wait to deploy. Only the matching promotion may continue the existing reservation.

Before enabling deployment, prove the lock spans jobs, pipeline runs and approval waits
without a gap or a second acquisition that blocks the matching promotion. A production-only
lock is insufficient. The cross-run mechanism and timeout values require administrator review.

Bound the wait for PR completion and approval. On cancellation, supersession, rejection,
timeout or failed validation before swap, leave production unchanged, invalidate the candidate
and release the reservation only after its writers have stopped. Block stale retries. If lock
ownership is lost or slot state is uncertain, stop writes and reconcile before resuming.

Test competing runs, a changed PR source, wrong commit/tree/hash, failed or missing builds,
unhealthy staging, failed `main` checks, expired approval, stale retries and safe rollback in
nonproduction. Changes to provenance, policies, permissions, deployment or recovery require
explicit maintainer review. Record Azure-side evidence separately from repository checks.
