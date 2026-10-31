import { expect, test } from '@playwright/test';
import { FAKE_API, openCommentNotebook, openKeptSource, resetFakeApi, sessionFor, useSession } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test.describe('touch source controls', () => {
	test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
	test('comment tools are visible without hover and save by touch', async ({ page, baseURL, request }, testInfo) => {
		await openKeptSource(page, baseURL, request);
		const source = page.getByRole('region', { name: 'Article reader' });
		await page.mouse.move(0, 0);
		expect(await page.evaluate(() => matchMedia('(hover: none)').matches)).toBe(true);
		await expect(source.locator('.tools')).toHaveCSS('opacity', '1');
		await expect(source.getByRole('button', { name: 'Edit comment', exact: true })).toHaveCSS('height', '44px');
		await source.getByRole('button', { name: 'Edit comment', exact: true }).tap();
		await source.getByRole('textbox', { name: 'Edit comment', exact: true }).fill('Written with touch controls.');
		await source.getByRole('button', { name: 'Save comment', exact: true }).tap();
		await expect(source).toContainText('Written with touch controls.');
		await expect(source.getByRole('textbox', { name: 'Edit comment', exact: true })).toHaveCount(0);
		await page.screenshot({ path: testInfo.outputPath('source-touch.png'), fullPage: true });
	});
});

test('Comments groups current sources, retains historical pins and persists pin changes without changing the draft', async ({ page, baseURL, request }) => {
	const { note, comment, headers } = await openCommentNotebook(page, baseURL, request);
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	await expect(group.locator('.capture')).toHaveCount(1);
	const pinned = page.getByRole('region', { name: 'Kept from the reading' });
	await expect(pinned).toContainText('A saved comment.');
	await expect(pinned).not.toContainText('A thought about the revision.');
	await group.getByRole('button', { name: 'Pin for this note', exact: true }).click();
	await expect(pinned).toContainText('A thought about the revision.');
	await expect(group.locator('.capture')).toHaveCount(0);
	await expect(page.locator('.capture-note').filter({ hasText: 'A thought about the revision.' })).toHaveCount(1);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(pinned).toContainText('A thought about the revision.');
	const saved = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	const row = (await saved.json()).marks.find((mark: { highlight_id: string }) => mark.highlight_id === comment.id);
	expect(row.item_version_id).toBe('22222222-2222-4222-8222-222222222222');
	expect(row.quote).toBe('Revised saved wording.');
	await pinned.locator('.capture').filter({ hasText: 'A thought about the revision.' }).getByRole('button', { name: 'Unpin', exact: true }).click();
	await expect(group).toContainText('A thought about the revision.');
	await expect(pinned).not.toContainText('A thought about the revision.');
	await expect(page.getByLabel('Markdown note')).toContainText('My writing stays here.');
	const annotations = await request.get(`${FAKE_API}/v1/items/22222222-2222-4222-8222-222222222222/highlights`, { headers });
	expect((await annotations.json()).items.some((mark: { id: string }) => mark.id === comment.id)).toBe(true);
});

	test('Comments set aside sinks per note on the account, returns on demand and survives a reload', async ({ page, baseURL, request }) => {
		await openCommentNotebook(page, baseURL, request);
		const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
		await expect(group).toContainText('A thought about the revision.');

		// Sinking takes the card out of the list into a collapsed disclosure.
		await group.getByRole('button', { name: 'Set aside', exact: true }).click();
		await expect(group.locator('.capture:not(.set-aside)')).toHaveCount(0);
		const disclosure = group.getByRole('button', { name: 'Set aside · 1', exact: true });
		await expect(disclosure).toBeVisible();
		await disclosure.click();
		const parked = group.locator('.aside-marks').getByTestId('capture');
		await expect(parked).toContainText('A thought about the revision.');

		// Bringing it back returns it to the list without touching the pin.
		await parked.getByRole('button', { name: 'Bring back', exact: true }).click();
		await expect(group.locator('.capture').first()).toContainText('A thought about the revision.');

		// The margin owns the judgment, so switching tabs keeps it.
		await group.getByRole('button', { name: 'Set aside', exact: true }).click();
		await expect(group.locator('.capture:not(.set-aside)')).toHaveCount(0);
		await page.getByRole('tab', { name: 'Sources' }).click();
		await page.getByRole('tab', { name: 'Comments' }).click();
		await expect(group.getByRole('button', { name: 'Set aside · 1', exact: true })).toBeVisible();

		// The account keeps the judgment across a reload.
		await page.reload({ waitUntil: 'networkidle' });
		await expect(group.getByRole('button', { name: 'Set aside · 1', exact: true })).toBeVisible();
		await group.getByRole('button', { name: 'Set aside · 1', exact: true }).click();
		await group.locator('.aside-marks').getByRole('button', { name: 'Bring back', exact: true }).click();

		// A successful pin clears the judgment: unpinned, the card is back in
		// the list, not waiting in the sink.
		await group.getByRole('button', { name: 'Set aside', exact: true }).click();
		await group.getByRole('button', { name: 'Set aside · 1', exact: true }).click();
		await group.locator('.aside-marks').getByRole('button', { name: 'Pin for this note', exact: true }).click();
		const pinned = page.getByRole('region', { name: 'Kept from the reading' });
		await expect(pinned).toContainText('A thought about the revision.');
		await expect(group.getByRole('button', { name: /^Set aside ·/ })).toHaveCount(0);
		await pinned.locator('.capture').filter({ hasText: 'A thought about the revision.' }).getByRole('button', { name: 'Unpin', exact: true }).click();
		await expect(group.locator('.capture').first()).toContainText('A thought about the revision.');
	});

	test('Comments pin failures keep the card available and unpin failures retain the pin', async ({ page, baseURL, request }) => {
	await openCommentNotebook(page, baseURL, request);
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	await page.route('**/api/notes/*/kept?mark=*', (route) => route.fulfill({ status: 503, json: { code: 'unavailable' } }));
	await group.getByRole('button', { name: 'Pin for this note', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'The pin was not changed.' })).toBeVisible();
	await expect(group).toContainText('A thought about the revision.');
	await page.unroute('**/api/notes/*/kept?mark=*');
	await group.getByRole('button', { name: 'Pin for this note', exact: true }).click();
	const pinned = page.getByRole('region', { name: 'Kept from the reading' });
	await expect(pinned).toContainText('A thought about the revision.');
	await page.route('**/api/notes/*/kept?mark=*', (route) => route.fulfill({ status: 503, json: { code: 'unavailable' } }));
	const card = pinned.locator('.capture').filter({ hasText: 'A thought about the revision.' });
	await card.getByRole('button', { name: 'Unpin', exact: true }).click();
	await expect(page.getByRole('status').filter({ hasText: 'The pin was not changed.' })).toBeVisible();
	await expect(card).toBeVisible();
	await expect(page.getByLabel('Markdown note')).toContainText('My writing stays here.');
});

