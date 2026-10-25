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

test('attached sources combine captures and source/type filters without changing writing', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	await editor.fill('Two sources, one unfinished thought.');
	await editor.evaluate((el: HTMLTextAreaElement) => el.setSelectionRange(6, 6));
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	await expect(page.getByTestId('capture')).toHaveCount(5);
	await expect(page.getByRole('region', { name: 'References from The long way home', exact: true })).toBeVisible();
	await expect(editor).toHaveValue('Two sources, one unfinished thought.');
	expect(await editor.evaluate((el: HTMLTextAreaElement) => el.selectionStart)).toBe(6);
	await page.getByRole('button', { name: 'Comments', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(3);
	await expect(page.locator('.capture-groups .capture-quote')).toHaveCount(3);
	await page.getByRole('combobox', { name: 'Filter references by source' }).selectOption({ label: 'The long way home' });
	await expect(page.getByTestId('capture')).toHaveCount(1);
	await expect(page.getByTestId('capture')).toContainText('Walking makes room for thoughts');
	await page.getByRole('button', { name: 'Highlights', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(2);
	await expect(page.getByTestId('capture').first()).not.toContainText('A change in pace might');
	await expect(editor).toHaveValue('Two sources, one unfinished thought.');
});

test('removing a source preserves kept quote/comment context after reload', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	const body = '> Walking makes room for thoughts.\n\nThis quotation is my writing, not a source filter.';
	await editor.fill(body);
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	const walking = page.getByRole('region', { name: 'References from The long way home', exact: true });
	await walking.getByRole('button', { name: 'Keep for reference', exact: true }).first().click();
	await page.getByRole('combobox', { name: 'Filter references by source' }).selectOption({ label: 'The long way home' });
	await page.getByRole('button', { name: 'Remove source The long way home', exact: true }).click();
	await expect(page.getByRole('combobox', { name: 'Filter references by source' })).toHaveValue('');
	await expect(walking).toHaveCount(0);
	await expect(page.getByTestId('capture')).toHaveCount(3);
	const kept = page.getByRole('region', { name: 'Kept for this note', exact: true });
	await expect(kept).toContainText('Walking makes room for thoughts');
	await expect(kept).toContainText('A change in pace might');
	await expect(kept.getByRole('button', { name: 'Read passage in The long way home', exact: true })).toBeVisible();
	await expect(editor).toHaveValue(body);
	await page.reload();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(kept).toContainText('Walking makes room for thoughts');
	await expect(page.getByTestId('capture')).toHaveCount(3);
	await expect(editor).toHaveValue(body);
	await kept.getByRole('button', { name: 'Read passage in The long way home', exact: true }).click();
	await expect(page.getByRole('dialog', { name: 'The long way home', exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Notes 2 marks', exact: true })).toBeVisible();
});

test('another source opens in the real reader and returns with independent annotations and reading position', async ({ page }) => {
	await page.goto('/studies/notebook');
	await expect(page.getByRole('button', { name: 'Write', exact: true })).toBeEnabled();
	await page.locator('.article-surface').evaluate((el) => { el.scrollTop = 300; });
	const position = await page.locator('.article-surface').evaluate((el) => el.scrollTop);
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	const editor = page.getByRole('textbox', { name: 'Markdown note' });
	await editor.fill('Keep my thought while I annotate a different source.');
	await editor.evaluate((el: HTMLTextAreaElement) => el.setSelectionRange(8, 8));
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	await page.getByRole('region', { name: 'References from The long way home', exact: true }).getByRole('button', { name: 'Open The long way home in reader', exact: true }).click();
	await expect(page.getByRole('dialog', { name: 'The long way home', exact: true })).toBeVisible();
	await page.locator('[data-block-index="2"]').focus();
	await page.keyboard.press('h');
	await page.getByRole('button', { name: 'Notes 3 marks', exact: true }).click();
	await page.getByRole('button', { name: 'Add note', exact: true }).last().click();
	await page.getByRole('textbox', { name: 'Edit note', exact: true }).fill('A pause I can return to.');
	await page.getByRole('button', { name: 'Save', exact: true }).click();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(editor).toHaveValue('Keep my thought while I annotate a different source.');
	expect(await editor.evaluate((el: HTMLTextAreaElement) => el.selectionStart)).toBe(8);
	await page.getByRole('combobox', { name: 'Filter references by source' }).selectOption({ label: 'The long way home' });
	await page.getByRole('button', { name: 'Comments', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(2);
	await expect(page.getByTestId('capture').last()).toContainText('A pause I can return to.');
	await page.getByRole('combobox', { name: 'Filter references by source' }).selectOption({ label: 'Attention needs an ending' });
	await expect(page.getByTestId('capture')).toHaveCount(2);
	await page.getByRole('region', { name: 'References from Attention needs an ending', exact: true }).getByRole('button', { name: 'Open Attention needs an ending in reader', exact: true }).click();
	await expect.poll(() => page.locator('.article-surface').evaluate((el) => el.scrollTop)).toBe(position);
	await expect(page.getByRole('button', { name: 'Notes 3 marks', exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Comments', exact: true })).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByRole('combobox', { name: 'Filter references by source' })).toHaveValue('source-article');
});

test('existing v1 drafts and annotations migrate without losing their original source', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('textbox', { name: 'Markdown note' }).fill('An existing study draft.');
	await page.getByRole('button', { name: 'Keep for reference', exact: true }).first().click();
	await page.evaluate(() => {
		const data = JSON.parse(localStorage.getItem('tdt-study-notebook-v1')!);
		delete data.version;
		data.marks = data.marks.filter((m: { id: string }) => ['mark-stop', 'mark-margin', 'mark-fragments'].includes(m.id)).map((m: Record<string, unknown>) => { const { sourceId, ...legacy } = m; void sourceId; return legacy; });
		localStorage.setItem('tdt-study-notebook-v1', JSON.stringify(data));
	});
	await page.reload();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Markdown note' })).toHaveValue('An existing study draft.');
	await expect(page.getByTestId('capture')).toHaveCount(3);
	await expect(page.getByRole('region', { name: 'Kept for this note', exact: true })).toContainText('A stopping point');
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	await expect(page.getByTestId('capture')).toHaveCount(5);
});

test('a note without sources does not borrow unrelated article annotations', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.getByRole('button', { name: 'Open Friction can protect intention', exact: true }).click();
	await page.getByRole('button', { name: 'Write in this note', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(0);
	await expect(page.getByRole('region', { name: 'Reference material' })).toContainText('Add a source');
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'Attention needs an ending' });
	await expect(page.getByTestId('capture')).toHaveCount(3);
});

test('deleting an inspected capture never substitutes an unrelated source document', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	const walking = page.getByRole('region', { name: 'References from The long way home', exact: true });
	await walking.getByRole('button', { name: 'Keep for reference', exact: true }).first().click();
	await walking.locator('.capture-quote').first().click();
	await expect(page.locator('.source-document')).toContainText('The long way home');
	await page.getByRole('button', { name: 'Open in reader', exact: true }).click();
	await page.getByRole('button', { name: 'Notes 2 marks', exact: true }).click();
	await page.getByRole('button', { name: 'Remove', exact: true }).first().click();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.locator('.source-document')).toHaveCount(0);
	await expect(page.getByRole('region', { name: 'Kept for this note', exact: true })).toHaveCount(0);
	await expect(walking.getByTestId('capture')).toHaveCount(1);
});

test('leaving the reader restores a useful keyboard target for writing, reading and library views', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByRole('textbox', { name: 'Markdown note' })).toBeFocused();
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await page.getByRole('button', { name: '← Read article', exact: true }).click();
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await expect(page.getByRole('heading', { name: 'Attention needs an ending', level: 1 })).toBeFocused();
	await page.getByRole('button', { name: '← Read article', exact: true }).click();
	await page.getByRole('button', { name: 'Library', exact: true }).click();
	await expect(page.getByRole('searchbox', { name: 'Search all notes', exact: true })).toBeFocused();
});

test('keyboard source removal keeps focus in Sources, including when removing the last source', async ({ page }) => {
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	await page.getByRole('button', { name: 'Remove source The long way home', exact: true }).focus();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('button', { name: 'Remove source Attention needs an ending', exact: true })).toBeFocused();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('combobox', { name: 'Add source', exact: true })).toBeFocused();
	await expect(page.getByTestId('capture')).toHaveCount(0);
});

test('multi-source controls and kept references work on a fresh narrow viewport', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Write', exact: true }).click();
	await page.locator('summary').filter({ hasText: 'Properties' }).click();
	await page.getByRole('combobox', { name: 'Add source', exact: true }).selectOption({ label: 'The long way home' });
	await page.getByRole('button', { name: /^References/ }).click();
	await page.getByRole('combobox', { name: 'Filter references by source' }).selectOption({ label: 'The long way home' });
	await page.getByRole('button', { name: 'Comments', exact: true }).click();
	await expect(page.getByTestId('capture')).toHaveCount(1);
	await page.getByRole('button', { name: 'Keep for reference', exact: true }).click();
	await page.getByRole('button', { name: 'Remove source The long way home', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Kept for this note', exact: true })).toContainText('Walking makes room for thoughts');
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
