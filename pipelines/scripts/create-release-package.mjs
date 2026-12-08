import { createWriteStream } from 'node:fs';
import { access, mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';

import { ZipArchive } from 'archiver';

import { parseArguments, requireArgument } from './lib/cli.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const sourceDirectory = resolve(requireArgument(argumentsMap, 'source'));
const outputPath = resolve(requireArgument(argumentsMap, 'output'));

await access(resolve(sourceDirectory, 'index.html'));
await access(resolve(sourceDirectory, 'version.json'));
await access(resolve(sourceDirectory, 'web.config'));
await mkdir(dirname(outputPath), { recursive: true });

await new Promise((resolvePromise, rejectPromise) => {
  const output = createWriteStream(outputPath, { flags: 'wx' });
  const archive = new ZipArchive({ zlib: { level: 9 } });

  output.on('close', resolvePromise);
  output.on('error', rejectPromise);
  archive.on('error', rejectPromise);
  archive.on('warning', rejectPromise);
  archive.pipe(output);
  archive.directory(sourceDirectory, false);
  void archive.finalize().catch(rejectPromise);
});

console.log(`Created immutable release package at ${outputPath}.`);
