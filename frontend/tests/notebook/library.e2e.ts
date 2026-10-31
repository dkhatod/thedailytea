import { expect, test } from '@playwright/test';
import { FAKE_API, collapseLibrary, libraryPanel, librarySpine, openLibrary, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('the library sorts, and a right-click offers the note\'s actions', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	for (const title of ['Alpha walk', 'Zeta zone', 'Midnote']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title, body: `${title} body.` } });
		await new Promise((resolve) => setTimeout(resolve, 5)); // Distinct timestamps, so "Newest" can tell.
	}
	// Tag the newest note; the patch also makes it newest-edited.
	const list = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
	const midnote = list.items.find((row: { title: string }) => row.title === 'Midnote');
	await request.patch(`${FAKE_API}/v1/notes/${midnote.id}`, { headers, data: { properties: [{ id: 'p1', name: 'tags', type: 'list', value: 'mid' }] } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const rows = page.locator('.library-row');
	const order = () => rows.locator('strong').allTextContents();
	// The server answers newest-edited first: the patched note leads.
	await expect(rows).toHaveCount(3);
	expect(await order()).toEqual(['Midnote', 'Zeta zone', 'Alpha walk']);
	const sort = page.getByRole('combobox', { name: 'Sort notes' });
	await sort.selectOption({ label: 'Title' });
	expect(await order()).toEqual(['Alpha walk', 'Midnote', 'Zeta zone']);
	await sort.selectOption({ label: 'Newest' });
	expect(await order()).toEqual(['Midnote', 'Zeta zone', 'Alpha walk']);
	// Right-click offers the note's actions; a tab opens without leaving the note.
	await rows.nth(1).click({ button: 'right' });
	const menu = page.getByRole('menu', { name: 'Note actions' });
	await menu.getByRole('menuitem', { name: 'Open in a tab' }).click();
	const inactiveTab = page.getByRole('tab', { name: 'Zeta zone' });
	await expect(inactiveTab).toBeVisible();
	await expect(page.getByLabel('Note title')).toHaveValue('Midnote');
	// The shared menu also restores an inactive tab without selecting it.
	await inactiveTab.click({ button: 'right' });
	await expect(menu.getByRole('menuitem', { name: 'Open', exact: true })).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(menu).toHaveCount(0);
	await expect(inactiveTab).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Midnote');
	// Delete from the menu removes the row and keeps the active note.
	await rows.filter({ hasText: 'Zeta zone' }).click({ button: 'right' });
	await page.getByRole('menu', { name: 'Note actions' }).getByRole('menuitem', { name: 'Delete note' }).click();
	await expect(rows).toHaveCount(2);
	await expect(page.getByLabel('Note title')).toHaveValue('Midnote');
	// Editing changes Last edited, not creation time. New notes sort immediately.
	await page.getByRole('button', { name: 'Open Alpha walk', exact: true }).click();
	await page.getByLabel('Note title').fill('Alpha revised');
	await page.getByLabel('Note title').press('Enter');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await sort.selectOption({ label: 'Last edited' });
	await expect(rows.first().locator('strong')).toHaveText('Alpha revised');
	await sort.selectOption({ label: 'Newest' });
	await expect(rows.first().locator('strong')).toHaveText('Midnote');
	await page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'New note', exact: true }).click();
	await expect(rows.first().locator('strong')).toHaveText('Untitled note');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await sort.selectOption({ label: 'Title' });
	await page.reload({ waitUntil: 'networkidle' });
	await expect(sort).toHaveValue('title');
	await expect(rows.first().locator('strong')).toHaveText('Alpha revised');
});

