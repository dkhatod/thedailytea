import { expect, test } from '@playwright/test';
import { FAKE_API, librarySpine, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('note references follow their own Back trail and edit only deliberately', async ({ page, baseURL, request }, testInfo) => {
	await openReferenceNotebook(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' My unfinished thought.');
	await page.getByRole('button', { name: 'Read Field note in the margin', exact: true }).click();
	const reference = page.getByRole('region', { name: 'Note reference', exact: true });
	await expect(reference.getByRole('heading', { name: 'Field note', exact: true })).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Working note');
	await expect(editor).toContainText('My unfinished thought.');
	await reference.getByRole('link', { name: 'Follow the next idea' }).click();
	await expect(reference.getByRole('heading', { name: 'Third note', exact: true })).toBeFocused();
	await page.getByRole('button', { name: 'Back to references', exact: true }).click();
	await expect(reference.getByRole('heading', { name: 'Field note', exact: true })).toBeFocused();
	await page.getByRole('button', { name: 'Back to references', exact: true }).click();
	await expect(reference).toHaveCount(0);
	await expect(page.getByRole('tab', { name: 'Comments', exact: true })).toBeFocused();
	await expect(editor).toContainText('My unfinished thought.');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).not.toContainText('My unfinished thought.');
	await page.getByRole('button', { name: 'Read Field note in the margin', exact: true }).click();
	await page.screenshot({ path: testInfo.outputPath('references-desktop.png'), fullPage: true });
	await reference.getByRole('button', { name: 'Edit this note', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Field note');
	await expect(reference).toHaveCount(0);
	await expect(editor).toContainText('Field writing.');
});

test('Links resolves title and id backlinks once and compares each notes own reading', async ({ page, baseURL, request }, testInfo) => {
	const { working, field } = await openReferenceNotebook(page, baseURL, request);
	let relatedReads = 0;
	await page.route('**/api/notes/*/kept', async (route) => { if (!route.request().url().endsWith(`/${working.id}/kept`)) relatedReads++; await route.continue(); });
	await page.getByRole('tab', { name: 'Links', exact: true }).click();
	const backlinks = page.getByRole('region', { name: 'Linked from other notes', exact: true });
	await expect(backlinks.getByRole('button', { name: 'Read Field note in the margin', exact: true })).toHaveCount(1);
	await expect(backlinks.getByRole('button', { name: 'Read Third note in the margin', exact: true })).toHaveCount(1);
	const related = page.getByRole('region', { name: 'Built from the same reading', exact: true });
	await expect(related.getByRole('button', { name: 'Read Field note in the margin', exact: true })).toBeVisible();
	await expect(related.getByRole('button')).toHaveCount(1);
	const before = relatedReads;
	await page.getByLabel('Markdown note').click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' A new paragraph.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(relatedReads).toBe(before);
	await backlinks.getByRole('button', { name: 'Read Field note in the margin', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Working note');
	await page.getByRole('button', { name: 'Back to references', exact: true }).click();
	await expect(page.getByRole('tab', { name: 'Links', exact: true })).toBeFocused();
	await expect(related.getByRole('button')).toHaveCount(1);
	expect(relatedReads).toBe(before);
	await page.screenshot({ path: testInfo.outputPath('links-desktop.png'), fullPage: true });
	const saved = await request.get(`${FAKE_API}/v1/notes/${field.id}/kept`, { headers: { cookie: `tdt_session=${session()}` } });
	expect((await saved.json()).marks).toHaveLength(1);
});

test('Links keeps verified relationships during partial failures and retries the unavailable note', async ({ page, baseURL, request }) => {
	const { third } = await openReferenceNotebook(page, baseURL, request);
	await page.route(`**/api/notes/${third.id}/kept`, (route) => route.fulfill({ status: 503, json: { code: 'unavailable' } }));
	await page.getByRole('tab', { name: 'Links', exact: true }).click();
	const related = page.getByRole('region', { name: 'Built from the same reading', exact: true });
	await expect(related.getByRole('button', { name: 'Read Field note in the margin', exact: true })).toBeVisible();
	await expect(related.getByRole('status')).toContainText('Some reading relationships could not be checked.');
	await page.unroute(`**/api/notes/${third.id}/kept`);
	let release: () => void = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	await page.route(`**/api/notes/${third.id}/kept`, async route => { await held; await route.continue(); });
	await related.getByRole('button', { name: 'Retry reading relationships', exact: true }).click();
	try {
		await expect(related.getByRole('status')).toHaveText('Checking reading relationships…');
		await expect(related.getByRole('button', { name: 'Read Field note in the margin', exact: true })).toBeVisible();
	} finally { release(); }
	await expect(related.getByRole('status')).toHaveCount(0);
	await expect(related.getByRole('button')).toHaveCount(1);
});

test('Links ignores a previous notes late relationship response', async ({ page, baseURL, request }) => {
	const { working, field, third, other, headers } = await openReferenceNotebook(page, baseURL, request);
	await request.put(`${FAKE_API}/v1/notes/${other.id}/sources/river-article`, { headers });
	let release: () => void = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let first = true;
	let waiting = false;
	await page.route(`**/api/notes/${field.id}/kept`, async route => {
		if (first) { first = false; waiting = true; await held; }
		await route.continue();
	});
	await page.getByRole('tab', { name: 'Links', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('button', { name: 'Open Third note', exact: true }).click();
		await expect(page.getByLabel('Note title')).toHaveValue('Third note');
		const related = page.getByRole('region', { name: 'Built from the same reading', exact: true });
		await expect(related.getByRole('button', { name: 'Read Other reading in the margin', exact: true })).toBeVisible();
		const response = page.waitForResponse(response => response.url().endsWith(`/${field.id}/kept`));
		release();
		await (await response).finished();
		await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))));
		await expect(related.getByRole('button')).toHaveCount(1);
		await expect(related.getByRole('button', { name: 'Read Other reading in the margin', exact: true })).toBeVisible();
		// The link renders as its label (live preview); the durable token is in the body.
		await expect(page.getByLabel('Markdown note')).toContainText('A durable reference');
		const saved = await request.get(`${FAKE_API}/v1/notes/${third.id}`, { headers });
		const stored = await saved.json();
		expect(stored.title).toBe('Third note');
		expect(stored.body).toContain(`[[id:${working.id}|A durable reference]]`);
	} finally { release(); }
});

test('margin keyboard navigation includes Links and wraps all three tabs', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const comments = page.getByRole('tab', { name: 'Comments', exact: true });
	const links = page.getByRole('tab', { name: 'Links', exact: true });
	await comments.focus();
	await page.keyboard.press('End');
	await expect(links).toBeFocused();
	await expect(links).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('ArrowRight');
	await expect(comments).toBeFocused();
	await page.keyboard.press('ArrowLeft');
	await expect(links).toBeFocused();
	await page.keyboard.press('Home');
	await expect(comments).toBeFocused();
});

