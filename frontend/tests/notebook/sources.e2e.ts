import { expect, test } from '@playwright/test';
import { FAKE_API, openKeptSource, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

for (const width of [1440, 390]) {
	test(`source comment editing survives hiding the margin at ${width}px`, async ({ page, baseURL, request }) => {
		await page.setViewportSize({ width, height: 900 });
		await openKeptSource(page, baseURL, request);
		const source = page.getByRole('region', { name: 'Article reader', exact: true });
		await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
		await source.getByLabel('Edit comment', { exact: true }).fill('Still thinking beside my writing.');
		await page.getByRole('button', { name: 'Close reference margin', exact: true }).click();
		await expect(source).not.toBeVisible();
		await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toBeFocused();
		await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
		await expect(source.getByLabel('Edit comment', { exact: true })).toHaveValue('Still thinking beside my writing.');
		await source.getByRole('button', { name: 'Save comment', exact: true }).click();
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
		await expect(source).toContainText('Still thinking beside my writing.');
	});
}

for (const kind of ['new', 'edit'] as const) {
	test(`an unfinished ${kind} source comment survives margin sections and note changes`, async ({ page, baseURL, request }) => {
		await openReferenceNotebook(page, baseURL, request);
		const readPassage = page.getByRole('button', { name: /^Read passage from Town/ });
		await readPassage.click();
		const source = page.getByRole('region', { name: 'Article reader', exact: true });
		if (kind === 'new') {
			await source.locator('[data-block-index="3"]').focus();
			await page.keyboard.press('n');
		} else await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
		const field = source.getByRole('textbox', { name: kind === 'new' ? 'Comment' : 'Edit comment', exact: true });
		await field.fill('Words that belong to this saved version.');
		await page.getByRole('tab', { name: 'Comments', exact: true }).click();
		await expect(source).toHaveCount(0);
		await readPassage.click();
		await expect(field).toHaveValue('Words that belong to this saved version.');
		await page.getByRole('tab', { name: 'Sources', exact: true }).focus();
		await page.keyboard.press('End');
		await expect(page.getByRole('tab', { name: 'Links', exact: true })).toBeFocused();
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
		await expect(source).toContainText('Revised saved wording.');
		await expect(source.getByRole('textbox')).toHaveCount(0);
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(field).toHaveValue('Words that belong to this saved version.');
		await page.getByRole('button', { name: 'Open Third note', exact: true }).click();
		await expect(source).toHaveCount(0);
		await expect(page.getByLabel('Note title')).toHaveValue('Third note');
		await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(field).toHaveValue('Words that belong to this saved version.');
		await field.press('Escape');
		await expect(field).toHaveCount(0);
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(field).toHaveCount(0);
		const saved = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: `tdt_session=${session()}` } });
		expect((await saved.json()).items.map((mark: { note: string }) => mark.note)).toEqual(['A saved comment.']);
		await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
	});
}

test('latest and marked entries for the same version share an unfinished comment', async ({ page, baseURL, request }) => {
	const { working, headers } = await openReferenceNotebook(page, baseURL, request);
	const created = await request.post(`${FAKE_API}/v1/highlights`, { headers, data: { item_version_id: '22222222-2222-4222-8222-222222222222', block_index: 0, start_offset: 0, end_offset: 7, quote: 'Revised', colour: 'amber', note: null } });
	expect(created.ok()).toBe(true);
	const mark = await created.json();
	const kept = await request.put(`${FAKE_API}/v1/notes/${working.id}/marks/${mark.id}`, { headers });
	expect(kept.ok()).toBe(true);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.locator('[data-block-index="0"]').focus();
	await page.keyboard.press('n');
	await source.getByRole('textbox', { name: 'Comment', exact: true }).fill('One version, two paths.');
	await expect(source.locator('.split-composer blockquote')).toContainText('Revised saved wording.');
	await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
	const version = page.getByRole('region', { name: 'Kept passage versions', exact: true }).locator('.source-row').filter({ hasText: 'Town' });
	await expect(version).toHaveCount(2);
	await version.last().getByRole('button', { name: /^Read marked version of Town/ }).click();
	await expect(source.getByRole('textbox', { name: 'Comment', exact: true })).toHaveValue('One version, two paths.');
	await expect(source.locator('.split-composer blockquote')).toContainText('Revised saved wording.');
});

