import { execFileSync } from 'node:child_process';
import { writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { createProjectApiUrl, getAzureJson, getAzurePages } from './lib/azure-api.mjs';
import { parseArguments, requireEnvironment, setAzureVariable } from './lib/cli.mjs';
import {
  assertMatchingTrees,
  assertFullSha,
  findCompletedPromotionPullRequest,
  parsePromotionParents,
  parseReleaseRequest,
  selectEligibleCiRun,
} from './lib/promotion.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const outputPath = resolve(argumentsMap.get('output') ?? 'release-selection.json');
const collectionUri = requireEnvironment('SYSTEM_COLLECTIONURI');
const projectId = requireEnvironment('SYSTEM_TEAMPROJECTID');
const repositoryId = requireEnvironment('BUILD_REPOSITORY_ID');
const mergeCommit = assertFullSha(requireEnvironment('BUILD_SOURCEVERSION'), 'Main merge commit');
const token = requireEnvironment('SYSTEM_ACCESSTOKEN');
const ciDefinitionId = Number(requireEnvironment('TRUSTED_CI_DEFINITION_ID'));
if (!Number.isSafeInteger(ciDefinitionId) || ciDefinitionId <= 0) {
  throw new Error('TRUSTED_CI_DEFINITION_ID must be a positive integer.');
}
const requestedRunId = parseReleaseRequest({
  sourceRef: requireEnvironment('BUILD_SOURCEBRANCH'),
  reason: requireEnvironment('BUILD_REASON'),
  requestedRunId: requireEnvironment('REQUESTED_CI_RUN_ID'),
  firstDeployment: requireEnvironment('FIRST_DEPLOYMENT').toLowerCase() === 'true',
});

const parentOutput = execFileSync('git', ['show', '-s', '--format=%P', mergeCommit], {
  encoding: 'utf8',
});
const [targetCommit, sourceCommit] = parsePromotionParents(parentOutput);
const mergeTree = execFileSync('git', ['rev-parse', `${mergeCommit}^{tree}`], {
  encoding: 'utf8',
}).trim();
const sourceTree = execFileSync('git', ['rev-parse', `${sourceCommit}^{tree}`], {
  encoding: 'utf8',
}).trim();
assertMatchingTrees(mergeTree, sourceTree);

const pullRequestUrl = createProjectApiUrl(
  collectionUri,
  projectId,
  `_apis/git/repositories/${encodeURIComponent(repositoryId)}/pullrequestquery`,
  { 'api-version': '7.1' },
);
const query = await getAzureJson(pullRequestUrl, token, {
  queries: [{ type: 'lastMergeCommit', items: [mergeCommit] }],
});
const pullRequests = query?.results?.[0]?.[mergeCommit] ?? [];
const pullRequest = findCompletedPromotionPullRequest(pullRequests, {
  mergeCommit,
  sourceCommit,
  targetCommit,
  repositoryId,
});

const buildsUrl = createProjectApiUrl(collectionUri, projectId, '_apis/build/builds', {
  definitions: String(ciDefinitionId),
  branchName: 'refs/heads/dev',
  statusFilter: 'completed',
  resultFilter: 'succeeded',
  ...(requestedRunId === undefined ? {} : { buildIds: String(requestedRunId) }),
  queryOrder: 'finishTimeDescending',
  $top: '100',
  'api-version': '7.1',
});
const builds = await getAzurePages(buildsUrl, token);
const selectedBuild = selectEligibleCiRun(builds, {
  definitionId: ciDefinitionId,
  repositoryId,
  sourceCommit,
  runId: requestedRunId,
});

const selection = {
  schemaVersion: 1,
  mergeCommit,
  sourceCommit,
  sourceTree,
  pullRequestId: String(pullRequest.pullRequestId),
  ciDefinitionId: String(ciDefinitionId),
  ciRunId: String(selectedBuild.id),
  artifactName: 'release-package',
};
await writeFile(outputPath, `${JSON.stringify(selection, undefined, 2)}\n`, { flag: 'wx' });

setAzureVariable('sourceCommit', selection.sourceCommit, { isOutput: true });
setAzureVariable('sourceTree', selection.sourceTree, { isOutput: true });
setAzureVariable('ciRunId', selection.ciRunId, { isOutput: true });
setAzureVariable('pullRequestId', selection.pullRequestId, { isOutput: true });
console.log(`Selected trusted dev CI run ${selection.ciRunId} for ${selection.sourceCommit}.`);
