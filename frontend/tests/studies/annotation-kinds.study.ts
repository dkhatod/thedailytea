import { expect, test } from '@playwright/test';

test('comment-only, highlight-only and both retain separate article meanings', async ({ page }) => {
  await page.goto('/studies/notebook');
  await expect(page.getByRole('button', { name: 'Notebook', exact: true })).toBeEnabled();
  const commentOnly = page.locator('mark[data-mark-id="mark-fragments"]');
  await expect(commentOnly).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await expect(commentOnly.getByRole('button', { name: 'Open comment' })).toBeVisible();
  await expect(page.locator('mark[data-mark-id="mark-margin"]').getByRole('button')).toHaveCount(0);
  await expect(page.locator('mark[data-mark-id="mark-stop"]')).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  const block = page.locator('[data-block-index="4"]');
  await block.focus();
  await page.keyboard.press('n');
  await page.getByPlaceholder('Add a comment…', { exact: true }).fill('Comment without forced highlighting.');
  await page.getByRole('button', { name: 'Save comment', exact: true }).click();
  await expect(block.locator('mark')).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await page.getByRole('button', { name: 'Hide comments', exact: true }).click();
  await block.focus();
  await page.keyboard.press('h');
  await expect(block.locator('mark')).toHaveCount(1);
  await expect(block.locator('mark')).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await expect(block.getByRole('button', { name: 'Open comment' })).toBeVisible();
  await page.getByRole('button', { name: 'Notebook', exact: true }).click();
  await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
  await expect(page.locator('.comments-count')).toHaveText('3 comments');
  await expect(page.getByTestId('capture')).toHaveCount(3);
});