test('a pending source comment save stays with its version after navigating away', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByLabel('Edit comment', { exact: true }).fill('Saved after leaving.');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	let requests = 0;
	await page.route('**/api/highlights/**', async route => {
		if (route.request().method() === 'PATCH') { requests++; waiting = true; await held; }
		await route.continue();
	});
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
		await expect(source).toContainText('Revised saved wording.');
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveValue('Saved after leaving.');
		await expect(source.getByRole('button', { name: 'Save comment', exact: true })).toBeDisabled();
		const response = page.waitForResponse(response => response.request().method() === 'PATCH' && response.url().includes('/api/highlights/'));
		release();
		await response;
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
		await expect(source).toContainText('Saved after leaving.');
		expect(requests).toBe(1);
	} finally { release(); }
});

test('a new source comment saved after reopening does not duplicate and keeps its quote', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	await source.getByRole('textbox', { name: 'Comment', exact: true }).fill('A pending new comment.');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	let requests = 0;
	await page.route('**/api/highlights/**', async route => {
		if (route.request().method() === 'POST') { requests++; waiting = true; await held; }
		await route.continue();
	});
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
		await expect(source).toContainText('Revised saved wording.');
		await expect(source.getByRole('textbox')).toHaveCount(0);
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		// Saving is instant: the composer closes the moment it is pressed, and the
		// comment is on screen while the write is still in flight.
		await expect(source.getByRole('textbox', { name: 'Comment', exact: true })).toHaveCount(0);
		await expect(source.locator('[data-comment-card]').filter({ hasText: 'A pending new comment.' })).toHaveCount(1);
		const response = page.waitForResponse(response => response.request().method() === 'POST' && response.url().includes('/api/highlights/'));
		release();
		await response;
		// One card, still one: the stored row replaces the provisional one.
		await expect(source.locator('[data-comment-card]').filter({ hasText: 'A pending new comment.' })).toHaveCount(1);
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
		const rows = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: `tdt_session=${session()}` } });
		const saved = (await rows.json()).items.filter((row: { note: string }) => row.note === 'A pending new comment.');
		expect(saved).toHaveLength(1);
		expect(saved[0].quote).toBe('The third text block keeps its index.');
		expect(requests).toBe(1);
	} finally { release(); }
});

test('a source comment saved while the margin is hidden does not steal focus', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	await source.getByRole('textbox', { name: 'Comment', exact: true }).fill('Hidden while saving.');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route('**/api/highlights/**', async route => {
		if (route.request().method() === 'POST') { waiting = true; await held; }
		await route.continue();
	});
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('button', { name: 'Close reference margin', exact: true }).click();
		await page.getByLabel('Note title').focus();
		const response = page.waitForResponse(response => response.request().method() === 'POST' && response.url().includes('/api/highlights/'));
		release();
		await response;
		await expect(page.getByLabel('Note title')).toBeFocused();
		await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
		await expect(source.locator('[data-comment-card]').filter({ hasText: 'Hidden while saving.' })).toHaveCount(1);
		// Nothing opened for editing, so nothing pulled focus out of the draft.
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
	} finally { release(); }
});

test('a source reader reloads annotation changes made outside its previous session', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByRole('textbox', { name: 'Edit comment', exact: true }).fill('First saved change.');
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source).toContainText('First saved change.');
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	const response = await request.patch(`${FAKE_API}/v1/highlights/mark-1`, { headers: { cookie: `tdt_session=${session()}` }, data: { note: 'Changed elsewhere.' } });
	expect(response.ok()).toBe(true);
	await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
	await expect(source).toContainText('Changed elsewhere.');
});

