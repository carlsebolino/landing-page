import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test('has no detectable WCAG A or AA violations on the starter page', async ({ page }) => {
  await page.goto('/');

  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
    .analyze();

  expect(results.violations).toEqual([]);
});
