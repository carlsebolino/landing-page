import { describe, expect, it } from 'vitest';

import {
  assertCurrentMain,
  assertMainPromotionRequest,
  assertMatchingTrees,
  findCompletedPromotionPullRequest,
  findSupersedingRelease,
  parsePromotionParents,
  parseReleaseRequest,
  selectEligibleCiRun,
} from '../../pipelines/scripts/lib/promotion.mjs';

const TARGET_PARENT = '1'.repeat(40);
const SOURCE_COMMIT = '2'.repeat(40);
const MERGE_COMMIT = '3'.repeat(40);
const TREE = '4'.repeat(40);

describe('promotion provenance', () => {
  it('allows only dev-to-main promotion requests', () => {
    expect(() => assertMainPromotionRequest('refs/heads/dev', 'refs/heads/main')).not.toThrow();
    expect(() => assertMainPromotionRequest('refs/heads/feature', 'refs/heads/main')).toThrow(
      /must originate/u,
    );
    expect(() => assertMainPromotionRequest('refs/heads/dev', 'refs/heads/release')).toThrow(
      /target/u,
    );
  });

  it('requires a two-parent promotion merge', () => {
    expect(parsePromotionParents(`${TARGET_PARENT} ${SOURCE_COMMIT}\n`)).toEqual([
      TARGET_PARENT,
      SOURCE_COMMIT,
    ]);
    expect(() => parsePromotionParents(SOURCE_COMMIT)).toThrow(/two-parent/u);
    expect(() => parsePromotionParents(`${TARGET_PARENT} short`)).toThrow(/full Git object/u);
  });

  it('requires exact tree equality', () => {
    expect(() => assertMatchingTrees(TREE, TREE)).not.toThrow();
    expect(() => assertMatchingTrees(TREE, '5'.repeat(40))).toThrow(/does not exactly match/u);
  });

  it('corroborates the merge against a completed dev-to-main pull request', () => {
    const pullRequest = {
      pullRequestId: 57,
      status: 'completed',
      mergeStatus: 'succeeded',
      repository: { id: 'repository-id' },
      sourceRefName: 'refs/heads/dev',
      targetRefName: 'refs/heads/main',
      lastMergeCommit: { commitId: MERGE_COMMIT },
      lastMergeSourceCommit: { commitId: SOURCE_COMMIT },
      lastMergeTargetCommit: { commitId: TARGET_PARENT },
    };
    const expected = {
      mergeCommit: MERGE_COMMIT,
      sourceCommit: SOURCE_COMMIT,
      targetCommit: TARGET_PARENT,
      repositoryId: 'repository-id',
    };

    expect(findCompletedPromotionPullRequest([pullRequest], expected)).toBe(pullRequest);
    expect(() =>
      findCompletedPromotionPullRequest(
        [{ ...pullRequest, sourceRefName: 'refs/heads/feature' }],
        expected,
      ),
    ).toThrow(/No completed/u);
    expect(() =>
      findCompletedPromotionPullRequest(
        [{ ...pullRequest, lastMergeTargetCommit: { commitId: TREE } }],
        expected,
      ),
    ).toThrow(/No completed/u);
    expect(() =>
      findCompletedPromotionPullRequest(
        [{ ...pullRequest, forkSource: { name: 'refs/heads/dev' } }],
        expected,
      ),
    ).toThrow(/this repository/u);
  });
});