test('a failed source comment edit keeps its draft and can be saved on retry', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	let refuse = true;
	await page.route('**/api/highlights/**', (route) => route.request().method() === 'PATCH' && refuse ? route.fulfill({ status: 503, json: { code: 'unavailable' } }) : route.continue());
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByLabel('Edit comment', { exact: true }).fill('A revised thought, still mine.');
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source.getByRole('status')).toContainText('The comment was not saved.');
	await expect(source.getByLabel('Edit comment', { exact: true })).toHaveValue('A revised thought, still mine.');
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
	await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveValue('A revised thought, still mine.');
	await expect(source.getByRole('status')).toContainText('The comment was not saved.');
	refuse = false;
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
	await expect(source).toContainText('A revised thought, still mine.');
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Read passage from Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(source).toContainText('A revised thought, still mine.');
});

test('keyboard source comments survive a failed create and focus in the central draft', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	await expect(source.getByLabel('Comment', { exact: true })).toBeVisible();
	await source.getByLabel('Comment', { exact: true }).fill('Do not lose this separate thought.');
	await page.getByLabel('Markdown note').click();
	await expect(source.getByLabel('Comment', { exact: true })).toHaveValue('Do not lose this separate thought.');
	let refuse = true;
	await page.route('**/api/highlights/**', (route) => route.request().method() === 'POST' && refuse ? route.fulfill({ status: 503, json: { code: 'unavailable' } }) : route.continue());
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source.getByRole('status')).toContainText('The comment was not saved.');
	await expect(source.getByLabel('Comment', { exact: true })).toHaveValue('Do not lose this separate thought.');
	refuse = false;
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source.getByLabel('Comment', { exact: true })).toHaveCount(0);
	await expect(source).toContainText('Do not lose this separate thought.');
	await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
	const rows = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: `tdt_session=${session()}` } });
	const saved = (await rows.json()).items.find((row: { note: string }) => row.note === 'Do not lose this separate thought.');
	expect(saved.block_index).toBe(3);
	expect(saved.quote).toBe('The third text block keeps its index.');
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
});

test('changing notes clears old kept reading before the next response arrives', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	// Create the destination first so it is the older note: the newest opens by
	// default, and the switch below then meets a note whose reading was never cached.
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Another note', body: 'Separate writing.' } });
	const other = await created.json();
	// Ordering is by edit time, in milliseconds. A pause keeps this note strictly
	// older than the one `openKeptSource` creates next, so the newest opens first and
	// the switch below really meets a note that was never read.
	await new Promise((resolve) => setTimeout(resolve, 10));
	await openKeptSource(page, baseURL, request);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open My reflection', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Kept from the reading' })).toBeVisible();
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	await page.route(`**/api/notes/${other.id}/kept`, async (route) => { await held; await route.continue(); });
	try {
		await page.getByRole('button', { name: 'Open Another note', exact: true }).click();
		await expect(page.getByLabel('Note title', { exact: true })).toHaveValue('Another note');
		await expect(page.getByRole('region', { name: 'Kept from the reading' })).toHaveCount(0);
		await expect(page.getByText('Loading kept reading…', { exact: true })).toBeVisible();
	} finally { release(); }
	await expect(page.getByText('Nothing kept yet.', { exact: false })).toBeVisible();
});

