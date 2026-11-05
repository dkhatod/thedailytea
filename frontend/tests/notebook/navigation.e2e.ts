import { expect, test } from '@playwright/test';
import { FAKE_API, openCommentNotebook, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

for (const width of [390, 900, 1440]) {
	test(`the settings gear is centered inside its square control at ${width}px`, async ({ page, baseURL }, testInfo) => {
		await page.setViewportSize({ width, height: 900 });
		await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
		await page.goto('/notes', { waitUntil: 'networkidle' });
		const settings = page.getByLabel('Settings', { exact: true });
		const geometry = () => settings.evaluate((element) => {
			const box = element.getBoundingClientRect();
			const icon = element.querySelector('svg')!.getBoundingClientRect();
			return { x: icon.x + icon.width / 2 - box.x - box.width / 2, y: icon.y + icon.height / 2 - box.y - box.height / 2, width: box.width, height: box.height, padding: getComputedStyle(element).padding };
		});
		const closed = await geometry();
		expect(Math.abs(closed.x), JSON.stringify(closed)).toBeLessThanOrEqual(0.5);
		expect(Math.abs(closed.y), JSON.stringify(closed)).toBeLessThanOrEqual(0.5);
		expect(Math.abs(closed.width - closed.height), JSON.stringify(closed)).toBeLessThanOrEqual(0.5);
		await settings.click();
		await expect(page.getByRole('group', { name: 'Account appearance', exact: true })).toBeVisible();
		const opened = await geometry();
		expect(Math.abs(opened.x)).toBeLessThanOrEqual(0.5);
		expect(Math.abs(opened.y)).toBeLessThanOrEqual(0.5);
		await page.screenshot({ path: testInfo.outputPath(`settings-${width}.png`), fullPage: true });
	});
}

test('read mode opens the note a [[link]] names', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', body: 'Compare with [[Walking makes room for thought]].' }
	});
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Walking makes room for thought' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);

	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Attention needs an ending' }).click();
	await page.getByRole('button', { name: 'Read note' }).click();

	// In read mode the link is a link, not body text.
	await page.getByRole('link', { name: 'Walking makes room for thought' }).click();
	await expect(page.getByRole('tab', { name: 'Walking makes room for thought' })).toBeVisible();
	// Reading is not writing: the editor comes back with the pencil.
	await expect(page.getByRole('button', { name: 'Edit note' })).toBeVisible();
});

test('a [[link]] in the live editor opens its note, unless the caret is inside it', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', body: 'Compare with [[Walking makes room for thought]].' }
	});
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room for thought' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Attention needs an ending' }).click();

	const editor = page.getByLabel('Markdown note');
	// The caret sits at the top, so the link shows its label and takes the pointer.
	const collapsed = editor.locator('.cm-wikilink.clickable');
	await expect(collapsed).toHaveText('Walking makes room for thought');
	await collapsed.click();
	await expect(page.getByLabel('Note title')).toHaveValue('Walking makes room for thought');
	// Writing stays writing: the target opens in the editor, not in read mode.
	await expect(page.getByRole('button', { name: 'Read note' })).toBeVisible();

	await page.getByRole('tab', { name: 'Attention needs an ending' }).click();
	// Below the only line, then back into `[[…]]`: the source shows so it can be edited.
	await editor.click();
	await page.keyboard.press('ArrowLeft');
	await page.keyboard.press('ArrowLeft');
	const source = editor.locator('.cm-wikilink').filter({ hasText: 'Walking' }).first();
	await expect(editor).toContainText('[[Walking makes room for thought]]');
	await source.click();
	await expect(page.getByLabel('Note title')).toHaveValue('Attention needs an ending');
});

test('a margin source opens in the full reader and returns with the writing intact', async ({ page, baseURL, request }) => {
	await openCommentNotebook(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' A thought kept while reading.');
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Read latest saved version of Town approves Main Street bike corridor after two-year debate' }).click();
	await page.getByRole('button', { name: 'Open in full reader', exact: true }).click();
	const full = page.locator('.article-surface');
	await expect(full).toBeVisible();
	await expect(full.locator('h1')).toContainText('Town approves Main Street');
	// The full reader is the app's reader: back returns to the margin, and the
	// writing under it is untouched.
	await page.getByRole('button', { name: 'Back to the note', exact: true }).click();
	await expect(page.getByRole('button', { name: 'Back to sources', exact: true })).toBeVisible();
	await expect(editor).toContainText('A thought kept while reading.');
});

