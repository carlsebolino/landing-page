import { createProjectApiUrl, getAzurePages } from './lib/azure-api.mjs';
import { requireEnvironment } from './lib/cli.mjs';
import { assertCurrentMain, findSupersedingRelease } from './lib/promotion.mjs';

const collectionUri = requireEnvironment('SYSTEM_COLLECTIONURI');
const projectId = requireEnvironment('SYSTEM_TEAMPROJECTID');
const token = requireEnvironment('SYSTEM_ACCESSTOKEN');
const releaseDefinitionId = requireEnvironment('SYSTEM_DEFINITIONID');
const currentRunId = requireEnvironment('BUILD_BUILDID');

const buildsUrl = createProjectApiUrl(collectionUri, projectId, '_apis/build/builds', {
  definitions: releaseDefinitionId,
  branchName: 'refs/heads/main',
  queryOrder: 'queueTimeDescending',
  $top: '100',
  'api-version': '7.1',
});
const refsUrl = createProjectApiUrl(
  collectionUri,
  projectId,
  `_apis/git/repositories/${encodeURIComponent(requireEnvironment('BUILD_REPOSITORY_ID'))}/refs`,
  { filter: 'heads/main', 'api-version': '7.1' },
);
const [builds, refs] = await Promise.all([
  getAzurePages(buildsUrl, token),
  getAzurePages(refsUrl, token),
]);
assertCurrentMain(refs, requireEnvironment('BUILD_SOURCEVERSION'));
const supersedingRelease = findSupersedingRelease(builds, currentRunId);
if (supersedingRelease !== undefined) {
  throw new Error(
    `Release run ${currentRunId} is superseded by newer run ${String(supersedingRelease.id)}.`,
  );
}

console.log(`Release run ${currentRunId} is not superseded.`);
