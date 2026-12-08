import { describe, expect, it, vi } from 'vitest';

import {
  assertDeploymentIdentity,
  assertDistinctSlotOrigins,
  checkSiteDeployment,
  readVersionMarker,
  retry,
} from '../../pipelines/scripts/lib/smoke-check.mjs';

const SOURCE_COMMIT = 'a'.repeat(40);

function createFetch(overrides = {}) {
  const page =
    '<!doctype html><title>Enterprise Frontend Starter</title><main id="main-content"></main>' +
    '<link href="/assets/app.css"><script src="/assets/app.js"></script>';
  const marker = {
    schemaVersion: 1,
    sourceVersion: SOURCE_COMMIT,
    buildRunId: '456',
  };

  return vi.fn(async (input) => {
    const url = new URL(String(input));
    const override = overrides[url.pathname];
    if (override !== undefined) {
      return override;
    }
    if (url.pathname === '/') {
      return new Response(page, { status: 200, headers: { 'content-type': 'text/html' } });
    }
    if (url.pathname === '/version.json') {
      return Response.json(marker);
    }
    if (url.pathname.startsWith('/assets/')) {
      return new Response('asset', {
        headers: {
          'content-type': url.pathname.endsWith('.css') ? 'text/css' : 'application/javascript',
        },
      });
    }
    return new Response('not found', { status: 404 });
  });
}

describe('deployment smoke checks', () => {
  it('verifies content, referenced assets, and exact build identity', async () => {
    const fetchImplementation = createFetch();

    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
        {},
        fetchImplementation,
      ),
    ).resolves.toMatchObject({ sourceVersion: SOURCE_COMMIT, buildRunId: '456' });
    expect(fetchImplementation).toHaveBeenCalledTimes(4);
  });

  it('accepts a static page with a stylesheet and no JavaScript bundle', async () => {
    const implementation = createFetch({
      '/': new Response(
        '<title>Enterprise Frontend Starter</title><main id="main-content"></main>' +
          '<link href="/assets/app.css">',
        { headers: { 'content-type': 'text/html' } },
      ),
    });

    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
        {},
        implementation,
      ),
    ).resolves.toMatchObject({ sourceVersion: SOURCE_COMMIT, buildRunId: '456' });
    expect(implementation).toHaveBeenCalledTimes(3);
  });

  it('rejects a generic page, missing asset, stale version, and malformed marker', async () => {
    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
        {},
        createFetch({ '/': new Response('<title>Sign in</title>', { status: 200 }) }),
      ),
    ).rejects.toThrow(/expected site content/u);

    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
        {},
        createFetch({ '/assets/app.js': new Response('missing', { status: 404 }) }),
      ),
    ).rejects.toThrow(/HTTP 404/u);

    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: 'b'.repeat(40), buildRunId: '456' },
        {},
        createFetch(),
      ),
    ).rejects.toThrow(/Source version mismatch/u);

    await expect(
      readVersionMarker(
        'https://portal.example.com',
        {},
        createFetch({ '/version.json': Response.json({ schemaVersion: 1 }) }),
      ),
    ).rejects.toThrow(/malformed/u);
  });

  it('retries bounded transient failures', async () => {
    const operation = vi
      .fn()
      .mockRejectedValueOnce(new Error('transient'))
      .mockResolvedValueOnce('ready');

    await expect(retry(operation, 2, 0)).resolves.toBe('ready');
    expect(operation).toHaveBeenCalledTimes(2);
    await expect(retry(() => Promise.reject(new Error('persistent')), 2, 0)).rejects.toThrow(
      /persistent/u,
    );
  });

  it('rejects a non-HTTPS endpoint or two URLs for the same slot origin', () => {
    expect(() =>
      assertDistinctSlotOrigins('http://stage.example.com', 'https://portal.example.com'),
    ).toThrow(/HTTPS origin/u);
    expect(() =>
      assertDistinctSlotOrigins('https://portal.example.com/', 'https://portal.example.com'),
    ).toThrow(/distinct/u);
  });

  it('refuses redirects without forwarding the authentication header', async () => {
    const implementation = createFetch({
      '/': Response.redirect('https://login.example.com', 302),
    });
    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
        { headerName: 'X-Smoke-Auth', headerValue: 'test-value' },
        implementation,
      ),
    ).rejects.toThrow(/HTTP 302/u);
    expect(implementation).toHaveBeenCalledExactlyOnceWith(
      'https://portal.example.com/',
      expect.objectContaining({ redirect: 'manual' }),
    );
  });

  it('does not request cross-origin assets and rejects a successful HTML fallback for a JS asset', async () => {
    const page = '<title>Enterprise Frontend Starter</title><main id="main-content"></main>';
    const expected = { sourceVersion: SOURCE_COMMIT, buildRunId: '456' };
    const externalAssets = createFetch({
      '/': new Response(
        page +
          '<script src="https://other.example.com/entry.js"></script><link href="/assets/app.css">',
        { headers: { 'content-type': 'text/html' } },
      ),
    });
    await expect(
      checkSiteDeployment('https://portal.example.com', expected, {}, externalAssets),
    ).rejects.toThrow(/outside the site assets directory/u);
    expect(externalAssets).toHaveBeenCalledTimes(1);
    await expect(
      checkSiteDeployment(
        'https://portal.example.com',
        expected,
        {},
        createFetch({
          '/assets/app.js': new Response('<title>Sign in</title>', {
            headers: { 'content-type': 'text/html' },
          }),
        }),
      ),
    ).rejects.toThrow(/unexpected asset content type/u);
  });

  it('requires the exact new build identity before a rollback can be considered', () => {
    expect(() =>
      assertDeploymentIdentity(
        { sourceVersion: SOURCE_COMMIT, buildRunId: '455' },
        { sourceVersion: SOURCE_COMMIT, buildRunId: '456' },
      ),
    ).toThrow(/Build run mismatch/u);
  });
});
