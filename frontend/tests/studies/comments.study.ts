import { expect, test } from '@playwright/test';

test('comment underlines open quote context by keyboard, edit, delete and undo', async ({ page }) => {
	await page.goto('/studies/notebook');
	const indicator = page.getByRole('button', { name: 'Open comment', exact: true }).first();
	await expect(indicator).toBeVisible();
	await expect(indicator).toBeEnabled();
	await indicator.focus();
	await page.keyboard.press('Enter');
	const panel = page.locator('.article-surface .inline-notes');
	await expect(panel).toContainText('An ending might be a cue');
	await expect(panel).toContainText('A stopping point is permission');
	await panel.getByRole('button', { name: 'Edit comment', exact: true }).first().click();
	await panel.getByRole('textbox', { name: 'Edit comment', exact: true }).fill('A revised comment.');
	await panel.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(panel).toContainText('A revised comment.');
	await panel.getByRole('button', { name: 'Delete comment', exact: true }).first().click();
	await expect(panel).not.toContainText('A revised comment.');
	await expect(page.locator('mark[data-mark-id="mark-stop"]')).toBeVisible();
	await page.getByRole('button', { name: 'Undo', exact: true }).click();
	await expect(panel).toContainText('A revised comment.');
});

test('comment marks preserve text selection and block keyboard annotation', async ({ page }) => {
	await page.goto('/studies/notebook');
	await expect(page.getByRole('button', { name: 'Open comment', exact: true }).first()).toBeEnabled();
	const block = page.locator('[data-block-index="1"]');
	const text = await block.innerText();
	await block.evaluate((el) => { const range = document.createRange(); range.selectNodeContents(el); const selection = window.getSelection()!; selection.removeAllRanges(); selection.addRange(range); });
	await block.dispatchEvent('pointerup', { button: 0 });
	await expect(page.getByRole('toolbar', { name: 'Selected passage' })).toBeVisible();
	expect(await page.evaluate(() => window.getSelection()?.toString())).toBe(text);
	await page.getByRole('button', { name: 'Add comment', exact: true }).click();
	await page.getByPlaceholder('Add a comment…', { exact: true }).fill('Selected passage comment.');
	await page.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(page.locator('.article-surface .inline-notes')).toContainText('Selected passage comment.');
	await page.getByRole('button', { name: 'Hide comments', exact: true }).click();
	await page.locator('[data-block-index="4"]').focus();
	await page.keyboard.press('n');
	await expect(page.getByPlaceholder('Add a comment…', { exact: true })).toBeFocused();
});