test('a kept read taken before a fast unpin cannot put the pin back when it lands last', async ({ page, baseURL, request }) => {
	const { note, comment, headers } = await openCommentNotebook(page, baseURL, request);
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	const pinned = page.getByRole('region', { name: 'Kept from the reading' });
	const card = pinned.locator('.capture').filter({ hasText: 'A thought about the revision.' });
	await expect(group).toContainText('A thought about the revision.');

	// Park every kept read, each carrying the body the server had when it was asked,
	// and let this test choose the order they land in. That turns response order from
	// a race into a decision — the thing the pinned-then-unpinned glitch depended on.
	const parked: Array<() => void> = [];
	await page.route('**/api/notes/*/kept', async (route) => {
		if (route.request().method() !== 'GET') return route.continue();
		const response = await route.fetch();
		await new Promise<void>((resolve) => parked.push(resolve));
		await route.fulfill({ response });
	});

	// The reader's clicks paint from the owner's fold, so neither needs a read to land.
	await group.getByRole('button', { name: 'Pin for this note', exact: true }).click();
	await expect(card).toBeVisible();
	await card.getByRole('button', { name: 'Unpin', exact: true }).click();
	await expect(pinned.locator('.capture')).toHaveCount(1);
	await expect(group.locator('.capture')).toHaveCount(1);

	// Two reads are now parked: the pin's, then the unpin's.
	await expect.poll(() => parked.length).toBe(2);
	parked[1]();
	await expect(pinned.locator('.capture')).toHaveCount(1);
	// The pin's read lands last, still describing the pinned list it was issued for.
	parked[0]();
	// A "no change" claim cannot be awaited, so the browser gets a beat to fold it,
	// then the assertions below and the server check are the proof.
	await page.waitForTimeout(250);
	await expect(pinned.locator('.capture')).toHaveCount(1);
	await expect(group.locator('.capture')).toHaveCount(1);

	const saved = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	expect((await saved.json()).marks.some((mark: { highlight_id: string }) => mark.highlight_id === comment.id)).toBe(false);
	await page.unroute('**/api/notes/*/kept');
	await page.reload({ waitUntil: 'networkidle' });
	await expect(group.locator('.capture')).toHaveCount(1);
	await expect(pinned.locator('.capture')).toHaveCount(1);
});

