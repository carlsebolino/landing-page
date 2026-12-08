import { describe, expect, it, vi } from 'vitest';
import { getAzureJson, getAzurePages } from '../../pipelines/scripts/lib/azure-api.mjs';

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
