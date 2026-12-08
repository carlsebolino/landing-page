import { parseArguments, requireArgument, setAzureVariable } from './lib/cli.mjs';
import {
  assertDistinctSlotOrigins,
  checkSiteDeployment,
  readVersionMarker,
  retry,
  SmokeHttpError,
} from './lib/smoke-check.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const baseUrl = requireArgument(argumentsMap, 'base-url');
const options = {
  headerName: process.env.SMOKE_AUTH_HEADER_NAME,
  headerValue: process.env.SMOKE_AUTH_HEADER_VALUE,
};
const attempts = Number(argumentsMap.get('attempts') ?? '3');
const delayMilliseconds = Number(argumentsMap.get('delay-ms') ?? '5000');
const expectedSourceVersion = requireArgument(argumentsMap, 'expected-source-version');
const expectedBuildRunId = requireArgument(argumentsMap, 'expected-build-run-id');
assertDistinctSlotOrigins(requireArgument(argumentsMap, 'staging-url'), baseUrl);

let marker;
try {
  marker = await retry(() => readVersionMarker(baseUrl, options), attempts, delayMilliseconds);
} catch (error) {
  if (
    argumentsMap.get('allow-missing')?.toLowerCase() !== 'true' ||
    !(error instanceof SmokeHttpError) ||
    error.status !== 404
  ) {
    throw error;
  }
  setAzureVariable('previousVersionKnown', 'false');
  setAzureVariable('alreadyDeployed', 'false');
  console.log('Approved first deployment: production has no version marker.');
}

if (marker !== undefined) {
  await retry(() => checkSiteDeployment(baseUrl, marker, options), attempts, delayMilliseconds);
  const alreadyDeployed =
    marker.sourceVersion === expectedSourceVersion && marker.buildRunId === expectedBuildRunId;
  setAzureVariable('previousVersionKnown', 'true');
  setAzureVariable('previousSourceVersion', marker.sourceVersion);
  setAzureVariable('previousBuildRunId', marker.buildRunId);
  setAzureVariable('alreadyDeployed', String(alreadyDeployed));
  console.log('Verified the current production deployment and captured its identity.');
  if (alreadyDeployed) {
    setAzureVariable('productionSmokePassed', 'true');
    console.log('The selected CI package is already serving successfully in production.');
  }
}
