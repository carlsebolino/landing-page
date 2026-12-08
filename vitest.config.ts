import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['tests/unit/**/*.test.ts', 'tests/pipelines/**/*.test.mjs'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'json-summary', 'lcov', 'cobertura'],
      include: ['src/**/*.ts', 'pipelines/scripts/lib/*.mjs'],
      thresholds: {
        branches: 80,
        functions: 80,
        lines: 80,
        statements: 80,
      },
    },
    ...(process.env.CI === undefined
      ? { reporters: ['default'] }
      : { reporters: ['default', 'junit'], outputFile: 'test-results/vitest-junit.xml' }),
  },
});
