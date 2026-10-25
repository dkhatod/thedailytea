import { expect, test } from '@playwright/test';

test('reference navigation keeps writing intact and source notes are saved deliberately', async ({ page }) => {
	const errors: string[] = [];
	page.on('pageerror', (e) => errors.push(e.message));
	await page.goto('/studies/notebook');
	await expect(page.getByRole('dialog', { name: 'Attention needs an ending' })).toBeVisible();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	await expect(editor).toBeVisible();
	const draft = 'My unfinished thought about attention.\n\n[[A stopping point]]';
	await editor.fill(draft);
	await editor.evaluate((el: HTMLTextAreaElement) => el.setSelectionRange(12, 12));
	await page.getByRole('button', { name: 'Open Walking makes room for thought', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Reference material' })).toContainText('Walking makes room for thought');
	await expect(editor).toHaveValue(draft);
	expect(await editor.evaluate((el: HTMLTextAreaElement) => el.selectionStart)).toBe(12);
	await page.getByRole('button', { name: 'Read source beside note' }).click();
	await expect(page.getByRole('region', { name: 'Reference material' })).toContainText('At the end of a printed newspaper');
	await expect(editor).toHaveValue(draft);
	await page.getByRole('button', { name: '← Highlights & comments', exact: true }).click();
	await page.getByRole('button', { name: 'Comments', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(2);
	await page.getByRole('button', { name: 'Highlights', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(3);
	await page.getByRole('button', { name: 'Keep for reference' }).first().click();
	await expect(page.getByRole('button', { name: 'Remove from references' }).first()).toBeVisible();
	await expect(page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'Open Attention needs an ending', exact: true })).toHaveCount(0);
	await page.getByRole('button', { name: 'Save note', exact: true }).click();
	await expect(page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'Open Attention needs an ending', exact: true })).toBeVisible();
	await page.reload();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(editor).toHaveValue(draft);
	expect(errors).toEqual([]);
});

test('inline note search links without leaving the draft and duplicate titles are rejected', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	await editor.fill('Connect this to [[walk');
	await expect(page.getByRole('button', { name: 'Link Walking makes room for thought' })).toBeVisible();
	await page.getByRole('button', { name: 'Link Walking makes room for thought' }).click();
	await expect(editor).toHaveValue('Connect this to [[Walking makes room for thought]]');
	await page.getByRole('button', { name: 'New note', exact: true }).click();
	await page.getByRole('textbox', { name: 'Note title' }).fill(' a stopping point ');
	await page.getByRole('button', { name: 'Create note', exact: true }).click();
	await expect(page.getByRole('alert')).toContainText('already exists');
});

test('narrow screens keep references usable without horizontal overflow', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('button', { name: 'Library', exact: true }).click();
	await page.getByRole('button', { name: 'Open Walking makes room for thought', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Reference material' })).toBeVisible();
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('only in-note links show hover previews and formatted references show lists and callouts', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const library = page.getByRole('navigation', { name: 'Note library' });
	await library.getByRole('button', { name: 'Open A stopping point', exact: true }).hover();
	await expect(page.getByRole('tooltip')).toHaveCount(0);
	await library.getByRole('button', { name: 'Open A stopping point', exact: true }).click();
	const reference = page.getByRole('region', { name: 'Reference material' });
	await expect(reference.getByRole('listitem')).toHaveCount(2);
	await expect(reference.locator('.callout')).toContainText('A question to return to');
	await reference.getByRole('link', { name: 'Walking makes room for thought' }).hover();
	await expect(page.getByRole('tooltip')).toContainText('Walking makes room for thought');
	await page.keyboard.press('Escape');
	await expect(page.getByRole('tooltip')).toHaveCount(0);
});

test('real reader annotations do not create a source note and survive switching to writing', async ({ page }) => {
	await page.goto('/studies/notebook');
	await expect(page.getByRole('button', { name: 'Write', exact: true })).toBeEnabled();
	await page.locator('[data-block-index="4"]').focus();
	await page.keyboard.press('h');
	await expect(page.getByRole('button', { name: 'Notes 4 marks' })).toBeVisible();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(4);
	await expect(page.getByRole('button', { name: 'Save note', exact: true })).toBeDisabled();
	await expect(page.getByRole('button', { name: 'Open Attention needs an ending', exact: true })).toHaveCount(0);
});

test('failed browser storage keeps the draft in the tab without falsely saving it', async ({ page }) => {
	await page.addInitScript(() => { const original = Storage.prototype.setItem; Storage.prototype.setItem = function(key, value) { if (key === 'tdt-study-notebook-v1') throw new DOMException('Study storage denied', 'QuotaExceededError'); original.call(this, key, value); }; });
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	await editor.fill('This thought must remain available for download.');
	await page.getByRole('button', { name: 'Save note', exact: true }).click();
	await expect(page.locator('.writing-footer')).toContainText('storage is unavailable');
	await expect(editor).toHaveValue('This thought must remain available for download.');
	await expect(page.getByRole('button', { name: 'Open Attention needs an ending', exact: true })).toHaveCount(0);
	const downloaded = page.waitForEvent('download');
	await page.getByRole('button', { name: 'Download .md' }).click();
	expect((await downloaded).suggestedFilename()).toBe('Attention needs an ending.md');
});

test('new drafts remain resumable, searchable and linkable after reload, even before writing', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('button', { name: 'New note', exact: true }).click();
	await page.getByRole('textbox', { name: 'Note title' }).fill('Fresh thought');
	await page.getByRole('button', { name: 'Create note', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'Fresh thought', exact: true })).toBeVisible();
	await page.reload();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('searchbox', { name: 'Search all notes' }).fill('Fresh thought');
	await page.getByRole('button', { name: 'Resume draft Fresh thought', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'Fresh thought', exact: true })).toBeVisible();
	await page.getByRole('button', { name: '← Return to previous writing', exact: true }).click();
	await page.getByRole('textbox', { name: 'Markdown note' }).fill('Connect [[Fresh');
	await expect(page.getByRole('button', { name: 'Link Fresh thought' })).toBeVisible();
});

test('deleted highlights do not leave broken kept references', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('button', { name: 'Keep for reference' }).first().click();
	await expect(page.locator('.kept-material')).toBeVisible();
	await page.getByRole('button', { name: '← Read article', exact: true }).click();
	await page.getByRole('button', { name: 'Notes 3 marks' }).click();
	await page.getByRole('button', { name: 'Remove', exact: true }).first().click();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.locator('.kept-material')).toHaveCount(0);
	await expect(page.getByTestId('capture')).toHaveCount(2);
});

test('reader position returns with the draft when moving between reading and writing', async ({ page }) => {
	await page.goto('/studies/notebook');
	await expect(page.getByRole('button', { name: 'Write', exact: true })).toBeEnabled();
	const surface = page.locator('.article-surface');
	await surface.evaluate((el) => { el.scrollTop = 300; });
	const position = await surface.evaluate((el) => el.scrollTop);
	expect(position).toBeGreaterThan(0);
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('textbox', { name: 'Markdown note' }).fill('Keep this thought and my reading position.');
	await page.getByRole('button', { name: '← Read article', exact: true }).click();
	await expect.poll(() => surface.evaluate((el) => el.scrollTop)).toBe(position);
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Markdown note' })).toHaveValue('Keep this thought and my reading position.');
});
