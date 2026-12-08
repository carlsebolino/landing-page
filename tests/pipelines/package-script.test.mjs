import { execFile } from 'node:child_process';
import { mkdtemp, mkdir, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

import { afterEach, describe, expect, it } from 'vitest';

const executeFile = promisify(execFile);
const repositoryRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const packageScript = join(repositoryRoot, 'pipelines', 'scripts', 'create-release-package.mjs');
const temporaryDirectories = [];

afterEach(async () => {
  await Promise.all(
    temporaryDirectories.splice(0).map((directory) => rm(directory, { recursive: true })),
  );
});

describe('create-release-package', () => {
  it('creates a non-empty ZIP from a valid production directory', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'portal-package-'));
    temporaryDirectories.push(directory);
    const sourceDirectory = join(directory, 'dist');
    const outputPath = join(directory, 'app.zip');
    await mkdir(join(sourceDirectory, 'assets'), { recursive: true });
    await Promise.all([
      writeFile(join(sourceDirectory, 'index.html'), '<title>Enterprise Frontend Starter</title>'),
      writeFile(join(sourceDirectory, 'version.json'), '{"schemaVersion":1}'),
      writeFile(join(sourceDirectory, 'web.config'), '<configuration/>'),
      writeFile(join(sourceDirectory, 'assets', 'app.js'), 'export {};'),
    ]);

    const result = await executeFile(
      process.execPath,
      [packageScript, '--source', sourceDirectory, '--output', outputPath],
      { cwd: repositoryRoot },
    );

    expect(result.stderr).toBe('');
    expect(result.stdout).toContain('Created immutable release package');
    expect((await stat(outputPath)).size).toBeGreaterThan(0);
  });

  it('fails closed when required production files are missing', async () => {
    const directory = await mkdtemp(join(tmpdir(), 'portal-package-invalid-'));
    temporaryDirectories.push(directory);
    const sourceDirectory = join(directory, 'dist');
    await mkdir(sourceDirectory);
    await writeFile(
      join(sourceDirectory, 'index.html'),
      '<title>Enterprise Frontend Starter</title>',
    );

    await expect(
      executeFile(
        process.execPath,
        [packageScript, '--source', sourceDirectory, '--output', join(directory, 'app.zip')],
        { cwd: repositoryRoot },
      ),
    ).rejects.toThrow();
  });
});
