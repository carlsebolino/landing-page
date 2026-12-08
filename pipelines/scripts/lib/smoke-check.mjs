const SHA_PATTERN = /^(?:[a-f\d]{40}|[a-f\d]{64})$/u;
const RUN_ID_PATTERN = /^[1-9]\d*$/u;

export class SmokeHttpError extends Error {
  constructor(url, status) {
    super(`${url} returned HTTP ${status}.`);
    this.status = status;
  }
}

function siteOrigin(baseUrl) {
  const url = new URL(baseUrl);
  if (
    url.protocol !== 'https:' ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== '/'
  ) {
    throw new Error('The smoke-check URL must be an HTTPS origin.');
  }
  return url.origin;
}

export function assertDistinctSlotOrigins(stagingUrl, productionUrl) {
  if (siteOrigin(stagingUrl) === siteOrigin(productionUrl)) {
    throw new Error('Staging and production must have distinct HTTPS origins.');
  }
}

function createHeaders(headerName, headerValue) {
  const name = headerName === '$(SMOKE_AUTH_HEADER_NAME)' ? '' : (headerName ?? '');
  const value = headerValue === '$(SMOKE_AUTH_HEADER_VALUE)' ? '' : (headerValue ?? '');
  if (Boolean(name) !== Boolean(value)) {
    throw new Error('Configure both smoke authentication header variables together.');
  }
  if (name && (!/^[a-z\d!#$%&'*+.^_`|~-]+$/iu.test(name) || !/^[\x20-\x7e]+$/u.test(value))) {
    throw new Error('Smoke authentication header configuration contains invalid characters.');
  }
  return {
    'Cache-Control': 'no-cache',
    ...(name ? { [name]: value } : {}),
  };
}

async function fetchChecked(url, options, fetchImplementation) {
  const response = await fetchImplementation(url, {
    ...options,
    redirect: 'manual',
    signal: AbortSignal.timeout(15_000),
  });
  if (!response.ok) {
    await response.body?.cancel();
    throw new SmokeHttpError(url, response.status);
  }
  return response;
}

export async function readVersionMarker(baseUrl, options = {}, fetchImplementation = fetch) {
  const markerUrl = `${siteOrigin(baseUrl)}/version.json`;
  const response = await fetchChecked(
    markerUrl,
    { headers: createHeaders(options.headerName, options.headerValue) },
    fetchImplementation,
  );
  const marker = await response.json();
  if (
    marker?.schemaVersion !== 1 ||
    typeof marker?.sourceVersion !== 'string' ||
    !SHA_PATTERN.test(marker.sourceVersion) ||
    typeof marker?.buildRunId !== 'string' ||
    !RUN_ID_PATTERN.test(marker.buildRunId)
  ) {
    throw new Error('The deployed version marker is malformed.');
  }
  return marker;
}

export function assertDeploymentIdentity(marker, expected) {
  if (marker.sourceVersion !== expected.sourceVersion) {
    throw new Error(
      `Source version mismatch: expected ${expected.sourceVersion}, received ${marker.sourceVersion}.`,
    );
  }
  if (marker.buildRunId !== expected.buildRunId) {
    throw new Error(
      `Build run mismatch: expected ${expected.buildRunId}, received ${marker.buildRunId}.`,
    );
  }
  return marker;
}

export async function checkSiteDeployment(
  baseUrl,
  expected,
  options = {},
  fetchImplementation = fetch,
) {
  const origin = siteOrigin(baseUrl);
  const headers = createHeaders(options.headerName, options.headerValue);
  const pageResponse = await fetchChecked(`${origin}/`, { headers }, fetchImplementation);
  const page = await pageResponse.text();
  if (
    !pageResponse.headers.get('content-type')?.startsWith('text/html') ||
    !/<title>\s*[^<\s][^<]*<\/title>/iu.test(page) ||
    !page.includes('id="main-content"')
  ) {
    throw new Error('The deployed page does not contain the expected site content.');
  }

  const assetPaths = [...page.matchAll(/(?:href|src)="([^"?]+\.(?:css|js))"/gu)].map(
    (match) => match[1],
  );
  if (!assetPaths.some((path) => path.endsWith('.css'))) {
    throw new Error('The deployed page does not reference a stylesheet.');
  }
  for (const assetPath of assetPaths) {
    const assetUrl = new URL(assetPath, `${origin}/`);
    if (assetUrl.origin !== origin || !assetUrl.pathname.startsWith('/assets/')) {
      throw new Error('The deployed page references an asset outside the site assets directory.');
    }
    const response = await fetchChecked(assetUrl.href, { headers }, fetchImplementation);
    const mime = response.headers.get('content-type')?.split(';')[0]?.trim().toLowerCase();
    const expectedMime = assetPath.endsWith('.css')
      ? ['text/css']
      : ['application/javascript', 'text/javascript'];
    if (!expectedMime.includes(mime)) {
      await response.body?.cancel();
      throw new Error(`${assetUrl.pathname} returned an unexpected asset content type.`);
    }
    if ((await response.arrayBuffer()).byteLength === 0) {
      throw new Error(`${assetUrl.pathname} returned an empty asset.`);
    }
  }

  const marker = await readVersionMarker(baseUrl, options, fetchImplementation);
  return assertDeploymentIdentity(marker, expected);
}

export async function retry(operation, attempts, delayMilliseconds) {
  let lastError;
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      return await operation();
    } catch (error) {
      lastError = error;
      if (attempt < attempts) {
        await new Promise((resolve) => setTimeout(resolve, delayMilliseconds));
      }
    }
  }
  throw lastError instanceof Error ? lastError : new Error('Smoke check failed.');
}
