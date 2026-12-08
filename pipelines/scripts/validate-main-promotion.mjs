import { execFileSync } from 'node:child_process';

import { createProjectApiUrl, getAzureJson, getAzurePages } from './lib/azure-api.mjs';
import { requireEnvironment, setAzureVariable } from './lib/cli.mjs';
import {
  assertFullSha,
  assertMainPromotionRequest,
  assertMatchingTrees,
  assertSameRepositoryPullRequest,
  parsePromotionParents,
  selectEligibleCiRun,
} from './lib/promotion.mjs';

const sourceRef = requireEnvironment('SYSTEM_PULLREQUEST_SOURCEBRANCH');
const targetRef = requireEnvironment('SYSTEM_PULLREQUEST_TARGETBRANCH');
const sourceCommit = assertFullSha(
  requireEnvironment('SYSTEM_PULLREQUEST_SOURCECOMMITID'),
  'PR source commit',
);
const proposedMergeCommit = assertFullSha(
  requireEnvironment('BUILD_SOURCEVERSION'),
  'Proposed merge commit',
);
const pullRequestId = requireEnvironment('SYSTEM_PULLREQUEST_PULLREQUESTID');
const collectionUri = requireEnvironment('SYSTEM_COLLECTIONURI');
const projectId = requireEnvironment('SYSTEM_TEAMPROJECTID');
const repositoryId = requireEnvironment('BUILD_REPOSITORY_ID');
const token = requireEnvironment('SYSTEM_ACCESSTOKEN');
const ciDefinitionId = Number(requireEnvironment('TRUSTED_CI_DEFINITION_ID'));
if (!Number.isSafeInteger(ciDefinitionId) || ciDefinitionId <= 0) {
  throw new Error('The trusted CI definition ID must be a positive integer.');
}

assertMainPromotionRequest(sourceRef, targetRef);
const parentOutput = execFileSync('git', ['show', '-s', '--format=%P', proposedMergeCommit], {
  encoding: 'utf8',
});
const [targetParent, sourceParent] = parsePromotionParents(parentOutput);
if (sourceParent !== sourceCommit) {
  throw new Error('The proposed merge second parent differs from the PR source commit.');
}
const proposedTree = execFileSync('git', ['rev-parse', `${proposedMergeCommit}^{tree}`], {
  encoding: 'utf8',
}).trim();
const sourceTree = execFileSync('git', ['rev-parse', `${sourceCommit}^{tree}`], {
  encoding: 'utf8',
}).trim();
assertMatchingTrees(proposedTree, sourceTree);

const pullRequestUrl = createProjectApiUrl(
  collectionUri,
  projectId,
  `_apis/git/repositories/${encodeURIComponent(repositoryId)}/pullRequests/${encodeURIComponent(pullRequestId)}`,
  { 'api-version': '7.1' },
);
const pullRequest = await getAzureJson(pullRequestUrl, token);
assertMainPromotionRequest(pullRequest?.sourceRefName, pullRequest?.targetRefName);
assertSameRepositoryPullRequest(pullRequest, repositoryId);
if (
  pullRequest.status !== 'active' ||
  pullRequest.mergeStatus !== 'succeeded' ||
  pullRequest.lastMergeCommit?.commitId !== proposedMergeCommit ||
  pullRequest.lastMergeSourceCommit?.commitId !== sourceCommit ||
  pullRequest.lastMergeTargetCommit?.commitId !== targetParent
) {
  throw new Error('Azure Repos PR metadata does not match the proposed merge and its parents.');
}

const buildsUrl = createProjectApiUrl(collectionUri, projectId, '_apis/build/builds', {
  definitions: String(ciDefinitionId),
  branchName: 'refs/heads/dev',
  statusFilter: 'completed',
  resultFilter: 'succeeded',
  queryOrder: 'finishTimeDescending',
  $top: '100',
  'api-version': '7.1',
});
const builds = await getAzurePages(buildsUrl, token);
const selectedBuild = selectEligibleCiRun(builds, {
  definitionId: ciDefinitionId,
  repositoryId,
  sourceCommit,
});

setAzureVariable('sourceCommit', sourceCommit, { isOutput: true });
setAzureVariable('sourceTree', sourceTree, { isOutput: true });
setAzureVariable('ciRunId', String(selectedBuild.id), { isOutput: true });
console.log(`Validated main promotion PR and selected dev CI run ${String(selectedBuild.id)}.`);
