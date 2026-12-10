export async function getAzurePages(initialUrl, token, fetchImplementation = fetch) {
  const values = [];
  const seenTokens = new Set();
  let requestUrl = initialUrl;

  while (requestUrl !== undefined) {
    const response = await fetchImplementation(requestUrl, {
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
      },
      redirect: 'error',
      signal: AbortSignal.timeout(30_000),
    });
    if (!response.ok) {
      throw new Error(`Azure DevOps request failed with HTTP ${String(response.status)}.`);
    }
    const body = await response.json();
    if (!Array.isArray(body?.value)) {
      throw new Error('Azure DevOps response does not contain a value array.');
    }
    values.push(...body.value);

    const continuationToken = response.headers.get('x-ms-continuationtoken');
    if (continuationToken === null || continuationToken.length === 0) {
      requestUrl = undefined;
    } else {
      if (seenTokens.has(continuationToken)) {
        throw new Error('Azure DevOps repeated a continuation token.');
      }
      seenTokens.add(continuationToken);
      const nextUrl = new URL(initialUrl);
      nextUrl.searchParams.set('continuationToken', continuationToken);
      requestUrl = nextUrl.href;
    }
  }

  return values;
}

export async function getAzureJson(url, token, body, fetchImplementation = fetch) {
  const response = await fetchImplementation(url, {
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'application/json',
      ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
    },
    ...(body === undefined ? {} : { method: 'POST', body: JSON.stringify(body) }),
    redirect: 'error',
    signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) {
    throw new Error(`Azure DevOps request failed with HTTP ${String(response.status)}.`);
  }
  return response.json();
}

export function createProjectApiUrl(collectionUri, projectId, path, query) {
  const base = collectionUri.endsWith('/') ? collectionUri : `${collectionUri}/`;
  const url = new URL(`${encodeURIComponent(projectId)}/${path}`, base);
  for (const [key, value] of Object.entries(query)) {
    url.searchParams.set(key, value);
  }
  return url.href;
}

export async function resolveCiDefinitionId(
  { collectionUri, projectId, repositoryId },
  token,
  fetchImplementation = fetch,
) {
  const yamlPath = 'azure-pipelines-ci.yml';
  const url = createProjectApiUrl(collectionUri, projectId, '_apis/build/definitions', {
    repositoryId,
    repositoryType: 'TfsGit',
    includeAllProperties: 'true',
    'api-version': '7.1',
  });
  const definitions = await getAzurePages(url, token, fetchImplementation);
  const matches = definitions.filter(
    (definition) =>
      definition?.repository?.id === repositoryId &&
      definition?.repository?.type === 'TfsGit' &&
      [yamlPath, `/${yamlPath}`].includes(definition?.process?.yamlFilename),
  );

  const id = matches[0]?.id;
  if (matches.length !== 1 || !Number.isSafeInteger(id) || id <= 0) {
    throw new Error(
      `Expected exactly one readable CI pipeline using ${yamlPath} in this repository.`,
    );
  }
  return id;
}
