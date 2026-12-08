import { execFile } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

import { afterEach, describe, expect, it } from 'vitest';

import { createReleaseManifest } from '../../pipelines/scripts/lib/release-manifest.mjs';

const executeFile = promisify(execFile);
const repositoryRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const evidenceScript = join(repositoryRoot, 'pipelines', 'scripts', 'record-release-evidence.mjs');
const sourceCommit = 'a'.repeat(40);
const sourceTree = 'b'.repeat(40);
const temporaryDirectories = [];

afterEach(async () => {
  await Promise.all(
    temporaryDirectories.splice(0).map((directory) => rm(directory, { recursive: true })),
  );
});

describe('record-release-evidence', () => {
  it('records current, previous, artifact, and rollback identities', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'portal-evidence-'));
    temporaryDirectories.push(directory);
    const manifestPath = join(directory, 'release-manifest.json');
    const outputPath = join(directory, 'release-evidence.json');
    const manifest = createReleaseManifest({
      repositoryId: 'repository-id',
      repositoryName: 'application-portal',
      sourceRef: 'refs/heads/dev',
      sourceCommit,
      sourceTree,
      ciDefinitionId: '12',
      ciRunId: '345',
      artifactName: 'release-package',
      builtAtUtc: '2026-12-08T10:00:00.000Z',
      packageSha256: 'c'.repeat(64),
    });
    await writeFile(manifestPath, JSON.stringify(manifest));

    await executeFile(
      process.execPath,
      [evidenceScript, '--manifest', manifestPath, '--output', outputPath],
      {
        cwd: repositoryRoot,
        env: {
          ...process.env,
          BUILD_BUILDID: '900',
          BUILD_SOURCEVERSION: 'd'.repeat(40),
          RELEASE_SOURCE_COMMIT: sourceCommit,
          RELEASE_SOURCE_TREE: sourceTree,
          PRODUCTION_SMOKE_PASSED: 'false',
          PREVIOUS_VERSION_KNOWN: 'true',
          ALREADY_DEPLOYED: 'false',
          PREVIOUS_SOURCE_VERSION: 'e'.repeat(40),
          PREVIOUS_BUILD_RUN_ID: '344',
        },
      },
    );

    const evidence = JSON.parse(await readFile(outputPath, 'utf8'));
    expect(evidence).toMatchObject({
      releaseRunId: '900',
      sourceCommit,
      sourceTree,
      ciRunId: '345',
      packageSha256: 'c'.repeat(64),
      previousSourceVersion: 'e'.repeat(40),
      previousBuildRunId: '344',
      outcome: 'production-regression-rolled-back',
    });
  });
});