test('return waits for a pending note save, then permits a second navigation', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByLabel('Markdown note').click();
		await page.keyboard.type(' Draft pending.');
		await expect.poll(() => waiting).toBe(true);
		await page.getByRole('link', { name: 'Home', exact: false }).click();
		await expect(page).toHaveURL(/\/notes$/);
		await expect(page.getByRole('status').filter({ hasText: 'Saving before leaving' })).toBeVisible();
		release();
		await expect(page.getByRole('status').filter({ hasText: 'Saved. You can leave now' })).toBeVisible();
		await page.getByRole('link', { name: 'Home', exact: false }).click();
		await expect(page).toHaveURL(/\/home/);
	} finally { release(); }
});

test('a refused save keeps the writer on the draft when returning', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') await route.fulfill({ status: 503, json: { code: 'unavailable' } });
		else await route.continue();
	});
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type(' Draft remains.');
	await page.getByRole('link', { name: 'Home', exact: false }).click();
	await expect(page).toHaveURL(/\/notes$/);
	await expect(page.getByRole('status').filter({ hasText: 'Could not save before leaving' })).toBeVisible();
	await expect(page.getByLabel('Markdown note')).toContainText('Draft remains.');
});

test('reload asks before leaving an unsaved draft', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	let reload: Promise<unknown> = Promise.resolve();
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') await held;
		await route.continue();
	});
	try {
		await page.getByLabel('Markdown note').click();
		await page.keyboard.type(' Keep this draft.');
		await expect(page.getByLabel('Markdown note')).toContainText('Keep this draft.');
		await page.evaluate(() => { (window as Window & { draftGuardMarker?: boolean }).draftGuardMarker = true; });
		const dialog = page.waitForEvent('dialog');
		reload = page.reload().catch(() => null);
		const prompt = await dialog;
		expect(prompt.type()).toBe('beforeunload');
		await prompt.dismiss();
		expect(await page.evaluate(() => (window as Window & { draftGuardMarker?: boolean }).draftGuardMarker)).toBe(true);
		await expect(page.getByLabel('Markdown note')).toContainText('Keep this draft.');
	} finally {
		release();
		await page.unrouteAll({ behavior: 'wait' });
		await page.close();
		await reload;
	}
});

test('uncommitted title blocks internal departure until cancelled', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	await title.fill('Uncommitted title');
	await page.locator('a[href="/home"]').evaluate((link: HTMLAnchorElement) => link.click());
	await expect(page).toHaveURL(/\/notes$/);
	await expect(page.getByRole('status').filter({ hasText: 'Finish or cancel the title before leaving' })).toBeVisible();
	await expect(title).toHaveValue('Uncommitted title');
	await title.press('Escape');
	await page.locator('a[href="/home"]').evaluate((link: HTMLAnchorElement) => link.click());
	await expect(page).toHaveURL(/\/home/);
});

test('pointer-blurred title stays protected until its deferred save completes', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	let release = () => {}, waiting = false;
	const held = new Promise<void>(resolve => release = resolve);
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByLabel('Note title').fill('Pointer title');
		await page.getByRole('link', { name: 'Home', exact: false }).click();
		await expect(page).toHaveURL(/\/notes$/);
		await expect.poll(() => waiting).toBe(true);
		await page.getByRole('link', { name: 'Home', exact: false }).click();
		await expect(page.getByRole('status').filter({ hasText: 'Saving before leaving' })).toBeVisible();
		release();
		await expect(page.getByRole('status').filter({ hasText: 'Saved. You can leave now' })).toBeVisible();
		await page.getByRole('link', { name: 'Home', exact: false }).click();
		await expect(page).toHaveURL(/\/home/);
	} finally { release(); }
});

test('an untouched focused title does not block departure', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByLabel('Note title').focus();
	await page.locator('a[href="/home"]').evaluate((link: HTMLAnchorElement) => link.click());
	await expect(page).toHaveURL(/\/home/);
});

test('reload confirmation retains an uncommitted title when dismissed', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	await title.fill('Uncommitted title');
	await page.evaluate(() => { (window as Window & { draftGuardMarker?: boolean }).draftGuardMarker = true; });
	const dialog = page.waitForEvent('dialog', { timeout: 5000 });
	const reload = page.reload().catch(() => null);
	try {
		const prompt = await dialog;
		expect(prompt.type()).toBe('beforeunload');
		await prompt.dismiss();
		expect(await page.evaluate(() => (window as Window & { draftGuardMarker?: boolean }).draftGuardMarker)).toBe(true);
		await expect(title).toHaveValue('Uncommitted title');
	} finally { await page.close(); await reload; }
});
