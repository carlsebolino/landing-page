import { createReadStream } from 'node:fs';
import { open } from 'node:fs/promises';
import { createHash } from 'node:crypto';

const SHA_PATTERN = /^(?:[a-f\d]{40}|[a-f\d]{64})$/u;
const SHA256_PATTERN = /^[a-f\d]{64}$/u;

function requireObject(value, label) {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`${label} must be an object.`);
  }
  return value;
}

function requireString(record, field) {
  const value = record[field];
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Manifest field ${field} must be a non-empty string.`);
  }
  return value;
}

function requireSha(record, field) {
  const value = requireString(record, field);
  if (!SHA_PATTERN.test(value)) {
    throw new Error(`Manifest field ${field} must be a full Git object ID.`);
  }
  return value;
}

export async function sha256File(filePath) {
  const handle = await open(filePath, 'r');
  await handle.close();

  const hash = createHash('sha256');
  const stream = createReadStream(filePath);
  for await (const chunk of stream) {
    hash.update(chunk);
  }
  return hash.digest('hex');
}

export function createReleaseManifest(fields) {
  const manifest = {
    schemaVersion: 1,
    repositoryId: fields.repositoryId,
    repositoryName: fields.repositoryName,
    sourceRef: fields.sourceRef,
    sourceCommit: fields.sourceCommit,
    sourceTree: fields.sourceTree,
    ciDefinitionId: fields.ciDefinitionId,
    ciRunId: fields.ciRunId,
    artifactName: fields.artifactName,
    builtAtUtc: fields.builtAtUtc,
    packageSha256: fields.packageSha256,
  };

  validateReleaseManifest(manifest);
  return manifest;
}

export function validateReleaseManifest(value, expected = {}) {
  const manifest = requireObject(value, 'Release manifest');
  if (manifest.schemaVersion !== 1) {
    throw new Error('Manifest field schemaVersion must equal 1.');
  }

  requireString(manifest, 'repositoryId');
  requireString(manifest, 'repositoryName');
  const sourceRef = requireString(manifest, 'sourceRef');
  const sourceCommit = requireSha(manifest, 'sourceCommit');
  const sourceTree = requireSha(manifest, 'sourceTree');
  requireString(manifest, 'ciDefinitionId');
  requireString(manifest, 'ciRunId');
  requireString(manifest, 'artifactName');
  const builtAtUtc = requireString(manifest, 'builtAtUtc');
  const packageSha256 = requireString(manifest, 'packageSha256');

  if (sourceRef !== 'refs/heads/dev') {
    throw new Error('Manifest sourceRef must be refs/heads/dev.');
  }
  if (Number.isNaN(Date.parse(builtAtUtc))) {
    throw new Error('Manifest builtAtUtc must be an ISO-8601 timestamp.');
  }
  if (!SHA256_PATTERN.test(packageSha256)) {
    throw new Error('Manifest packageSha256 must be a lowercase SHA-256 digest.');
  }

  const comparisons = {
    repositoryId: expected.repositoryId,
    sourceCommit: expected.sourceCommit,
    sourceTree: expected.sourceTree,
    ciDefinitionId: expected.ciDefinitionId,
    ciRunId: expected.ciRunId,
    artifactName: expected.artifactName,
  };

  for (const [field, expectedValue] of Object.entries(comparisons)) {
    if (expectedValue !== undefined && manifest[field] !== expectedValue) {
      throw new Error(
        `Manifest ${field} mismatch: expected ${String(expectedValue)}, received ${String(manifest[field])}.`,
      );
    }
  }

  return {
    ...manifest,
    sourceCommit,
    sourceTree,
    packageSha256,
  };
}
