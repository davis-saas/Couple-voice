import { expect, test } from '@playwright/test';

test('first-run fixture shows the heading and the version', async ({ page }) => {
  await page.goto('/?fixture=first-run');
  await expect(page.getByRole('heading', { name: 'Couple Voice' })).toBeVisible();
  await expect(page.getByText('Version 0.1.0')).toBeVisible();
  await page.screenshot({ path: 'test-results/first-run.png' });
});