describe('CI artifact selection', () => {
  const expected = {
    definitionId: 12,
    repositoryId: 'repository-id',
    sourceCommit: SOURCE_COMMIT,
  };
  const eligibleRun = {
    id: 100,
    definition: { id: 12 },
    repository: { id: 'repository-id' },
    sourceBranch: 'refs/heads/dev',
    sourceVersion: SOURCE_COMMIT,
    status: 'completed',
    result: 'succeeded',
    reason: 'individualCI',
  };

  it('selects the highest eligible run ID for the exact promoted commit', () => {
    expect(selectEligibleCiRun([{ ...eligibleRun, id: 99 }, eligibleRun], expected)).toMatchObject({
      id: 100,
    });
  });

  it.each([
    ['wrong commit', { sourceVersion: '8'.repeat(40) }],
    ['wrong repository', { repository: { id: 'other' } }],
    ['wrong definition', { definition: { id: 44 } }],
    ['failed run', { result: 'failed' }],
    ['deleted run', { deleted: true }],
    ['PR run', { reason: 'pullRequest' }],
    ['wrong branch', { sourceBranch: 'refs/heads/main' }],
  ])('blocks %s', (_label, override) => {
    expect(() => selectEligibleCiRun([{ ...eligibleRun, ...override }], expected)).toThrow(
      /No successful/u,
    );
  });

  it('blocks a missing build', () => {
    expect(() => selectEligibleCiRun([], expected)).toThrow(/No successful/u);
  });

  it('pins a manual release to the requested run even when a newer run exists', () => {
    const runs = [eligibleRun, { ...eligibleRun, id: 101 }];
    expect(selectEligibleCiRun(runs, { ...expected, runId: 100 }).id).toBe(100);
    expect(() => selectEligibleCiRun(runs, { ...expected, runId: 99 })).toThrow(/ID 99/u);
  });
});

describe('stale release protection', () => {
  it('requires the named main ref to match the release commit', () => {
    const shadowRef = { name: 'refs/heads/main-old', objectId: MERGE_COMMIT };
    expect(() =>
      assertCurrentMain([shadowRef, { name: 'refs/heads/main', objectId: TREE }], MERGE_COMMIT),
    ).toThrow(/current main branch head/u);
    expect(() =>
      assertCurrentMain(
        [shadowRef, { name: 'refs/heads/main', objectId: MERGE_COMMIT }],
        MERGE_COMMIT,
      ),
    ).not.toThrow();
  });
  it('identifies a newer active or successful main release', () => {
    expect(
      findSupersedingRelease(
        [
          { id: 90, sourceBranch: 'refs/heads/main', status: 'completed', result: 'succeeded' },
          { id: 101, sourceBranch: 'refs/heads/main', status: 'inProgress' },
        ],
        100,
      ),
    ).toMatchObject({ id: 101 });

    expect(
      findSupersedingRelease(
        [{ id: 102, sourceBranch: 'refs/heads/main', status: 'completed', result: 'succeeded' }],
        100,
      ),
    ).toMatchObject({ id: 102 });
  });

  it('ignores older, failed, canceled, skipped, and non-main runs', () => {
    expect(
      findSupersedingRelease(
        [
          { id: 99, sourceBranch: 'refs/heads/main', status: 'completed', result: 'succeeded' },
          { id: 101, sourceBranch: 'refs/heads/main', status: 'completed', result: 'failed' },
          { id: 102, sourceBranch: 'refs/heads/main', status: 'completed', result: 'canceled' },
          { id: 103, sourceBranch: 'refs/heads/main', status: 'completed', result: 'skipped' },
          { id: 104, sourceBranch: 'refs/heads/dev', status: 'inProgress' },
        ],
        100,
      ),
    ).toBeUndefined();
  });
});

describe('allowed release requests', () => {
  const request = {
    sourceRef: 'refs/heads/main',
    reason: 'IndividualCI',
    requestedRunId: 'auto',
    firstDeployment: false,
  };

  it('accepts automatic main releases and explicitly pinned manual releases', () => {
    expect(parseReleaseRequest(request)).toBeUndefined();
    expect(parseReleaseRequest({ ...request, reason: 'Manual', requestedRunId: '12' })).toBe(12);
  });

  it.each([
    { reason: 'PullRequest' },
    { sourceRef: 'refs/heads/dev' },
    { reason: 'Manual' },
    { reason: 'Manual', requestedRunId: '0' },
    { reason: 'Manual', requestedRunId: '2147483648' },
    { firstDeployment: true },
    { requestedRunId: '12' },
  ])('blocks an unsupported release request %o', (override) => {
    expect(() => parseReleaseRequest({ ...request, ...override })).toThrow();
  });
});
