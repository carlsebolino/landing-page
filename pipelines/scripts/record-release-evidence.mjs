import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { parseArguments, requireArgument, requireEnvironment } from './lib/cli.mjs';
import { validateReleaseManifest } from './lib/release-manifest.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const manifestPath = resolve(requireArgument(argumentsMap, 'manifest'));
const outputPath = resolve(requireArgument(argumentsMap, 'output'));
const manifest = validateReleaseManifest(JSON.parse(await readFile(manifestPath, 'utf8')));
const productionSmokePassed = requireEnvironment('PRODUCTION_SMOKE_PASSED') === 'true';
const previousVersionKnown = requireEnvironment('PREVIOUS_VERSION_KNOWN') === 'true';
const alreadyDeployed = requireEnvironment('ALREADY_DEPLOYED') === 'true';
const outcome = alreadyDeployed
  ? 'already-in-production'
  : productionSmokePassed
    ? 'production-verified'
    : 'production-regression-rolled-back';

const evidence = {
  schemaVersion: 1,
  recordedAtUtc: new Date().toISOString(),
  releaseRunId: requireEnvironment('BUILD_BUILDID'),
  mergeCommit: requireEnvironment('BUILD_SOURCEVERSION'),
  sourceCommit: requireEnvironment('RELEASE_SOURCE_COMMIT'),
  sourceTree: requireEnvironment('RELEASE_SOURCE_TREE'),
  ciDefinitionId: manifest.ciDefinitionId,
  ciRunId: manifest.ciRunId,
  artifactName: manifest.artifactName,
  packageSha256: manifest.packageSha256,
  previousVersionKnown,
  ...(previousVersionKnown
    ? {
        previousSourceVersion: requireEnvironment('PREVIOUS_SOURCE_VERSION'),
        previousBuildRunId: requireEnvironment('PREVIOUS_BUILD_RUN_ID'),
      }
    : {}),
  outcome,
};

await writeFile(outputPath, `${JSON.stringify(evidence, undefined, 2)}\n`, { flag: 'w' });
console.log(`Recorded release evidence with outcome ${evidence.outcome}.`);