test('unavailable kept reading is an error with retry, not an empty notebook', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	await page.route('**/api/notes/*/kept', (route) => route.fulfill({ status: 503, json: { code: 'unavailable' } }));
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Retry kept reading', exact: true })).toBeVisible();
	await expect(page.getByText('Nothing kept yet.', { exact: false })).toHaveCount(0);
	await page.unroute('**/api/notes/*/kept');
	await page.getByRole('button', { name: 'Retry kept reading', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Kept from the reading' })).toBeVisible();
});

test('a missing marked version has no latest-version fallback and retries in place', async ({ page, baseURL, request }) => {
	let attempts = 0;
	let latestRequests = 0;
	page.on('request', (request) => { if (request.url().includes('/latest-version')) latestRequests++; });
	await page.route('**/api/item-versions/*', (route) => ++attempts === 1 ? route.fulfill({ status: 404, json: { code: 'not_found' } }) : route.continue());
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'Still my writing.' } });
	const note = await response.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Read passage from Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(page.getByRole('button', { name: 'Retry source', exact: true })).toBeVisible();
	expect(latestRequests).toBe(0);
	await expect(page.getByLabel('Markdown note')).toContainText('Still my writing.');
	await page.getByRole('button', { name: 'Retry source', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toContainText('Original saved wording.');
	expect(latestRequests).toBe(0);
});

test('a late source response cannot become another note’s reading', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title: 'Another note', body: 'Separate writing.' } });
	expect(created.ok()).toBe(true);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open My reflection', exact: true }).click();
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	await page.route('**/api/item-versions/*', async (route) => { await held; await route.continue(); });
	const finished = page.waitForResponse((response) => response.url().includes('/api/item-versions/'));
	try {
		await page.getByRole('button', { name: 'Read passage from Town approves Main Street bike corridor after two-year debate' }).click();
		await expect(page.getByText('Loading saved source…', { exact: true })).toBeVisible();
		await page.getByRole('button', { name: 'Open Another note', exact: true }).click();
	} finally { release(); }
	await finished;
	await expect(page.getByRole('region', { name: 'Article reader' })).toHaveCount(0);
	await expect(page.getByLabel('Note title', { exact: true })).toHaveValue('Another note');
	await expect(page.getByLabel('Markdown note')).toContainText('Separate writing.');
});

