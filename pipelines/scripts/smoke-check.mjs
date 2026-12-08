import { parseArguments, requireArgument, setAzureVariable } from './lib/cli.mjs';
import {
  assertDeploymentIdentity,
  checkSiteDeployment,
  readVersionMarker,
  retry,
} from './lib/smoke-check.mjs';

const argumentsMap = parseArguments(process.argv.slice(2));
const resultVariable = argumentsMap.get('result-variable');
const baseUrl = requireArgument(argumentsMap, 'base-url');
const expected = {
  sourceVersion: requireArgument(argumentsMap, 'expected-source-version'),
  buildRunId: requireArgument(argumentsMap, 'expected-build-run-id'),
};
const options = {
  headerName: process.env.SMOKE_AUTH_HEADER_NAME,
  headerValue: process.env.SMOKE_AUTH_HEADER_VALUE,
};

try {
  await retry(
    () =>
      argumentsMap.get('identity-only') === 'true'
        ? readVersionMarker(baseUrl, options).then((marker) =>
            assertDeploymentIdentity(marker, expected),
          )
        : checkSiteDeployment(baseUrl, expected, options),
    Number(argumentsMap.get('attempts') ?? '6'),
    Number(argumentsMap.get('delay-ms') ?? '10000'),
  );

  if (resultVariable !== undefined) {
    setAzureVariable(resultVariable, 'true');
  }
  console.log('Deployment smoke check passed.');
} catch (error) {
  if (resultVariable === undefined) {
    throw error;
  }
  setAzureVariable(resultVariable, 'false');
  console.error(error instanceof Error ? error.message : 'Deployment smoke check failed.');
}
