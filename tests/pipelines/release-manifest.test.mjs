import { execFile } from 'node:child_process';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

import { afterEach, describe, expect, it } from 'vitest';

import {
  createReleaseManifest,
  sha256File,
  validateReleaseManifest,
} from '../../pipelines/scripts/lib/release-manifest.mjs';

const COMMIT = 'a'.repeat(40);
const TREE = 'b'.repeat(40);
const DIGEST = 'c'.repeat(64);
const temporaryDirectories = [];
const executeFile = promisify(execFile);
const verifier = resolve(
  dirname(fileURLToPath(import.meta.url)),
  '../../pipelines/scripts/verify-release-artifact.mjs',
);

function validFields(overrides = {}) {
  return {
    repositoryId: 'repository-id',
    repositoryName: 'application-portal',
    sourceRef: 'refs/heads/dev',
    sourceCommit: COMMIT,
    sourceTree: TREE,
    ciDefinitionId: '12',
    ciRunId: '345',
    artifactName: 'release-package',
    builtAtUtc: '2026-12-08T10:00:00.000Z',
    packageSha256: DIGEST,
    ...overrides,
  };
}

afterEach(async () => {
  await Promise.all(
    temporaryDirectories.splice(0).map((directory) => rm(directory, { recursive: true })),
  );
});

describe('release manifest', () => {
  it('creates and verifies complete immutable-package provenance', () => {
    const manifest = createReleaseManifest(validFields());

    expect(
      validateReleaseManifest(manifest, {
        repositoryId: 'repository-id',
        sourceCommit: COMMIT,
        sourceTree: TREE,
        ciDefinitionId: '12',
        ciRunId: '345',
        artifactName: 'release-package',
      }),
    ).toMatchObject(validFields());
  });

  it.each([
    ['sourceCommit', 'short'],
    ['sourceTree', 'not-a-tree'],
    ['packageSha256', 'bad-digest'],
    ['sourceRef', 'refs/heads/main'],
    ['builtAtUtc', 'not-a-date'],
  ])('rejects malformed field %s', (field, value) => {
    expect(() => createReleaseManifest(validFields({ [field]: value }))).toThrow();
  });

  it('rejects mismatched commit, tree, run, definition, repository, and artifact values', () => {
    const manifest = createReleaseManifest(validFields());

    for (const [field, value] of Object.entries({
      repositoryId: 'other-repository',
      sourceCommit: 'd'.repeat(40),
      sourceTree: 'e'.repeat(40),
      ciDefinitionId: '99',
      ciRunId: '999',
      artifactName: 'other-artifact',
    })) {
      expect(() => validateReleaseManifest(manifest, { [field]: value })).toThrow(/mismatch/u);
    }
  });

  it('verifies the downloaded ZIP against both the manifest and the pinned digest', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'portal-manifest-'));
    temporaryDirectories.push(directory);
    const packagePath = join(directory, 'app.zip');
    const manifestPath = join(directory, 'release-manifest.json');
    await writeFile(packagePath, 'original package');
    const originalDigest = await sha256File(packagePath);
    const writeManifest = (packageSha256) =>
      writeFile(
        manifestPath,
        JSON.stringify(createReleaseManifest(validFields({ packageSha256 }))),
      );
    await writeManifest(originalDigest);
    const verify = () =>
      executeFile(process.execPath, [
        verifier,
        '--package',
        packagePath,
        '--manifest',
        manifestPath,
        '--repository-id',
        'repository-id',
        '--source-commit',
        COMMIT,
        '--source-tree',
        TREE,
        '--ci-definition-id',
        '12',
        '--ci-run-id',
        '345',
        '--artifact-name',
        'release-package',
        '--expected-package-sha256',
        originalDigest,
      ]);

    await expect(verify()).resolves.toMatchObject({
      stdout: expect.stringContaining('Verified release package'),
    });
    await writeFile(packagePath, 'tampered package');
    await expect(verify()).rejects.toThrow(/checksum mismatch/u);
    await writeManifest(await sha256File(packagePath));
    await expect(verify()).rejects.toThrow(/SHA-256 verified before deployment/u);
  });

  it('rejects non-object manifests and missing required fields', () => {
    expect(() => validateReleaseManifest(null)).toThrow(/object/u);
    expect(() => validateReleaseManifest({ schemaVersion: 2 })).toThrow(/schemaVersion/u);
    expect(() => validateReleaseManifest({ schemaVersion: 1 })).toThrow(/repositoryId/u);
  });
});
