import { describe, expect, it, vi } from 'vitest';
import {
  getAzureJson,
  getAzurePages,
  getReleaseCiBuilds,
  resolveCiDefinitionId,
} from '../../pipelines/scripts/lib/azure-api.mjs';

const endpoint = 'https://dev.azure.com/example/project/_apis/build/builds?api-version=7.1';

describe('Azure DevOps metadata requests', () => {
  it('requests the next page with the continuation token and preserves the other filters', async () => {
    const request = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({ value: [{ id: 10 }] }, { headers: { 'x-ms-continuationtoken': 'next+1' } }),
      )
      .mockResolvedValueOnce(Response.json({ value: [{ id: 9 }] }));

    await expect(getAzurePages(endpoint, 'test-token', request)).resolves.toEqual([
      { id: 10 },
      { id: 9 },
    ]);
    expect(request).toHaveBeenLastCalledWith(
      `${endpoint}&continuationToken=next%2B1`,
      expect.objectContaining({ redirect: 'error' }),
    );
  });

  it('fails closed when metadata is incomplete or pagination repeats', async () => {
    const missingValues = vi.fn().mockResolvedValueOnce(Response.json({ unexpected: [] }));
    await expect(getAzurePages(endpoint, 'test-token', missingValues)).rejects.toThrow(
      /value array/u,
    );
    const page = () =>
      Response.json({ value: [] }, { headers: { 'x-ms-continuationtoken': 'repeated' } });
    const repeating = vi.fn().mockResolvedValueOnce(page()).mockResolvedValueOnce(page());
    await expect(getAzurePages(endpoint, 'test-token', repeating)).rejects.toThrow(/repeated/u);
    expect(repeating).toHaveBeenCalledTimes(2);
  });

  it('sends a commit-specific pull request query as JSON', async () => {
    const query = { queries: [{ type: 'lastMergeCommit', items: ['a'.repeat(40)] }] };
    const request = vi.fn().mockResolvedValueOnce(Response.json({ results: [] }));

    await expect(getAzureJson(endpoint, 'test-token', query, request)).resolves.toEqual({
      results: [],
    });
    expect(request).toHaveBeenCalledWith(
      endpoint,
      expect.objectContaining({ method: 'POST', body: JSON.stringify(query), redirect: 'error' }),
    );
  });
});

describe('release CI build lookup', () => {
  const context = {
    collectionUri: 'https://dev.azure.com/example/',
    projectId: 'project',
    definitionId: 42,
  };

  it('requests the specific build directly for a manual release', async () => {
    const build = { id: 123, definition: { id: 42 } };
    const request = vi.fn().mockResolvedValueOnce(Response.json(build));

    await expect(
      getReleaseCiBuilds({ ...context, requestedRunId: 123 }, 'test-token', request),
    ).resolves.toEqual([build]);
    expect(request).toHaveBeenCalledExactlyOnceWith(
      'https://dev.azure.com/example/project/_apis/build/builds/123?api-version=7.1',
      expect.objectContaining({ redirect: 'error' }),
    );
  });

  it('stops when the requested run is missing or unreadable', async () => {
    const request = vi.fn().mockResolvedValueOnce(new Response(null, { status: 404 }));

    await expect(
      getReleaseCiBuilds({ ...context, requestedRunId: 123 }, 'test-token', request),
    ).rejects.toThrow(/Could not retrieve CI run 123/u);
    expect(request).toHaveBeenCalledTimes(1);
  });

  it('lists successful dev builds from the trusted definition for an automatic release', async () => {
    const request = vi.fn().mockResolvedValueOnce(Response.json({ value: [{ id: 123 }] }));

    await expect(getReleaseCiBuilds(context, 'test-token', request)).resolves.toEqual([
      { id: 123 },
    ]);
    const [requestUrl] = request.mock.calls[0];
    const url = new URL(requestUrl);
    expect(url.pathname).toBe('/example/project/_apis/build/builds');
    expect(Object.fromEntries(url.searchParams)).toEqual({
      definitions: '42',
      branchName: 'refs/heads/dev',
      statusFilter: 'completed',
      resultFilter: 'succeeded',
      queryOrder: 'finishTimeDescending',
      $top: '100',
      'api-version': '7.1',
    });
  });
});

describe('trusted CI definition lookup', () => {
  const context = {
    collectionUri: 'https://dev.azure.com/example/',
    projectId: 'project',
    repositoryId: 'repository',
  };
  const ci = {
    id: 42,
    name: 'Renamed CI pipeline',
    repository: { id: context.repositoryId, type: 'TfsGit' },
    process: { yamlFilename: '/azure-pipelines-ci.yml' },
  };

  it.each(['/azure-pipelines-ci.yml', 'azure-pipelines-ci.yml'])(
    'resolves the registered definition for %s in the current project and repository',
    async (yamlFilename) => {
      const request = vi.fn().mockResolvedValueOnce(
        Response.json({
          value: [
            { ...ci, id: 41, process: { yamlFilename: '/different-ci.yml' } },
            { ...ci, process: { yamlFilename } },
          ],
        }),
      );

      await expect(resolveCiDefinitionId(context, 'test-token', request)).resolves.toBe(42);
      const [requestUrl] = request.mock.calls[0];
      const url = new URL(requestUrl);
      expect(url.pathname).toBe('/example/project/_apis/build/definitions');
      expect(Object.fromEntries(url.searchParams)).toEqual({
        repositoryId: context.repositoryId,
        repositoryType: 'TfsGit',
        includeAllProperties: 'true',
        'api-version': '7.1',
      });
    },
  );

  it.each([
    ['missing', []],
    ['wrong repository', [{ ...ci, repository: { ...ci.repository, id: 'other' } }]],
    ['wrong repository type', [{ ...ci, repository: { ...ci.repository, type: 'GitHub' } }]],
    ['different YAML', [{ ...ci, process: { yamlFilename: '/azure-pipelines-release.yml' } }]],
    ['invalid ID', [{ ...ci, id: 0 }]],
  ])('rejects a %s CI definition', async (_reason, value) => {
    const request = vi.fn().mockResolvedValueOnce(Response.json({ value }));
    await expect(resolveCiDefinitionId(context, 'test-token', request)).rejects.toThrow(
      /exactly one readable/u,
    );
  });

  it('rejects duplicate matching definitions across pages', async () => {
    const request = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({ value: [ci] }, { headers: { 'x-ms-continuationtoken': 'next' } }),
      )
      .mockResolvedValueOnce(
        Response.json({ value: [{ ...ci, id: 43, name: 'Other CI pipeline' }] }),
      );

    await expect(resolveCiDefinitionId(context, 'test-token', request)).rejects.toThrow(
      /exactly one readable/u,
    );
    expect(request).toHaveBeenCalledTimes(2);
  });
});
