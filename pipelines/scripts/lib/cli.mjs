export function parseArguments(argv) {
  const argumentsMap = new Map();

  for (let index = 0; index < argv.length; index += 1) {
    const key = argv[index];
    if (typeof key !== 'string' || !key.startsWith('--')) {
      throw new Error(`Unexpected argument: ${String(key)}`);
    }
    const value = argv[index + 1];
    if (typeof value !== 'string' || value.startsWith('--')) {
      throw new Error(`Missing value for ${key}`);
    }
    argumentsMap.set(key.slice(2), value);
    index += 1;
  }

  return argumentsMap;
}

export function requireArgument(argumentsMap, key) {
  const value = argumentsMap.get(key);
  if (typeof value !== 'string' || value.length === 0) {
    throw new Error(`Missing required argument --${key}`);
  }
  return value;
}

export function requireEnvironment(name) {
  const value = process.env[name];
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Required environment variable ${name} is not set.`);
  }
  return value.trim();
}

export function setAzureVariable(name, value, options = {}) {
  const flags = [
    `variable=${name}`,
    ...(options.isOutput === true ? ['isOutput=true'] : []),
    ...(options.isSecret === true ? ['issecret=true'] : []),
  ];
  console.log(`##vso[task.setvariable ${flags.join(';')}]${value}`);
}
