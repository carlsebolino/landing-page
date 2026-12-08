import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI === undefined ? 0 : 2,
  ...(process.env.CI === undefined ? {} : { workers: 1 }),
  reporter:
    process.env.CI === undefined
      ? [['list'], ['html', { open: 'never' }]]
      : [['line'], ['junit', { outputFile: 'test-results/playwright-junit.xml' }], ['html']],
  use: {
    baseURL: 'http://127.0.0.1:4173',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: {
    command: 'node ./node_modules/vite/bin/vite.js preview --host 127.0.0.1',
    url: 'http://127.0.0.1:4173/version.json',
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