test('the search field offers syntax, tag and property completion', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Tagged note', body: 'A body.' } })).json();
	await request.patch(`${FAKE_API}/v1/notes/${created.id}`, {
		headers,
		data: { properties: [{ id: 'p1', name: 'tags', type: 'list', value: 'mid' }, { id: 'p2', name: 'mood', type: 'text', value: 'quiet' }] }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const search = page.getByLabel('Search all notes');
	await search.click();
	// Focused and empty: the query language explains itself.
	const hints = page.getByRole('group', { name: 'Search syntax' });
	await expect(hints.getByRole('button', { name: 'title: Match the note name' })).toBeVisible();
	await hints.getByRole('button', { name: 'tag: Match an exact tag' }).click();
	await expect(search).toHaveValue('tag:');
	// # completes the account's tags.
	await search.fill('#');
	await page.getByRole('group', { name: 'Matching tags' }).getByRole('button', { name: '#mid' }).click();
	await expect(search).toHaveValue('tag:mid ');
	// [ opens a bracket pair and completes the account's property names.
	await search.fill('');
	await search.type('[');
	await expect(search).toHaveValue('[]');
	await page.getByRole('group', { name: 'Property names' }).getByRole('button', { name: 'mood', exact: true }).click();
	await expect(search).toHaveValue('[mood:]');
	await page.keyboard.type('quiet');
	await expect(search).toHaveValue('[mood:quiet]');
	await expect(page.getByRole('button', { name: 'Open Tagged note', exact: true })).toBeVisible();
});

test('tag completion quotes multiword tags', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, {
		headers: { cookie: `tdt_session=${session()}` },
		data: { title: 'Reading list', properties: [{ id: 't1', name: 'tags', type: 'list', value: 'reading list' }] }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const search = page.getByLabel('Search all notes');
	await search.fill('#');
	await page.getByRole('group', { name: 'Matching tags' }).getByRole('button', { name: '#reading list', exact: true }).click();
	await expect(search).toHaveValue('tag:"reading list" ');
	await expect(page.getByRole('button', { name: 'Open Reading list', exact: true })).toBeVisible();
});

test('a library with more than fifty notes keeps every note reachable', async ({ page, baseURL, request }) => {
	for (let index = 0; index < 51; index += 1) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title: `Note ${String(index).padStart(2, '0')}` } });
	}
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('combobox', { name: 'Sort notes' }).selectOption('title');
	await expect(page.locator('.library-row')).toHaveCount(50);
	await page.getByLabel('Search all notes').fill('Note');
	await page.getByRole('button', { name: 'Show more notes', exact: true }).click();
	await expect(page.locator('.library-row')).toHaveCount(51);
	await collapseLibrary(page);
	await openLibrary(page);
	await expect(page.getByLabel('Search all notes')).toHaveValue('Note');
	await expect(page.locator('.library-row')).toHaveCount(51);
	await page.getByRole('button', { name: 'Open Note 50', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Note 50');
});

test('note actions open by right-click and keyboard, and Escape restores the row', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title: 'Keyboard note' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const row = page.locator('.library-row').filter({ hasText: 'Keyboard note' });
	await row.click({ button: 'right' });
	const menu = page.getByRole('menu', { name: 'Note actions' });
	await expect(menu.getByRole('menuitem', { name: 'Open', exact: true })).toBeFocused();
	await page.keyboard.press('End');
	await expect(menu.getByRole('menuitem', { name: 'Delete note', exact: true })).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(menu).toHaveCount(0);
	await expect(row.getByRole('button', { name: 'Open Keyboard note', exact: true })).toBeFocused();
});

test.describe('touch library actions', () => {
	test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
	test('note actions and sorting have touch-sized controls', async ({ page, baseURL, request }, testInfo) => {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${session()}` }, data: { title: 'Touch note' } });
		await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
		await page.goto('/notes', { waitUntil: 'networkidle' });
		await librarySpine(page).tap();
		const row = page.locator('.library-row').filter({ hasText: 'Touch note' });
		await row.click({ button: 'right' });
		const sort = await page.getByRole('combobox', { name: 'Sort notes' }).boundingBox();
		expect(sort!.height).toBeGreaterThanOrEqual(44);
		const menu = page.getByRole('menu', { name: 'Note actions' });
		for (const action of await menu.getByRole('menuitem').all()) {
			const bounds = await action.boundingBox();
			expect(bounds!.height).toBeGreaterThanOrEqual(44);
			expect(bounds!.x).toBeGreaterThanOrEqual(0);
			expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(390);
		}
		await page.screenshot({ path: testInfo.outputPath('library-actions-touch.png'), fullPage: true });
		await menu.getByRole('menuitem', { name: 'Read in the margin', exact: true }).tap();
		await expect(page.getByRole('region', { name: 'Note reference', exact: true })).toBeVisible();
		await expect(libraryPanel(page)).toHaveCount(0);
	});
});
