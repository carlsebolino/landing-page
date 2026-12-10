# Release and rollback runbook

## Preconditions

- `dev` and `main` policies, reviews, CI pipeline registration, artifact retention, environment
  checks, exclusive lock, workload-identity service connection, App Service/slot, networking,
  authentication, Azure-reported default hostnames (or approved custom-origin overrides), and smoke
  identity are configured and verified in a non-production environment.
- The exact promoted dev CI run remains successful and retained with `release-package/app.zip` and
  `release-manifest.json`.
- For an existing deployment, the last production release evidence and retained rollback artifact
  are available.
- The restricted `frontend-starter-release` variable group exists, is authorized only for the
  release definition, and contains every required target identifier.

## Normal release

1. Open a PR from `dev` to `main`. Do not use a feature branch. Reconcile any main divergence back
   into dev, rerun dev CI, and promote again if the trees differ.
2. Required main validation checks the proposed tree and downloads/verifies the exact source
   commit's dev package. Obtain independent approval and complete with a basic/no-fast-forward
   merge; keep `dev`.
3. The main branch trigger starts release. It requires a two-parent merge, identifies the second
   parent, corroborates the completed PR, and checks equal trees. It resolves the registered CI
   definition, selects the highest eligible dev run for that exact commit, and verifies its separate
   manifest and SHA-256.
4. After the protected environment lock is acquired, release downloads by the recorded run ID and
   reverifies against the selected digest. A changed `main` head or a newer active or successful
   release blocks the stale run.
5. Smoke-test production and capture its identity. When the selected package is already healthy in
   production, the run records that result and finishes. Otherwise, verify ZIP extraction mode and
   disabled remote build and auto-swap on both slots. Deploy the unchanged ZIP to staging and check
   its content, JS/CSS assets, source commit, and CI run. A failed staging check stops before swap.
6. Check again for a superseding release, then perform one explicit staging-to-production swap.
7. Verify the same content/assets/identity in production. Preserve Azure logs, selection JSON,
   manifest, run IDs, merge/source/tree IDs, digest, swap result, smoke results, and the prior
   identity as release evidence. Alert the owning team on any failure.

Never rebuild, repackage, choose “latest dev,” fall back to another commit, deploy directly to
production, or manually rerun against an arbitrary ref.

## First deployment and retries

- For an empty production slot, queue an authorized manual release on current `main` with the
  verified dev `ciRunId` and set `firstDeployment` to true. Bootstrap accepts a 404 from
  production's version endpoint. A network error, redirect, login page, or invalid marker blocks
  deployment.
- In the release pipeline's **Run pipeline** form, choose `main` and enter the numeric `buildId`
  from the eligible dev CI run URL. The release fetches that build directly and checks its
  definition, repository, commit, and result before downloading the ZIP.
- For a failed or ambiguous run, inspect the release logs and both slots before retrying. Queue a
  manual run on current `main` with the original `ciRunId` from the selection evidence. An audited
  reselection requires an eligible CI run for the same promoted commit. In-place retries are blocked
  so they cannot reselect a package or repeat a partial slot transaction.

## Automatic controlled swap-back

If production verification fails after a confirmed swap, the pipeline requires the selected marker
in production and a full staging smoke check for the previous production identity before swap-back.
Under the same lock it verifies the restored deployment and fails the release visibly. The release
owner suspends promotions until the regression and evidence are reviewed.

If staging no longer contains the known-good identity, the marker was unavailable, the first swap
result is ambiguous, or rollback verification fails, the pipeline does **not** blindly swap. Keep
the lock if operationally possible, inspect both slot version markers and Azure deployment/swap
state, restrict traffic according to the incident plan, and escalate to the authorized release
owner.

## Retained-artifact recovery

When the previous known-good content is not safely in staging:

1. Select an approved retained release package and its manifest/evidence by explicit CI run ID.
2. Reverify repository, dev ref, commit/tree, trusted definition/run, result, artifact name, and
   SHA-256.
3. With the same protected environment and exclusive lock, deploy that exact ZIP to staging.
4. Smoke-test staging against its recorded source/run identity.
5. Obtain any incident/rollback approval, explicitly swap once, and verify production.
6. Record the recovery evidence and reconcile `dev`/`main` through the protected PR path. Never make
   a silent source-only fix or rebuild an old commit as a substitute for its retained artifact.

## Ambiguous swap inspection

Do not “swap again” by instinct. Query the actual slot deployment state and fetch `version.json`
from both production and staging through the authorized path. Compare those values with the selected
and previous manifest evidence, review Azure activity/deployment logs, then choose either verified
swap-back or retained-artifact recovery. A second swap without identity evidence can restore the
broken version or destroy the last known-good slot.