test('Comments preserves a loaded source when another fails and retries without pretending it is empty', async ({ page, baseURL, request }) => {
	await page.route('**/api/highlights/33333333-3333-4333-8333-333333333333', (route) => route.fulfill({ status: 503, json: { code: 'unavailable' } }));
	await openCommentNotebook(page, baseURL, request, true);
	await expect(page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' })).toContainText('A thought about the revision.');
	await expect(page.getByRole('status').filter({ hasText: 'The river path' })).toContainText('could not be loaded');
	await expect(page.getByText('No comments in this source yet.', { exact: true })).toHaveCount(0);
	await page.unroute('**/api/highlights/33333333-3333-4333-8333-333333333333');
	await page.getByRole('button', { name: 'Retry comments', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Comments from The river path', exact: true })).toContainText('A second source thought.');
	await page.getByLabel('Find attached sources').fill('river');
	await expect(page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' })).toHaveCount(0);
	await expect(page.getByRole('region', { name: 'Comments from The river path', exact: true })).toBeVisible();
});

test('Comments pending pins cannot double-submit or replace another note’s kept material', async ({ page, baseURL, request }) => {
	const { note, comment, headers } = await openCommentNotebook(page, baseURL, request);
	const other = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Separate desk', body: 'Other writing.' } });
	const otherNote = await other.json();
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Comment desk', exact: true }).click();
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	let writes = 0;
	const path = `**/api/notes/${note.id}/kept?mark=${comment.id}`;
	await page.route(path, async (route) => { writes++; await held; await route.continue(); });
	const finished = page.waitForResponse((response) => response.url().includes(`/api/notes/${note.id}/kept?mark=${comment.id}`));
	try {
		const button = group.getByRole('button', { name: 'Pin for this note', exact: true });
		await button.evaluate((node: HTMLButtonElement) => { node.click(); node.click(); });
		// A pin in flight stays usable: the queue coalesces, so the second click must
		// not send a second write, and it must never strand the button.
		await expect(button).toHaveAttribute('aria-busy', 'true');
		await expect.poll(() => writes).toBe(1);
		await page.getByRole('button', { name: 'Open Separate desk', exact: true }).click();
	} finally { release(); }
	await finished;
	await expect(page.getByLabel('Note title', { exact: true })).toHaveValue('Separate desk');
	await expect(page.getByLabel('Markdown note')).toContainText('Other writing.');
	await expect(group).toHaveCount(0);
	await expect(page.getByRole('region', { name: 'Kept from the reading' })).toHaveCount(0);
	const oldKept = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	expect((await oldKept.json()).marks.some((mark: { highlight_id: string }) => mark.highlight_id === comment.id)).toBe(true);
	const newKept = await request.get(`${FAKE_API}/v1/notes/${otherNote.id}/kept`, { headers });
	expect((await newKept.json()).marks).toEqual([]);
});

test('Comments ignores a late source list after changing the writing target', async ({ page, baseURL, request }) => {
	const { headers } = await openCommentNotebook(page, baseURL, request);
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Separate desk', body: 'Other writing.' } });
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Comment desk', exact: true }).click();
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	let release!: () => void;
	const held = new Promise<void>((resolve) => { release = resolve; });
	await page.route('**/api/highlights/22222222-2222-4222-8222-222222222222', async (route) => { await held; await route.continue(); });
	const finished = page.waitForResponse((response) => response.url().includes('/api/highlights/22222222-2222-4222-8222-222222222222'));
	try {
		await page.getByRole('tab', { name: 'Comments', exact: true }).click();
		// The marks for this version are already cached, so the list paints from it and
		// the held read is only a revalidation. What matters is that the switch below
		// wins over it.
		await expect(page.getByRole('tab', { name: 'Comments', exact: true })).toHaveAttribute('aria-selected', 'true');
		await page.getByRole('button', { name: 'Open Separate desk', exact: true }).click();
	} finally { release(); }
	await finished;
	await expect(group).toHaveCount(0);
	await expect(page.getByLabel('Note title', { exact: true })).toHaveValue('Separate desk');
	await expect(page.getByLabel('Markdown note')).toContainText('Other writing.');
});

test('Comments opens the comment’s exact version and shows source edits on return', async ({ page, baseURL, request }, testInfo) => {
	await openCommentNotebook(page, baseURL, request);
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	await group.getByRole('button', { name: 'Read the passage “Revised saved wording.”' }).click();
	const source = page.getByRole('region', { name: 'Article reader' });
	await expect(source).toContainText('Revised saved wording.');
	await expect(source).not.toContainText('Original saved wording.');
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByRole('textbox', { name: 'Edit comment', exact: true }).fill('Reconsidered beside my draft.');
	await source.getByRole('button', { name: 'Save comment', exact: true }).click();
	await expect(source).toContainText('Reconsidered beside my draft.');
	await page.getByRole('button', { name: 'Back to sources', exact: true }).click();
	await page.getByRole('tab', { name: 'Comments', exact: true }).click();
	await expect(group).toContainText('Reconsidered beside my draft.');
	await expect(group).not.toContainText('A thought about the revision.');
	await expect(page.getByLabel('Markdown note')).toContainText('My writing stays here.');
	await page.screenshot({ path: testInfo.outputPath('comments-desktop.png'), fullPage: true });
});

test('a kept bare highlight stays kept without becoming a comment', async ({ page, baseURL, request }) => {
	const { note, headers } = await openCommentNotebook(page, baseURL, request);
	const response = await request.get(`${FAKE_API}/v1/items/22222222-2222-4222-8222-222222222222/highlights`, { headers });
	const bare = (await response.json()).items.find((mark: { note: string | null }) => mark.note === null);
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/${bare.id}`, { headers });
	await page.reload({ waitUntil: 'networkidle' });
	const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
	await expect(group).toContainText('A thought about the revision.');
	// The list holds comments. A bare highlight is kept material, not a comment, so it
	// never joins the article's comment group; it is listed with the kept passages.
	await expect(group.locator('.capture')).toHaveCount(1);
	await expect(page.getByRole('region', { name: 'Kept from the reading' }).locator('.capture')).toHaveCount(2);
	const stored = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	expect((await stored.json()).marks.some((mark: { highlight_id: string }) => mark.highlight_id === bare.id)).toBe(true);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Kept passage versions', exact: true }).locator('.source-row')).toHaveCount(2);
});

test.describe('touch Comments controls', () => {
	test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
	test('Comments pins and source groups have touch-sized controls', async ({ page, baseURL, request }, testInfo) => {
		await openCommentNotebook(page, baseURL, request);
		const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
		await expect(group).toContainText('A thought about the revision.');
		await expect(group.getByRole('button', { name: /^Hide comments from/ })).toHaveCSS('height', '44px');
		await expect(group.getByRole('button', { name: 'Pin for this note', exact: true })).toHaveCSS('min-height', '44px');
		await group.getByRole('button', { name: 'Pin for this note', exact: true }).tap();
		const pinned = page.getByRole('region', { name: 'Kept from the reading' });
		await expect(pinned).toContainText('A thought about the revision.');
		await expect(pinned.getByRole('button', { name: 'Unpin', exact: true }).first()).toHaveCSS('min-height', '44px');
		await page.screenshot({ path: testInfo.outputPath('comments-touch.png'), fullPage: true });
	});

	test('Comments set aside is a touch-sized control and stays usable', async ({ page, baseURL, request }) => {
		await openCommentNotebook(page, baseURL, request);
		const group = page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' });
		await expect(group).toContainText('A thought about the revision.');
		await expect(group.getByRole('button', { name: 'Set aside', exact: true })).toHaveCSS('min-height', '44px');
		await group.getByRole('button', { name: 'Set aside', exact: true }).tap();
		const disclosure = group.getByRole('button', { name: 'Set aside · 1', exact: true });
		await expect(disclosure).toHaveCSS('min-height', '44px');
		await disclosure.tap();
		await group.locator('.aside-marks').getByRole('button', { name: 'Bring back', exact: true }).tap();
		await expect(group.locator('.capture').first()).toContainText('A thought about the revision.');
	});
});
