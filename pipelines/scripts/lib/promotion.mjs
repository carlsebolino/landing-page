const SHA_PATTERN = /^(?:[a-f\d]{40}|[a-f\d]{64})$/u;
const MAX_AZURE_BUILD_ID = 2_147_483_647;

export function assertFullSha(value, label) {
  if (typeof value !== 'string' || !SHA_PATTERN.test(value)) {
    throw new Error(`${label} must be a full Git object ID.`);
  }
  return value;
}

export function parsePromotionParents(output) {
  const parents = output.trim().split(/\s+/u).filter(Boolean);
  if (parents.length !== 2) {
    throw new Error(
      `Main promotion must be a two-parent merge commit; found ${String(parents.length)} parent(s).`,
    );
  }
  return parents.map((parent, index) => assertFullSha(parent, `Merge parent ${String(index + 1)}`));
}

export function assertMatchingTrees(mainTree, sourceTree) {
  const normalizedMainTree = assertFullSha(mainTree, 'Main merge tree');
  const normalizedSourceTree = assertFullSha(sourceTree, 'Promoted source tree');
  if (normalizedMainTree !== normalizedSourceTree) {
    throw new Error('Main merge tree does not exactly match the promoted dev source tree.');
  }
}

export function assertMainPromotionRequest(sourceRef, targetRef) {
  if (sourceRef !== 'refs/heads/dev') {
    throw new Error('Pull requests into main must originate from refs/heads/dev.');
  }
  if (targetRef !== 'refs/heads/main') {
    throw new Error('The promotion validation target must be refs/heads/main.');
  }
}

export function assertCurrentMain(refs, mergeCommit) {
  const main = refs.find((ref) => ref?.name === 'refs/heads/main');
  if (main?.objectId !== mergeCommit) {
    throw new Error('The release merge no longer matches the current main branch head.');
  }
}

export function assertSameRepositoryPullRequest(pullRequest, repositoryId) {
  if (pullRequest?.repository?.id !== repositoryId || pullRequest.forkSource != null) {
    throw new Error('The promotion must come from this repository.');
  }
}

export function findCompletedPromotionPullRequest(pullRequests, expected) {
  if (!Array.isArray(pullRequests)) {
    throw new Error('Azure Repos pull request response is malformed.');
  }

  const match = pullRequests.find(
    (pullRequest) =>
      pullRequest?.status === 'completed' &&
      pullRequest?.mergeStatus === 'succeeded' &&
      Number.isSafeInteger(pullRequest?.pullRequestId) &&
      pullRequest?.sourceRefName === 'refs/heads/dev' &&
      pullRequest?.targetRefName === 'refs/heads/main' &&
      pullRequest?.lastMergeCommit?.commitId === expected.mergeCommit &&
      pullRequest?.lastMergeSourceCommit?.commitId === expected.sourceCommit &&
      pullRequest?.lastMergeTargetCommit?.commitId === expected.targetCommit,
  );

  if (match === undefined) {
    throw new Error(
      'No completed dev-to-main pull request matches the current merge and promoted source commit.',
    );
  }
  assertSameRepositoryPullRequest(match, expected.repositoryId);
  return match;
}

export function selectEligibleCiRun(builds, expected) {
  if (!Array.isArray(builds)) {
    throw new Error('Azure Pipelines build response is malformed.');
  }

  const eligibleBuilds = builds.filter(
    (build) =>
      build?.definition?.id === expected.definitionId &&
      build?.deleted !== true &&
      build?.repository?.id === expected.repositoryId &&
      build?.sourceBranch === 'refs/heads/dev' &&
      build?.sourceVersion === expected.sourceCommit &&
      build?.status === 'completed' &&
      build?.result === 'succeeded' &&
      ['individualCI', 'batchedCI', 'manual'].includes(build?.reason) &&
      Number.isSafeInteger(build?.id) &&
      build.id > 0 &&
      (expected.runId === undefined || build.id === expected.runId),
  );

  if (eligibleBuilds.length === 0) {
    const requested = expected.runId === undefined ? '' : ` with ID ${expected.runId}`;
    throw new Error(
      `No successful, non-PR dev CI run${requested} exists for the exact promoted commit.`,
    );
  }

  return eligibleBuilds.toSorted((first, second) => second.id - first.id)[0];
}

export function parseReleaseRequest({ sourceRef, reason, requestedRunId, firstDeployment }) {
  if (
    sourceRef !== 'refs/heads/main' ||
    !['IndividualCI', 'BatchedCI', 'Manual'].includes(reason)
  ) {
    throw new Error('Release requires a main branch CI run or an authorized manual main run.');
  }
  if (reason === 'Manual') {
    const runId = Number(requestedRunId);
    if (!/^[1-9]\d*$/u.test(requestedRunId) || runId > MAX_AZURE_BUILD_ID) {
      throw new Error(
        'A manual release requires an explicit positive CI run ID. Copy the buildId from the dev CI run URL.',
      );
    }
    return runId;
  }
  if (requestedRunId !== 'auto' || firstDeployment) {
    throw new Error('A pinned run or first deployment requires a manual release.');
  }
  return undefined;
}

export function findSupersedingRelease(builds, currentRunId) {
  if (!Array.isArray(builds)) {
    throw new Error('Azure Pipelines release build response is malformed.');
  }
  const numericCurrentRunId = Number(currentRunId);
  if (!Number.isInteger(numericCurrentRunId)) {
    throw new Error('Current release run ID must be an integer.');
  }

  return builds.find((build) => {
    if (!Number.isInteger(build?.id) || build.id <= numericCurrentRunId) {
      return false;
    }
    if (build?.sourceBranch !== 'refs/heads/main') {
      return false;
    }
    const terminalNonReleaseResult =
      build?.status === 'completed' &&
      (build?.result === 'failed' || build?.result === 'canceled' || build?.result === 'skipped');
    return !terminalNonReleaseResult;
  });
}