test('removing an article attachment preserves an independently kept passage', async ({ page, baseURL, request }) => {
	const note = await openKeptSource(page, baseURL, request);
	await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/town-article`, { headers: { cookie: `tdt_session=${session()}` } });
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('region', { name: 'Attached articles', exact: true }).getByRole('button', { name: /^Detach Town/ }).click();
	await expect(page.getByRole('region', { name: 'Attached articles', exact: true })).toHaveCount(0);
	await expect(page.getByRole('region', { name: 'Kept passage versions', exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Read marked version of Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toContainText('Original saved wording.');
});

test('a pending annotation delete updates a reopened source and kept relationships', async ({ page, baseURL, request }) => {
	const { working, field } = await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	page.on('dialog', dialog => dialog.accept());
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route('**/api/highlights/**', async route => {
		if (route.request().method() === 'DELETE') { waiting = true; await held; }
		await route.continue();
	});
	await source.getByRole('button', { name: 'Delete annotation', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
		await expect(source).toContainText('Revised saved wording.');
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(source).toContainText('A saved comment.');
		await expect(source.getByRole('button', { name: 'Delete annotation', exact: true })).toBeDisabled();
		const response = page.waitForResponse(response => response.request().method() === 'DELETE' && response.url().includes('/api/highlights/'));
		release();
		await response;
		await expect(source.getByText('A saved comment.', { exact: true })).toHaveCount(0);
		await expect(source.getByRole('button', { name: 'Delete annotation', exact: true })).toHaveCount(0);
		await expect(source.getByRole('status')).toHaveCount(0);
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await expect(page.getByRole('region', { name: 'Kept passage versions', exact: true })).toHaveCount(0);
		await page.getByRole('button', { name: /^Read latest saved version of Town/ }).click();
		await expect(source).toContainText('Revised saved wording.');
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await page.getByRole('tab', { name: 'Comments', exact: true }).click();
		await expect(page.getByRole('button', { name: /^Read passage from Town/ })).toHaveCount(0);
		for (const note of [working, field]) {
			const result = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers: { cookie: `tdt_session=${session()}` } });
			expect((await result.json()).marks).toHaveLength(0);
		}
	} finally { release(); }
});

test('a failed pending annotation delete stays retryable after reopening', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	page.on('dialog', dialog => dialog.accept());
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	let refuse = true;
	await page.route('**/api/highlights/**', async route => {
		if (route.request().method() === 'DELETE' && refuse) { waiting = true; await held; await route.fulfill({ status: 503, json: { code: 'unavailable' } }); }
		else await route.continue();
	});
	await source.getByRole('button', { name: 'Delete annotation', exact: true }).click();
	await expect.poll(() => waiting).toBe(true);
	try {
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: /^Read marked version of Town/ }).click();
		await expect(source.getByRole('button', { name: 'Delete annotation', exact: true })).toBeDisabled();
		release();
		await expect(source.getByRole('status')).toContainText('The annotation was not deleted.');
		await expect(source).toContainText('A saved comment.');
		refuse = false;
		await source.getByRole('button', { name: 'Delete annotation', exact: true }).click();
		await expect(source.getByRole('button', { name: 'Delete annotation', exact: true })).toHaveCount(0);
		await expect(source.getByRole('status')).toHaveCount(0);
		await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
		await expect(page.getByRole('region', { name: 'Kept passage versions', exact: true })).toHaveCount(0);
	} finally { release(); }
});

test('annotation deletion is confirmed, reports failure and updates kept relationships only on success', async ({ page, baseURL, request }) => {
	await openKeptSource(page, baseURL, request);
	page.on('dialog', (dialog) => dialog.accept());
	let refuse = true;
	await page.route('**/api/highlights/**', (route) => route.request().method() === 'DELETE' && refuse ? route.fulfill({ status: 503, json: { code: 'unavailable' } }) : route.continue());
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.getByRole('button', { name: 'Delete annotation', exact: true }).click();
	await expect(source.getByRole('status')).toContainText('The annotation was not deleted.');
	await expect(source).toContainText('A saved comment.');
	refuse = false;
	await source.getByRole('button', { name: 'Delete annotation', exact: true }).click();
	await expect(source.getByRole('button', { name: 'Delete annotation', exact: true })).toHaveCount(0);
	await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Kept passage versions', exact: true })).toHaveCount(0);
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
});

test('source inspection works in the phone margin and Escape cancels only the comment', async ({ page, baseURL, request }, testInfo) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openKeptSource(page, baseURL, request);
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	await expect(source.getByLabel('Comment', { exact: true })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(source.getByLabel('Comment', { exact: true })).toHaveCount(0);
	await expect(source).toBeVisible();
	await source.locator('.split-columns').evaluate((element) => { element.scrollTop = 0; });
	await page.screenshot({ path: testInfo.outputPath('source-phone.png'), fullPage: true });
	await page.getByRole('button', { name: 'Close reference margin', exact: true }).click();
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toBeFocused();
});

test('a kept passage opens its exact saved source beside the unchanged draft', async ({ page, baseURL, request }, testInfo) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const made = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'My own unfinished paragraph.' } });
	const note = await made.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/town-article`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Read marked version of Town approves Main Street bike corridor after two-year debate' }).click();
	const source = page.getByRole('region', { name: 'Article reader' });
	await expect(source).toContainText('The Town Council voted 5–2');
	await expect(source).toContainText('Original saved wording.');
	await expect(source).not.toContainText('Revised saved wording.');
	await expect(source.locator('[data-block-index="3"]')).toContainText('The third text block keeps its index.');
	await expect(source.locator('li')).toHaveText(['First step', 'Second step']);
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
	await expect(page.getByLabel('Note title', { exact: true })).toHaveValue('My reflection');
	await page.screenshot({ path: testInfo.outputPath('source-desktop.png'), fullPage: true });
	await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
	await page.getByRole('button', { name: 'Read latest saved version of Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(source).toContainText('Revised saved wording.');
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
});
