import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { parseArguments, requireArgument, setAzureVariable } from './lib/cli.mjs';
import { sha256File, validateReleaseManifest } from './lib/release-manifest.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const packagePath = resolve(requireArgument(argumentsMap, 'package'));
const manifestPath = resolve(requireArgument(argumentsMap, 'manifest'));
const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
const validatedManifest = validateReleaseManifest(manifest, {
  repositoryId: requireArgument(argumentsMap, 'repository-id'),
  sourceCommit: requireArgument(argumentsMap, 'source-commit'),
  sourceTree: requireArgument(argumentsMap, 'source-tree'),
  ciDefinitionId: requireArgument(argumentsMap, 'ci-definition-id'),
  ciRunId: requireArgument(argumentsMap, 'ci-run-id'),
  artifactName: requireArgument(argumentsMap, 'artifact-name'),
});
const actualDigest = await sha256File(packagePath);
if (actualDigest !== validatedManifest.packageSha256) {
  throw new Error(
    `Release package checksum mismatch: expected ${validatedManifest.packageSha256}, received ${actualDigest}.`,
  );
}
const pinnedDigest = argumentsMap.get('expected-package-sha256');
if (pinnedDigest !== undefined && actualDigest !== pinnedDigest) {
  throw new Error('The package differs from the SHA-256 verified before deployment.');
}
if (argumentsMap.get('publish-digest') === 'true') {
  setAzureVariable('packageSha256', actualDigest, { isOutput: true });
}

console.log(`Verified release package ${packagePath} and its provenance manifest.`);
