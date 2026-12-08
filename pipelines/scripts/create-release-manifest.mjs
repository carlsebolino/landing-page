import { execFileSync } from 'node:child_process';
import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';

import { parseArguments, requireArgument, requireEnvironment } from './lib/cli.mjs';
import { createReleaseManifest, sha256File } from './lib/release-manifest.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const packagePath = resolve(requireArgument(argumentsMap, 'package'));
const outputPath = resolve(requireArgument(argumentsMap, 'output'));

await readFile(packagePath);
const sourceCommit = requireEnvironment('BUILD_SOURCEVERSION');
const sourceTree = execFileSync('git', ['rev-parse', `${sourceCommit}^{tree}`], {
  encoding: 'utf8',
}).trim();
const manifest = createReleaseManifest({
  repositoryId: requireEnvironment('BUILD_REPOSITORY_ID'),
  repositoryName: requireEnvironment('BUILD_REPOSITORY_NAME'),
  sourceRef: requireEnvironment('BUILD_SOURCEBRANCH'),
  sourceCommit,
  sourceTree,
  ciDefinitionId: requireEnvironment('SYSTEM_DEFINITIONID'),
  ciRunId: requireEnvironment('BUILD_BUILDID'),
  artifactName: requireArgument(argumentsMap, 'artifact-name'),
  builtAtUtc: new Date().toISOString(),
  packageSha256: await sha256File(packagePath),
});

await writeFile(outputPath, `${JSON.stringify(manifest, undefined, 2)}\n`, { flag: 'wx' });
console.log(`Created release manifest at ${outputPath}.`);