test('library source search does not borrow the active notes kept material', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('searchbox', { name: 'Search all notes' }).fill('[sources:Town] title:"Other reading"');
	await expect(page.getByRole('button', { name: 'Open Other reading', exact: true })).toHaveCount(0);
	await expect(page.locator('.library-list .empty-copy')).toHaveText('No notes match. Try another phrase or tag.');
	await page.getByRole('searchbox', { name: 'Search all notes' }).fill('[sources:Town]');
	await expect(page.getByRole('button', { name: 'Open Working note', exact: true })).toBeVisible();
});

test('a reference preview does not discard an unfinished source comment', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: /^Read marked version of/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByRole('textbox', { name: 'Edit comment', exact: true }).fill('An unfinished source comment.');
	await page.getByRole('button', { name: 'Read Field note in the margin', exact: true }).click();
	await expect(source).not.toBeVisible();
	await page.getByRole('button', { name: 'Back to references', exact: true }).click();
	await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveValue('An unfinished source comment.');
});

test.describe('touch note references', () => {
	test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
	test('reference controls stay reachable without covering or replacing the writing', async ({ page, baseURL, request }, testInfo) => {
		await openReferenceNotebook(page, baseURL, request);
		await librarySpine(page).tap();
		const jump = page.getByRole('button', { name: 'Read Field note in the margin', exact: true });
		await expect(jump).toHaveCSS('width', '44px');
		await expect(jump).toHaveCSS('height', '44px');
		await jump.tap();
		await expect(page.getByRole('navigation', { name: 'Note library', exact: true })).toHaveCount(0);
		const reference = page.getByRole('region', { name: 'Note reference', exact: true });
		await expect(reference.getByRole('heading', { name: 'Field note', exact: true })).toBeFocused();
		await expect(page.locator('#writing-panel')).toHaveAttribute('inert', '');
		await reference.getByRole('link', { name: 'Follow the next idea' }).tap();
		await expect(reference.getByRole('heading', { name: 'Third note', exact: true })).toBeVisible();
		await page.screenshot({ path: testInfo.outputPath('references-touch.png'), fullPage: true });
		await reference.getByRole('button', { name: 'Edit this note', exact: true }).tap();
		await expect(reference).toHaveCount(0);
		await expect(page.locator('#writing-panel')).not.toHaveAttribute('inert', '');
		await expect(page.getByLabel('Note title')).toHaveValue('Third note');
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
	});
});
