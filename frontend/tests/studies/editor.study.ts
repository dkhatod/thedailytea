import { expect, test } from '@playwright/test';

test('Write uses real Live Preview and source, Read and reader round trips retain body and undo', async ({ page }) => {
	const external: string[] = [];
	page.on('request', (request) => {
		if (!new URL(request.url()).hostname.match(/^(127\.0\.0\.1|localhost)$/)) external.push(request.url());
	});
	await page.goto('/studies/notebook');
	await page.getByRole('button', { name: 'Notebook', exact: true }).click();
	await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
	await expect(page.locator('.cm-editor')).toHaveCount(1);
	const editor = page.getByRole('textbox', { name: 'Markdown note', exact: true });
	await expect(editor).toBeVisible();
	// One toggle with a pressed state, not a menu.
	const setSource = async (on: boolean) => {
		const toggle = page.getByRole('button', { name: 'Markdown source', exact: true });
		if ((await toggle.getAttribute('aria-pressed')) !== String(on)) await toggle.click();
	};
	await expect(page.getByRole('button', { name: 'Markdown source', exact: true })).toHaveAttribute('aria-pressed', 'false');
	await editor.fill('# Heading\n\n**bold**\n\nEditing here');
	await page.keyboard.press('ControlOrMeta+End');
	await expect(page.locator('.cm-strong')).toContainText('bold');
	// The library keeps syntax in the DOM for selection, hiding it visually.
	await expect(editor.locator('.cm-formatting-inline').first()).toHaveCSS('opacity', '0');
	const node = await page.locator('.cm-editor').elementHandle();
	await setSource(true);
	await expect(editor).toContainText('**bold**');
	await editor.press('ControlOrMeta+End');
	await editor.press('End');
	// Separate this edit from the initial fill's history group.
	await page.waitForTimeout(600);
	await editor.pressSequentially(' retained');
	await setSource(false);
	await editor.focus();
	await editor.press('ControlOrMeta+z');
	await setSource(true);
	await expect(editor).not.toContainText('retained');
	await expect(editor).toContainText('Editing here');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await expect(editor).toBeHidden();
	await expect(page.locator('.writing-panel .note-prose strong')).toContainText('bold');
	await page.getByRole('button', { name: 'Edit note', exact: true }).click();
	await expect(editor).toContainText('Editing here');
	expect(await node?.evaluate((element) => element === document.querySelector('.cm-editor'))).toBe(true);
	await page.getByRole('button', { name: '← Read article', exact: true }).click();
	await page.getByRole('button', { name: 'Back to notebook', exact: true }).click();
	await expect(editor).toContainText('Editing here');
	// Images stay Markdown text: the study must not fetch remote previews.
	await editor.fill('![remote](https://example.com/editor-preview.png)\n\nEnd');
	await setSource(false);
	await page.waitForTimeout(300);
	expect(external).toEqual([]);
});

test('each note keeps its own undo history when editing targets change', async ({ page }) => {
 await page.goto('/studies/notebook');
 await page.getByRole('button', { name: 'Notebook', exact: true }).click();
 await page.locator('.start-writing').getByRole('button', { name: 'New note', exact: true }).click();
 const editor = page.getByRole('textbox', { name: 'Markdown note', exact: true });
 await editor.fill('First thought'); await editor.press('ControlOrMeta+End');
 await page.waitForTimeout(600); await editor.pressSequentially(' continued');
 await page.locator('.note-bar').getByRole('button', { name: 'New note', exact: true }).click();
 await editor.fill('A different note'); await editor.press('ControlOrMeta+z');
 await expect(editor).not.toContainText('First thought');
 await expect(editor).not.toContainText('A different note');
 await page.getByRole('button', { name: 'Back', exact: true }).click();
 await expect(editor).toContainText('First thought continued');
 await editor.press('ControlOrMeta+z');
 await expect(editor).toContainText('First thought');
 await expect(editor).not.toContainText('continued');
});
