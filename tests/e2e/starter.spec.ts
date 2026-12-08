import { expect, test } from '@playwright/test';

test('serves the starter page and its built stylesheet without browser errors', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  page.on('console', (message) => {
    if (message.type() === 'error') {
      errors.push(message.text());
    }
  });
  const stylesheet = page.waitForResponse((response) =>
    /^\/assets\/.+\.css$/u.test(new URL(response.url()).pathname),
  );

  const response = await page.goto('/');
  expect(response?.ok()).toBe(true);
  await expect(page).toHaveTitle('Enterprise Frontend Starter');
  await expect(
    page.getByRole('main').getByRole('heading', { level: 1, name: 'Enterprise Frontend Starter' }),
  ).toBeVisible();
  expect((await stylesheet).ok()).toBe(true);
  expect(errors).toEqual([]);
});

test('fits the starter page into a narrow viewport', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto('/');

  await expect(page.getByRole('heading', { level: 1 })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test('serves a non-sensitive build identity marker', async ({ request }) => {
  const response = await request.get('/version.json');
  expect(response.ok()).toBe(true);
  await expect(response.json()).resolves.toMatchObject({
    schemaVersion: 1,
    sourceVersion: process.env.BUILD_SOURCEVERSION ?? 'local-development',
    buildRunId: process.env.BUILD_BUILDID ?? 'local-development',
  });
});

test('returns 404 for a missing static asset', async ({ request }) => {
  const response = await request.get('/assets/missing-starter-file.css');
  expect(response.status()).toBe(404);
});
