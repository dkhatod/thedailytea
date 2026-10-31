import { expect, test, type Page, type APIRequestContext } from '@playwright/test';

// The sample paper the reader suite opens (`frontend/src/lib/server/fixtures.ts`,
// `PLACED`); it answers from the stand-in API in `tests/fake-api.mjs`.
const EDITION = '/papers/placed/editions/45';
const FAKE_API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;

// Notes and their kept marks live in the stand-in API, so the server load that
// renders `/notes` and the browser proxies that write to it share one store. The
// journey therefore exercises the real proxies instead of mocking them.
test.beforeEach(async ({ request }) => {
	await request.post(`${FAKE_API}/__reset`);
});

/** The library panel itself: present exactly when the library is open. */
function libraryPanel(page: Page) {
	return page.getByRole('navigation', { name: 'Note library' });
}

/** The minus in the panel's corner: collapse it to the left edge. */
async function collapseLibrary(page: Page): Promise<void> {
	const minus = page.getByRole('button', { name: 'Collapse notes library', exact: true });
	if (await minus.count()) await minus.click();
}

/** The tab on the left edge, which only exists while the library is collapsed. */
function librarySpine(page: Page) {
	return page.getByRole('button', { name: 'Notes library', exact: true });
}

async function openLibrary(page: Page): Promise<void> {
	if (await librarySpine(page).count()) await librarySpine(page).click();
}

async function openReader(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

async function openReferenceNotebook(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const notes = [];
	for (const title of ['Working note', 'Field note', 'Third note', 'Other reading']) {
		const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title, body: `${title} writing stays here.` } });
		notes.push(await response.json());
	}
	const [working, field, third, other] = notes;
	await request.patch(`${FAKE_API}/v1/notes/${field.id}`, { headers, data: { body: `Field writing. [[Working note|A title reference]] and [[id:${working.id}|A second reference]]\n\n[[id:${third.id}|Follow the next idea]]` } });
	await request.patch(`${FAKE_API}/v1/notes/${third.id}`, { headers, data: { body: `Third writing. [[id:${working.id}|A durable reference]]` } });
	await request.put(`${FAKE_API}/v1/notes/${working.id}/sources/town-article`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${working.id}/marks/mark-1`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${field.id}/marks/mark-1`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${third.id}/sources/river-article`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	// Choose the fixture explicitly: the API orders notes by last edit, not creation.
	if ((page.viewportSize()?.width ?? 1440) < 1280) await openLibrary(page);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	return { working, field, third, other, headers };
}

test('saved reading discovery previews and attaches independent sources without changing writing', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Synthesis', body: 'My own writing.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('ecosystem');
	await search.press('Enter');
	const first = page.getByRole('listitem').filter({ hasText: 'Forest recovery' });
	const second = page.getByRole('listitem').filter({ hasText: 'Wetland recovery' });
	await first.getByRole('button', { name: 'Preview' }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toContainText('Forest ecosystem');
	await expect(page.getByRole('region', { name: 'Article reader' })).toContainText('Saved version');
	await expect(page.getByRole('region', { name: 'Article reader' })).not.toContainText('Marked version');
	const beforeAttachment = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	expect((await beforeAttachment.json()).sources).toEqual([]);
	await page.getByRole('button', { name: 'Back to results' }).click();
	await expect(search).toHaveValue('ecosystem');
	await first.getByRole('button', { name: 'Attach' }).click();
	await expect(first).toContainText('Attached');
	await second.getByRole('button', { name: 'Attach' }).click();
	await expect(second).toContainText('Attached');
	await expect(page.getByLabel('Markdown note')).toContainText('My own writing.');
	const kept = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers });
	expect((await kept.json()).sources.map((row: { item_id: string }) => row.item_id).sort()).toEqual(['forest-article', 'wetland-article']);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Reference margin' })).toContainText('Forest recovery');
	await expect(page.getByRole('region', { name: 'Reference margin' })).toContainText('Wetland recovery');
});

test('saved reading discovery keeps paging and focus through the writing Sources entry', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'A synthesis', body: 'Writing remains.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.locator('.note-properties summary').click();
	const opener = page.locator('.sources-row').getByRole('button', { name: 'Add source…' });
	await opener.click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await expect(search).toBeFocused();
	await search.fill('archive'); await search.press('Enter');
	await expect(page.getByText('Page 1', { exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Next', exact: true }).click();
	await expect(page.getByText('Page 2', { exact: true })).toBeVisible();
	const row = page.getByRole('listitem').filter({ hasText: 'Archive reading 20' });
	const preview = row.getByRole('button', { name: 'Preview' });
	await preview.click();
	await page.getByRole('button', { name: 'Back to results' }).click();
	await expect(preview).toBeFocused();
	await expect(search).toHaveValue('archive');
	await expect(page.getByText('Page 2', { exact: true })).toBeVisible();
	await page.getByRole('button', { name: 'Back to sources' }).click();
	await expect(opener).toBeFocused();
	await expect(page.getByLabel('Markdown note')).toContainText('Writing remains.');
});

test('saved reading discovery restores the scrolled result and focus after preview', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Scroll synthesis', body: 'Writing remains.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('archive'); await search.press('Enter');
	const results = page.getByRole('region', { name: 'Find saved reading' });
	await expect(results.getByRole('listitem')).toHaveCount(20);
	const row = results.getByRole('listitem').filter({ hasText: 'Archive reading 18' });
	await expect(row).toContainText('Saved Jan 1, 2026');
	const preview = row.getByRole('button', { name: 'Preview' });
	await preview.scrollIntoViewIfNeeded();
	const host = page.locator('.discovery-host');
	const before = await host.evaluate(element => element.scrollTop);
	const position = await preview.boundingBox();
	expect(before).toBeGreaterThan(0);
	expect(position).not.toBeNull();
	await preview.click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toBeVisible();
	await page.getByRole('button', { name: 'Back to results' }).click();
	await expect(preview).toBeFocused();
	await expect.poll(() => host.evaluate(element => element.scrollTop)).toBeCloseTo(before, 0);
	const afterPosition = await preview.boundingBox();
	expect(afterPosition).not.toBeNull();
	expect(Math.abs(afterPosition!.y - position!.y)).toBeLessThanOrEqual(1);
	console.log(`scroll restoration: before=${before}, after=${await host.evaluate(element => element.scrollTop)}, previewY=${position!.y}, restoredY=${afterPosition!.y}`);
	await expect(search).toHaveValue('archive');
	await expect(page.getByLabel('Markdown note')).toContainText('Writing remains.');
});

test('saved reading discovery shows loading while initial attached sources are pending', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Loading synthesis', body: 'Writing remains.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	let writes = 0;
	await page.route(`**/api/notes/${note.id}/kept**`, async route => {
		if (route.request().method() === 'GET') { waiting = true; await held; }
		else writes++;
		await route.continue();
	});
	try {
		await page.goto('/notes', { waitUntil: 'domcontentloaded' });
		await expect.poll(() => waiting).toBe(true);
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: 'Add source', exact: true }).click();
		const results = page.getByRole('region', { name: 'Find saved reading' });
		await expect(results.getByText('Loading kept reading…')).toBeVisible();
		await expect(results.getByText('Attached sources are unavailable.')).toHaveCount(0);
		await expect(results.getByRole('button', { name: 'Retry kept reading' })).toHaveCount(0);
		const attach = results.getByRole('listitem').first().getByRole('button', { name: 'Attach', exact: true });
		await expect(attach).toBeDisabled();
		expect(writes).toBe(0);
		release();
		await expect(results.getByText('Loading kept reading…')).toHaveCount(0);
		await expect(attach).toBeEnabled();
		expect(writes).toBe(0);
	} finally { release(); }
});

test('saved reading discovery retains successful rows across a failed attachment and kept refresh', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Synthesis', body: 'Unchanged.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('ecosystem'); await search.press('Enter');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let pending = 0;
	let fail = true;
	await page.route(`**/api/notes/${note.id}/kept?*`, async route => {
		if (route.request().method() !== 'PUT') return route.continue();
		const target = new URL(route.request().url()).searchParams.get('source');
		if (target === 'forest-article') { pending++; await held; return route.continue(); }
		if (target === 'wetland-article' && fail) { fail = false; return route.fulfill({ status: 503, body: '{}' }); }
		return route.continue();
	});
	try {
		const first = page.getByRole('listitem').filter({ hasText: 'Forest recovery' });
		const second = page.getByRole('listitem').filter({ hasText: 'Wetland recovery' });
		await first.getByRole('button', { name: 'Attach', exact: true }).click();
		await expect(first.getByRole('button', { name: 'Attaching…' })).toBeDisabled();
		expect(pending).toBe(1);
		await second.getByRole('button', { name: 'Attach', exact: true }).click();
		await expect(second).toContainText('Could not attach');
		release();
		await expect(first.getByRole('button', { name: 'Attached' })).toBeDisabled();
		await second.getByRole('button', { name: 'Retry attach' }).click();
		await expect(second.getByRole('button', { name: 'Attached' })).toBeDisabled();
		await expect(first.getByRole('button', { name: 'Attached' })).toBeDisabled();
		await expect(search).toHaveValue('ecosystem');
		expect(pending).toBe(1);
	} finally { release(); }
});

test('saved reading discovery discards late search and note-bound attachment responses', async ({ page, baseURL, request }) => {
	const { working, field } = await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	let releaseSearch = () => {}, releaseAttach = () => {};
	const heldSearch = new Promise<void>(resolve => releaseSearch = resolve);
	const heldAttach = new Promise<void>(resolve => releaseAttach = resolve);
	let searchWaiting = false, attachWaiting = false;
	await page.route('**/api/items/search', async route => {
		if (route.request().postDataJSON().query === 'forest') { searchWaiting = true; await heldSearch; }
		await route.continue();
	});
	await page.route(`**/api/notes/${working.id}/kept?source=*`, async route => {
		if (route.request().method() === 'PUT') { attachWaiting = true; await heldAttach; }
		await route.continue();
	});
	try {
		await search.fill('forest'); await search.press('Enter');
		await expect.poll(() => searchWaiting).toBe(true);
		await search.fill('wetland'); await search.press('Enter');
		await expect(page.getByRole('listitem').filter({ hasText: 'Wetland recovery' })).toBeVisible();
		releaseSearch();
		await expect(page.getByRole('listitem').filter({ hasText: 'Forest recovery' })).toHaveCount(0);
		await page.getByRole('listitem').filter({ hasText: 'Wetland recovery' }).getByRole('button', { name: 'Attach' }).click();
		await expect.poll(() => attachWaiting).toBe(true);
		await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
		releaseAttach();
		await expect(page.getByLabel('Note title')).toHaveValue('Field note');
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: 'Add source', exact: true }).click();
		await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toHaveValue('');
		const otherKept = await request.get(`${FAKE_API}/v1/notes/${field.id}/kept`, { headers: { cookie: 'tdt_session=x' } });
		expect((await otherKept.json()).sources.some((row: { item_id: string }) => row.item_id === 'wetland-article')).toBe(false);
	} finally { releaseSearch(); releaseAttach(); }
});

test('saved reading discovery narrow overlay gives Escape and composition keys the correct owner', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Mobile', body: 'Keep writing.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.locator('.note-properties summary').click();
	await page.locator('.sources-row').getByRole('button', { name: 'Add source…' }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await expect(search).toBeFocused();
	await search.fill('ecosystem');
	await search.dispatchEvent('keydown', { key: 'Escape', isComposing: true, bubbles: true });
	await expect(search).toBeVisible();
	await search.press('Enter');
	const preview = page.getByRole('listitem').filter({ hasText: 'Forest recovery' }).getByRole('button', { name: 'Preview' });
	await preview.click();
	await page.getByRole('button', { name: 'Back to results' }).focus();
	await page.keyboard.press('Escape');
	await expect(preview).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toHaveCount(0);
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'true');
});

test('saved reading discovery distinguishes empty, invalid and unavailable results and retries', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Search', body: '' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('not-in-the-collection'); await search.press('Enter');
	await expect(page.getByText('No saved reading matches. Try another search.')).toBeVisible();
	await search.fill('one two three four five six seven eight nine ten eleven twelve thirteen'); await search.press('Enter');
	await expect(page.getByText('Search is invalid. Use up to 12 words and 200 characters.')).toBeVisible();
	let fail = true;
	await page.route('**/api/items/search', async route => {
		if (fail) { fail = false; return route.fulfill({ status: 503, body: '{}' }); }
		return route.continue();
	});
	await search.fill('ecosystem'); await search.press('Enter');
	await expect(page.getByText('Saved reading could not be searched.')).toBeVisible();
	await page.getByRole('button', { name: 'Retry search' }).click();
	await expect(page.getByRole('listitem').filter({ hasText: 'Forest recovery' })).toBeVisible();
	await expect(search).toHaveValue('ecosystem');
});

test('saved reading discovery does not enable attachment for an unsaved note', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Existing', body: 'Existing writing.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route('**/api/notes', async route => {
		if (route.request().method() === 'POST') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByRole('button', { name: 'New note', exact: true }).first().click();
		await expect.poll(() => waiting).toBe(true);
		await page.locator('.note-properties summary').click();
		await page.locator('.sources-row').getByRole('button', { name: 'Add source…' }).click();
		await expect(page.getByText('Save this note before attaching a source.')).toBeVisible();
		await expect(page.getByRole('listitem').filter({ hasText: 'Forest recovery' }).getByRole('button', { name: 'Attach' })).toBeDisabled();
	} finally { release(); }
});

test('saved reading discovery keeps existing item identity and recovers a kept-read outage', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const town = page.getByRole('listitem').filter({ hasText: 'Town approves Main Street' });
	await expect(town.getByRole('button', { name: 'Attached' })).toBeDisabled();
	await page.getByRole('button', { name: 'Back to sources' }).click();
	// The outage must outlast the first read: a fresh read that succeeds clears the
	// message by design, so failing one GET would assert the wrong state.
	await page.route(`**/api/notes/${working.id}/kept`, async route => {
		if (route.request().method() === 'GET') return route.fulfill({ status: 503, body: '{}' });
		return route.continue();
	});
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	await expect(page.getByText('Kept reading could not be loaded. Your writing is unchanged.')).toBeVisible();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	await expect(page.getByText('Attached sources are unavailable.')).toBeVisible();
	await page.getByRole('button', { name: 'Retry kept reading' }).click();
	await expect(town.getByRole('button', { name: 'Attached' })).toBeDisabled();
});

test('saved reading discovery uses inherited appearance and fits desktop and narrow screens', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Geometry', body: 'Writing stays.' } });
	await request.put(`${FAKE_API}/v1/notebook/prefs`, { headers, data: { theme: 'night', accent: 'sage', font: 'sans', size: 22, width: 'full', density: 'compact', source_mode: false } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	for (const [width, height, name] of [[1440, 900, 'desktop'], [390, 844, 'narrow']] as const) {
		await page.setViewportSize({ width, height });
		await page.emulateMedia({ reducedMotion: 'reduce' });
		await page.goto('/notes', { waitUntil: 'networkidle' });
		await page.locator('.note-properties summary').click();
		await page.locator('.sources-row').getByRole('button', { name: 'Add source…' }).click();
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-density', 'compact');
		await expect(page.getByRole('listitem').filter({ hasText: 'Forest recovery' })).toBeVisible();
		const geometry = await page.evaluate(() => {
			const pane = document.querySelector('.margin-pane')!.getBoundingClientRect();
			const list = document.querySelector('.discovery')!.getBoundingClientRect();
			return { viewport: window.innerWidth, documentWidth: document.documentElement.scrollWidth, pane: { x: pane.x, width: pane.width }, discovery: { x: list.x, width: list.width } };
		});
		expect(geometry.documentWidth).toBeLessThanOrEqual(width);
		expect(geometry.discovery.x).toBeGreaterThanOrEqual(0);
		expect(geometry.discovery.x + geometry.discovery.width).toBeLessThanOrEqual(width);
		console.log(`discovery geometry ${name}: ${JSON.stringify(geometry)}`);
		await page.screenshot({ path: `../harness-local/scratch/notebook-catalog/terra-c-${name}.png` });
	}
});

test('saved reading discovery rejects a response after an account boundary', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('ecosystem'); await search.press('Enter');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route(`**/api/notes/${working.id}/kept?source=*`, async route => {
		if (route.request().method() === 'PUT') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByRole('listitem').filter({ hasText: 'Forest recovery' }).getByRole('button', { name: 'Attach' }).click();
		await expect.poll(() => waiting).toBe(true);
		await page.context().addCookies([{ name: 'tdt_session', value: 'y', url: baseURL! }]);
		await page.goto('/home', { waitUntil: 'domcontentloaded' });
		release();
		await page.goto('/notes', { waitUntil: 'networkidle' });
		await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toHaveCount(0);
		await page.getByRole('tab', { name: 'Sources', exact: true }).click();
		await page.getByRole('button', { name: 'Add source', exact: true }).click();
		await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toHaveValue('');
	} finally { release(); }
});

test('saved reading discovery resets after deleting the pending target', async ({ page, baseURL, request }) => {
	const { working, headers } = await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('ecosystem'); await search.press('Enter');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route(`**/api/notes/${working.id}/kept?source=*`, async route => {
		if (route.request().method() === 'PUT') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByRole('listitem').filter({ hasText: 'Forest recovery' }).getByRole('button', { name: 'Attach' }).click();
		await expect.poll(() => waiting).toBe(true);
		await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
		await page.getByRole('button', { name: 'Delete note', exact: true }).click();
		await expect(page.getByLabel('Note title')).not.toHaveValue('Working note');
		release();
		await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toHaveCount(0);
		await expect.poll(async () => (await request.get(`${FAKE_API}/v1/notes/${working.id}`, { headers })).status()).toBe(404);
	} finally { release(); }
});

test('saved reading discovery retains query and acknowledgements while kept refresh is delayed', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const note = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Refresh', body: 'Body.' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('ecosystem'); await search.press('Enter');
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route(`**/api/notes/${note.id}/kept`, async route => {
		if (route.request().method() === 'GET') { waiting = true; await held; }
		await route.continue();
	});
	try {
		const first = page.getByRole('listitem').filter({ hasText: 'Forest recovery' });
		const second = page.getByRole('listitem').filter({ hasText: 'Wetland recovery' });
		await first.getByRole('button', { name: 'Attach' }).click();
		await expect.poll(() => waiting).toBe(true);
		await expect(first.getByRole('button', { name: 'Attached' })).toBeDisabled();
		await expect(search).toHaveValue('ecosystem');
		await second.getByRole('button', { name: 'Attach' }).click();
		await expect(second.getByRole('button', { name: 'Attached' })).toBeDisabled();
		release();
		await expect(first.getByRole('button', { name: 'Attached' })).toBeDisabled();
		await expect(second.getByRole('button', { name: 'Attached' })).toBeDisabled();
	} finally { release(); }
});

test('live discovery ignores a late response and searches without submission', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Typing', body: '' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	await expect(page.getByRole('listitem').filter({ hasText: 'Wetland recovery' })).toBeVisible();
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route('**/api/items/search', async route => {
		if (route.request().postDataJSON().query === 'forest') { waiting = true; await held; }
		await route.continue();
	});
	try {
		const search = page.getByRole('searchbox', { name: 'Find saved reading' });
		await search.fill('forest');
		await expect.poll(() => waiting).toBe(true);
		await search.fill('wetland');
		release();
		await expect(page.getByRole('listitem').filter({ hasText: 'Wetland recovery' })).toBeVisible();
		await expect(search).toHaveValue('wetland');
		await expect(page.getByRole('button', { name: 'Search', exact: true })).toHaveCount(0);
		await expect(page.getByRole('listitem').filter({ hasText: 'Forest recovery' })).toHaveCount(0);
	} finally { release(); }
});

test('title drafts stay local until commit and Escape cancels without a PATCH', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	const patches: Record<string, unknown>[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && req.url().endsWith(`/api/notes/${working.id}`)) patches.push(req.postDataJSON());
	});
	const title = page.getByLabel('Note title');
	await title.fill('Tentative title');
	await page.waitForTimeout(700);
	await expect(page.getByRole('button', { name: 'Open Working note', exact: true })).toBeVisible();
	await expect(page.getByRole('tab', { name: 'Working note', exact: true })).toBeVisible();
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	await title.press('Escape');
	await expect(title).toHaveValue('Working note');
	await page.waitForTimeout(700);
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
});

test('title Enter and blur normalize once, persist, and keep durable links and writing', async ({ page, baseURL, request }) => {
	const { working, field, headers } = await openReferenceNotebook(page, baseURL, request);
	const patches: { id: string; data: Record<string, unknown> }[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(req.url())) patches.push({ id: req.url().split('/').at(-1)!, data: req.postDataJSON() });
	});
	const title = page.getByLabel('Note title');
	await title.fill('  Renamed   working\n note  ');
	await title.press('Enter');
	await expect(title).toHaveValue('Renamed working note');
	await expect(page.getByLabel('Markdown note')).toBeFocused();
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => p.id === working.id && 'title' in p.data).map(p => p.data.title)).toEqual(['Renamed working note']);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Renamed working note', exact: true }).click();
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await title.fill(' Field   renamed ');
	await page.getByLabel('Markdown note').click();
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => p.id === field.id && 'title' in p.data).map(p => p.data.title)).toEqual(['Field renamed']);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Field renamed', exact: true }).click();
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await page.getByRole('link', { name: 'A second reference', exact: true }).click();
	await expect(page.locator('#writing-title')).toHaveText('Renamed working note');
	const saved = await request.get(`${FAKE_API}/v1/notes/${working.id}`, { headers });
	expect((await saved.json()).body).toBe('Working note writing stays here.');
});

test('title switching and validation keep edits on their original note', async ({ page, baseURL, request }) => {
	const { working, field, headers } = await openReferenceNotebook(page, baseURL, request);
	const patches: { id: string; data: Record<string, unknown> }[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(req.url())) patches.push({ id: req.url().split('/').at(-1)!, data: req.postDataJSON() });
	});
	const title = page.getByLabel('Note title');
	await title.fill('Old note renamed');
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await expect(title).toHaveValue('Field note');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	expect(patches.filter(p => 'title' in p.data)).toEqual([{ id: working.id, data: { title: 'Old note renamed' } }]);
	await title.fill('   ');
	await title.press('Enter');
	await expect(title).toHaveValue('Field note');
	await page.waitForTimeout(600);
	expect(patches.filter(p => 'title' in p.data)).toHaveLength(1);
	await expect(title).toHaveAttribute('maxlength', '200');
	const saved = await request.get(`${FAKE_API}/v1/notes/${field.id}`, { headers });
	expect((await saved.json()).title).toBe('Field note');
	await title.fill('Uncommitted before programmatic change');
	await page.getByRole('button', { name: 'Open Third note', exact: true }).evaluate((button: HTMLElement) => button.click());
	await expect(title).toHaveValue('Third note');
	await title.press('Enter');
	await page.waitForTimeout(600);
	const titlePatches = patches.filter(p => 'title' in p.data);
	expect(titlePatches[0]).toEqual({ id: working.id, data: { title: 'Old note renamed' } });
	expect(titlePatches.every(patch => patch.id !== 'note-3')).toBe(true);
});

test('title drafts survive body save acknowledgements and IME keys', async ({ page, baseURL, request }) => {
	const { working } = await openReferenceNotebook(page, baseURL, request);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	const patches: Record<string, unknown>[] = [];
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') {
			const patch = route.request().postDataJSON();
			patches.push(patch);
			if ('body' in patch) { waiting = true; await held; }
		}
		await route.continue();
	});
	await page.getByLabel('Markdown note').click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added writing.');
	await expect.poll(() => waiting).toBe(true);
	const title = page.getByLabel('Note title');
	await title.fill('Composition draft');
	try {
		release();
		await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
		await expect(title).toHaveValue('Composition draft');
		for (const key of ['Enter', 'Escape']) {
			await title.dispatchEvent('keydown', { key, isComposing: true, bubbles: true, cancelable: true });
			await expect(title).toBeFocused();
			await expect(title).toHaveValue('Composition draft');
		}
		await title.dispatchEvent('keydown', { key: 'Enter', keyCode: 229, bubbles: true, cancelable: true });
		await expect(title).toBeFocused();
		await expect(title).toHaveValue('Composition draft');
		expect(patches.filter(patch => 'title' in patch)).toHaveLength(0);
		await title.press('Escape');
		await expect(title).toHaveValue('Working note');
		await expect(page.getByLabel('Markdown note')).toContainText('Added writing.');
	} finally { release(); }
});

for (const pane of ['Notes library', 'Reference margin']) {
	for (const composition of ['isComposing', 'keyCode 229']) {
		test(`title ${composition} Escape leaves the narrow ${pane} and draft alone`, async ({ page, baseURL, request }) => {
			await page.setViewportSize({ width: 390, height: 844 });
			const { working } = await openReferenceNotebook(page, baseURL, request);
			const patches: Record<string, unknown>[] = [];
			page.on('request', req => {
				if (req.method() === 'PATCH' && req.url().endsWith(`/api/notes/${working.id}`)) patches.push(req.postDataJSON());
			});
			const title = page.getByLabel('Note title');
			const toggle = page.getByRole('button', { name: pane, exact: true });
			const opened = pane === 'Notes library' ? libraryPanel(page) : toggle;
			await toggle.evaluate((button: HTMLElement) => button.click());
			await expect(opened).toBeVisible();
			// The overlay makes writing inert; focus a visible pane control before
			// synthetic propagation checks, which do not model a real IME session.
			await expect(title).not.toBeFocused();
			const paneControl = pane === 'Notes library'
				? page.getByRole('searchbox', { name: 'Search all notes' })
				: page.getByRole('tab', { name: 'Links', exact: true });
			await paneControl.focus();
			await expect(paneControl).toBeFocused();
			await title.evaluate((field: HTMLTextAreaElement) => {
				field.value = 'Canceled title';
				field.dispatchEvent(new Event('input', { bubbles: true }));
			});
			const { defaultPrevented, focusUnchanged } = await title.evaluate((field, composition) => {
				const focusBefore = document.activeElement;
				const event = new KeyboardEvent('keydown', {
					key: 'Escape', bubbles: true, cancelable: true,
					...(composition === 'isComposing' ? { isComposing: true } : { keyCode: 229 })
				});
				field.dispatchEvent(event);
				return { defaultPrevented: event.defaultPrevented, focusUnchanged: document.activeElement === focusBefore };
			}, composition);
			await expect(opened).toBeVisible();
			expect(focusUnchanged).toBe(true);
			await expect(title).toHaveValue('Canceled title');
			expect(defaultPrevented).toBe(false);
			await page.waitForTimeout(700);
			expect(patches.filter(patch => 'title' in patch)).toEqual([]);
			await title.dispatchEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true });
			await expect(opened).toBeVisible();
			await expect(title).toHaveValue('Working note');
			await expect(title).not.toBeFocused();
			await page.waitForTimeout(700);
			expect(patches.filter(patch => 'title' in patch)).toEqual([]);
		});
	}
}

test('a failed committed title remains visible until the next user retry', async ({ page, baseURL, request }) => {
	const { working, headers } = await openReferenceNotebook(page, baseURL, request);
	let attempts = 0;
	await page.route(`**/api/notes/${working.id}`, async route => {
		if (route.request().method() === 'PATCH') { attempts++; await route.fulfill({ status: 503, body: '{}' }); }
		else await route.continue();
	});
	const title = page.getByLabel('Note title');
	await title.fill('Retry title');
	await title.press('Enter');
	await expect(page.getByRole('alert')).toContainText('Could not save. Your words are still here.');
	await page.waitForTimeout(900);
	expect(attempts).toBe(1);
	await page.unroute(`**/api/notes/${working.id}`);
	await page.getByLabel('Markdown note').click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Retry.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const saved = await request.get(`${FAKE_API}/v1/notes/${working.id}`, { headers });
	expect((await saved.json()).title).toBe('Retry title');
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Open Retry title', exact: true })).toBeVisible();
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
	const saved = await request.get(`${FAKE_API}/v1/notes/${field.id}/kept`, { headers: { cookie: 'tdt_session=x' } });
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

test('a note written in the notebook survives a reload', async ({ page, baseURL, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);

	// The reader bar's link carries a visible label, so the test walks the road a
	// reader walks instead of typing the URL.
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await page.getByRole('link', { name: 'Notebook' }).click();
	await expect(page).toHaveURL(/\/notes$/);
	// The margin has its own empty copy, so name the library's.
	await expect(page.locator('.library-panel .empty-copy')).toHaveText('No notes yet.');

	await page.getByRole('button', { name: 'New note' }).click();
	await page.getByLabel('Note title').fill('Main Street parking');
	// The writing area is the study's live-preview editor, so text goes in through it.
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Parking moves behind the library in January.');

	// The notebook saves on a pause in typing, so wait for the queue's own report
	// rather than sleeping.
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);

	// A reload is answered by the server load, which reads the same stand-in store:
	// this proves the save landed rather than merely staying on screen.
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Open Main Street parking' })).toBeVisible();
	// The body is the server's business: asking the stand-in proves the save carried
	// it, where reading the editor would only prove the editor still has it.
	const stored = await request.get(`${FAKE_API}/v1/notes/note-1`, {
		headers: { cookie: 'tdt_session=x' }
	});
	expect((await stored.json()).body).toBe('Parking moves behind the library in January.');
});

test('a passage kept from the reader is waiting in the notebook', async ({ page, baseURL }) => {
	// One commented mark on the story the sample paper opens, so the reader's own
	// notes panel has a row to keep. Marks are the one thing the stand-in API does
	// not model, so this is the only mock in the file.
	await page.route('**/api/highlights/**', (route) =>
		route.fulfill({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify({
				items: [
					{
						id: 'mark-1',
						block_index: 0,
						start_offset: 0,
						end_offset: 28,
						quote: 'The Town Council voted 5–2',
						colour: 'amber',
						note: 'An ending might be a cue to think.'
					}
				]
			})
		})
	);

	await openReader(page, baseURL);
	await page.locator('.placed-sheet .story-headline').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();

	// The notebook is reachable from the reading surface itself, not only from the
	// paper's bar: a reader who is mid-story should not have to back out to file
	// something.
	await expect(
		page.locator('.article-bar').getByRole('link', { name: 'Notebook' })
	).toBeVisible();

	// The reading comment stays attached to its passage in the gutter.
	const panel = page.locator('.inline-notes');
	await expect(panel).toContainText('An ending might be a cue to think.');

	await panel.getByRole('button', { name: 'Keep in a note' }).first().click();
	const picker = page.getByRole('dialog', { name: 'Keep in a note' });
	await expect(picker).toBeVisible();

	await picker.getByLabel('New note title').fill('Attention');
	await picker.getByRole('button', { name: 'Create and keep' }).click();
	await expect(picker).toHaveCount(0);

	// The notebook is rendered from the server's copy of the same store the picker
	// wrote to, so the kept quote has to be there on the first paint.
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Open Attention' })).toBeVisible();
	const kept = page.getByRole('region', { name: 'Kept from the reading' });
	await expect(kept.locator('.capture-quote').first()).toContainText('The Town Council voted 5–2');

	await kept.getByRole('button', { name: 'Unpin' }).first().click();
	await expect(kept).toHaveCount(0);
});

test('the notebook asks a visitor to sign in instead of looking empty', async ({ page }) => {
	// Before the server load existed, `/notes` answered 401 from the proxy and the
	// page said "not connected" — indistinguishable from a broken notebook.
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await expect(page).toHaveURL(/\/login/);
});

test('a property added in the notebook is stored with the note', async ({
	page,
	baseURL,
	request
}) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Friction' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);

	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Friction' }).click();

	// The study keeps properties folded away until asked for.
	await page.getByText('Properties', { exact: true }).click();
	await page.getByRole('button', { name: '＋ Add property' }).click();

	await page.getByLabel('Property name').last().fill('Status');
	await page.getByLabel('Value for Property').last().fill('seedling');
	await page.getByRole('button', { name: '＋ Add property' }).click();

	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);

	// The server is the arbiter: the property round-trips through the wire shape.
	const stored = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers });
	const properties = (await stored.json()).properties as { name: string }[];
	expect(properties.map((property) => property.name)).toContain('Status');
});

test('the command palette finds a note, and the library understands a field', async ({
	page,
	baseURL,
	request
}) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', tags: ['attention'] }
	});
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);

	await page.goto('/notes', { waitUntil: 'networkidle' });

	// The command palette opens separately from the library search.
	await page.keyboard.press('Control+Shift+p');
	const palette = page.getByRole('dialog', { name: 'Command palette' });
	await expect(palette).toBeVisible();
	await palette.getByRole('combobox').fill('Walking');
	await page.keyboard.press('Enter');
	await expect(palette).toHaveCount(0);
	await expect(page.getByRole('tab', { name: 'Walking makes room' })).toBeVisible();

	// The library runs the study's query language, not a substring match.
	await page.getByPlaceholder('Search notes…').fill('title:Attention');
	await expect(page.getByRole('button', { name: /^Open / })).toHaveCount(1);
	await expect(page.getByRole('button', { name: 'Open Attention needs an ending' })).toBeVisible();
});

test('shortcut library search preserves its query and cedes an open palette', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const search = page.getByRole('searchbox', { name: 'Search all notes' });
	await search.fill('title:Working');
	await page.getByLabel('Note title').focus();
	await page.keyboard.press('Control+Shift+p');
	await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
	await page.keyboard.press('Control+k');
	await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
	await expect(search).toBeFocused();
	await expect(search).toHaveValue('title:Working');
});

test('shortcut narrow library replaces the open palette and preserves its query', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	await page.keyboard.press('Control+k');
	const search = page.getByRole('searchbox', { name: 'Search all notes' });
	await search.fill('title:Working');
	await page.keyboard.press('Control+o');
	await expect(page.getByRole('combobox', { name: 'Switch to a note' })).toBeFocused();
	await page.keyboard.press('Control+k');
	await expect(search).toBeVisible();
	await expect(search).toBeFocused();
	await expect(search).toHaveValue('title:Working');
	expect(await search.evaluate(el => !!el.closest('[inert]'))).toBe(false);
	await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
});

test('shortcut narrow create from source preserves the unfinished comment and exposes writing', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader', exact: true });
	await source.getByRole('button', { name: 'Edit comment', exact: true }).click();
	await source.getByLabel('Edit comment', { exact: true }).fill('An unfinished margin thought.');
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	await field.fill('A narrow thought');
	await field.press('Enter');
	const title = page.getByLabel('Note title');
	await expect(title).toHaveValue('A narrow thought');
	await expect(title).toBeVisible();
	await expect(title).toBeFocused();
	expect(await title.evaluate(el => !!el.closest('[inert]'))).toBe(false);
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
	await page.keyboard.press('Control+o');
	await field.fill('Working note');
	await field.press('Enter');
	await expect(title).toHaveValue('Working note');
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await expect(source.getByLabel('Edit comment', { exact: true })).toHaveValue('An unfinished margin thought.');
});

test('shortcut quick switch prefers notes and suppresses normalized duplicate creation', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByLabel('Note title').focus();
	await page.keyboard.press('Control+o');
	const palette = page.getByRole('dialog', { name: 'Command palette' });
	const field = palette.getByRole('combobox', { name: 'Switch to a note' });
	await expect(field).toBeFocused();
	await field.fill('  ＷＯＲＫＩＮＧ   note  ');
	await expect(palette.getByRole('button', { name: /Create/ })).toHaveCount(0);
	await field.fill('Field');
	await expect(palette.getByRole('option').first()).toContainText('Field note');
	await field.press('Enter');
	await expect(page.getByLabel('Note title')).toHaveValue('Field note');
	await expect(page.getByLabel('Note title')).toBeFocused();
	await page.keyboard.press('Control+o');
	await field.fill('A new thought');
	await expect(palette.getByRole('button', { name: 'Create “A new thought” New note' })).toBeVisible();
	await field.press('Enter');
	await expect(page.getByLabel('Note title')).toHaveValue('A new thought');
	await expect(page.getByLabel('Note title')).toBeFocused();
});

test('shortcut modal traps focus, resets modes, respects composition and cancels without writes', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	await title.focus();
	let writes = 0;
	page.on('request', (req) => { if (/\/api\/notes(?:\/|$)/.test(new URL(req.url()).pathname) && ['POST', 'PATCH', 'DELETE'].includes(req.method())) writes++; });
	await page.keyboard.press('Control+o');
	const dialog = page.getByRole('dialog', { name: 'Command palette' });
	const field = dialog.getByRole('combobox');
	await field.fill('note');
	await field.press('ArrowDown');
	await expect(field).toHaveAttribute('aria-activedescendant', 'palette-1');
	await field.fill('Field');
	await expect(field).toHaveAttribute('aria-activedescendant', 'palette-0');
	await expect(dialog.getByRole('option').first()).toHaveAttribute('aria-selected', 'true');
	await page.keyboard.press('Control+Shift+p');
	await expect(field).toHaveValue('');
	await expect(field).toHaveAttribute('aria-label', 'Search notes and commands');
	await page.keyboard.press('Control+o');
	await expect(field).toHaveValue('');
	await field.fill('not yet created');
	await field.dispatchEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true });
	await field.dispatchEvent('keydown', { key: 'Escape', isComposing: true, bubbles: true });
	await expect(dialog).toBeVisible();
	await field.press('Shift+Tab');
	await expect(dialog.locator('button').last()).toBeFocused();
	await page.keyboard.press('Tab');
	await expect(field).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(dialog).toHaveCount(0);
	await expect(title).toBeFocused();
	expect(writes).toBe(0);
});

test('shortcut pending create selects the existing optimistic draft and saves one initial title', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	const creates: Record<string, unknown>[] = [];
	const patches: Record<string, unknown>[] = [];
	await page.route('**/api/notes', async route => {
		if (route.request().method() !== 'POST') return route.continue();
		creates.push(route.request().postDataJSON());
		await held;
		await route.continue();
	});
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postDataJSON());
	});
	try {
		await page.keyboard.press('Control+o');
		const field = page.getByRole('combobox', { name: 'Switch to a note' });
		await field.fill('  A   pending thought  ');
		await field.press('Enter');
		await expect.poll(() => creates.length).toBe(1);
		expect(creates[0].title).toBe('A pending thought');
		expect(creates[0].body).toBe('');
		await expect(page.getByLabel('Note title')).toHaveValue('A pending thought');
		await expect(page.locator('[data-unsaved="1"]')).toBeVisible();
		await page.keyboard.press('Control+o');
		await field.fill(' Ａ   pending thought ');
		const dialog = page.getByRole('dialog', { name: 'Command palette' });
		await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
		await expect(dialog.getByRole('option')).toHaveCount(1);
		await field.press('Enter');
		await expect(page.getByLabel('Note title')).toHaveValue('A pending thought');
		await expect(page.getByLabel('Note title')).toBeFocused();
		expect(creates).toHaveLength(1);
		release();
		await expect(page.locator('[data-unsaved="0"]')).toBeVisible();
		expect(creates).toHaveLength(1);
		expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	} finally { release(); }
});

test('shortcut failed create keeps title and writing until an edit retries the queue', async ({ page, baseURL, request }) => {
	const { headers } = await openReferenceNotebook(page, baseURL, request);
	const creates: Record<string, unknown>[] = [];
	const patches: Record<string, unknown>[] = [];
	await page.route('**/api/notes', async route => {
		if (route.request().method() !== 'POST') return route.continue();
		creates.push(route.request().postDataJSON());
		if (creates.length === 1) return route.fulfill({ status: 503, json: { code: 'unavailable' } });
		await route.continue();
	});
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postDataJSON());
	});
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	await field.fill('  Retry   thought  ');
	await field.press('Enter');
	await expect(page.getByRole('alert')).toContainText('Could not save. Your words are still here.');
	await expect(page.getByLabel('Note title')).toHaveValue('Retry thought');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Words kept through retry.');
	await expect(page.locator('[data-unsaved="0"]')).toBeVisible();
	expect(creates.map(row => row.title)).toEqual(['Retry thought', 'Retry thought']);
	expect(creates[1].body).toBe('Words kept through retry.');
	expect(patches.filter(patch => 'title' in patch)).toEqual([]);
	const rows = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
	const saved = (Array.isArray(rows) ? rows : rows.items).filter((row: { title: string }) => row.title === 'Retry thought');
	expect(saved).toHaveLength(1);
	expect(saved[0].body).toBe('Words kept through retry.');
	await expect(page.getByLabel('Note title')).toHaveValue('Retry thought');
});

test('shortcut keyboard selection remains visible while moving and filtering long results', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	for (let i = 0; i < 30; i++) await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: `Thought ${String(i).padStart(2, '0')}` } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.keyboard.press('Control+o');
	const field = page.getByRole('combobox', { name: 'Switch to a note' });
	const list = page.getByRole('listbox', { name: 'Results' });
	await field.fill('Thought');
	const selectedIsVisible = async () => list.evaluate(el => {
		const row = el.querySelector('[aria-selected="true"]')!;
		const bounds = el.getBoundingClientRect();
		const selected = row.getBoundingClientRect();
		return selected.top >= bounds.top - 1 && selected.bottom <= bounds.bottom + 1;
	});
	for (let i = 0; i < 20; i++) await field.press('ArrowDown');
	await expect.poll(selectedIsVisible).toBe(true);
	await field.fill('Thought 00');
	await expect.poll(selectedIsVisible).toBe(true);
});

test('shortcut routing from focused editor preserves writing for Control and Meta', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+Home');
	const body = await editor.innerText();
	const patches: string[] = [];
	page.on('request', req => {
		if (req.method() === 'PATCH' && /\/api\/notes\/[^/]+$/.test(new URL(req.url()).pathname)) patches.push(req.postData() ?? '');
	});
	for (const modifier of ['Control', 'Meta']) {
		for (const [key, name] of [['Shift+p', 'Search notes and commands'], ['o', 'Switch to a note'], ['k', 'Search all notes']]) {
			await editor.focus();
			await expect(editor).toBeFocused();
			await page.keyboard.press(`${modifier}+${key}`);
			const target = page.getByRole(key === 'k' ? 'searchbox' : 'combobox', { name });
			await expect(target).toBeFocused();
			await expect(editor).toHaveText(body);
			if (key !== 'k') await page.keyboard.press('Escape');
		}
	}
	expect(patches).toEqual([]);
});

test('shortcut capture leaves composition and alternate modifiers alone', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.focus();
	for (const options of [
		{ isComposing: true },
		{ keyCode: 229 },
		{ altKey: true },
		{ altGraphKey: true }
	]) {
		await editor.evaluate((element, modifiers) => {
			const event = new KeyboardEvent('keydown', { key: 'P', ctrlKey: true, shiftKey: true, bubbles: true, cancelable: true, ...modifiers });
			if ('altGraphKey' in modifiers) Object.defineProperty(event, 'getModifierState', { value: (key: string) => key === 'AltGraph' });
			element.dispatchEvent(event);
		}, options);
		// CodeMirror may handle an unclaimed shortcut; check the notebook UI instead.
		await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
	}
});

test('shortcut palette cancellation preserves forward and multiline selection', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' first');
	await page.keyboard.press('Enter');
	await page.keyboard.type('second line');
	for (const keys of [
		['ControlOrMeta+Home', 'Shift+ArrowRight', 'Shift+ArrowRight'],
		['ControlOrMeta+End', 'Shift+ArrowUp']
	]) {
		for (const key of keys) await page.keyboard.press(key);
		const selection = await editor.evaluate(() => {
			const s = window.getSelection()!;
			return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() };
		});
		expect(selection.text.length).toBeGreaterThan(0);
		if (keys.length === 2) expect(selection.text).toContain('\n');
		await page.keyboard.press('Control+Shift+p');
		await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
		await page.keyboard.press('Escape');
		await expect(editor).toBeFocused();
		await expect.poll(() => editor.evaluate(() => {
			const s = window.getSelection()!;
			return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() };
		})).toEqual(selection);
	}
});

test('shortcut command and library detours retain editor DOM selection undo and tab order', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	const order = await tabs.getByRole('tab').allTextContents();
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added');
	await page.keyboard.press('Shift+ArrowLeft');
	await page.keyboard.press('Shift+ArrowLeft');
	await editor.evaluate(element => { const s = window.getSelection()!; (window as any).__shortcutEditor = element; (window as any).__shortcutSelection = { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; });
	await page.keyboard.press('Control+Shift+p');
	await expect(page.getByRole('combobox', { name: 'Search notes and commands' })).toBeFocused();
	await page.keyboard.press('Escape');
	await expect(editor).toBeFocused();
	await expect.poll(() => editor.evaluate(() => { const s = window.getSelection()!; return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; })).toEqual(await page.evaluate(() => (window as any).__shortcutSelection));
	await page.keyboard.press('Control+k');
	await page.getByRole('searchbox', { name: 'Search all notes' }).fill('title:Working');
	await page.getByLabel('Note title').focus();
	await page.getByLabel('Note title').press('Enter');
	await expect(editor).toBeFocused();
	expect(await editor.evaluate(element => element === (window as any).__shortcutEditor)).toBe(true);
	await expect.poll(() => editor.evaluate(() => { const s = window.getSelection()!; return { anchor: s.anchorOffset, focus: s.focusOffset, text: s.toString() }; })).toEqual(await page.evaluate(() => (window as any).__shortcutSelection));
	expect(await tabs.getByRole('tab').allTextContents()).toEqual(order);
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).not.toContainText(' Added');
});

test('shortcut result buttons activate with Enter and Space and scrim restores the opener', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	const title = page.getByLabel('Note title');
	let writes = 0;
	page.on('request', req => { if (/\/api\/notes(?:\/|$)/.test(new URL(req.url()).pathname) && ['POST', 'PATCH', 'DELETE'].includes(req.method())) writes++; });
	for (const key of ['Enter', 'Space']) {
		await title.focus();
		await page.keyboard.press('Control+o');
		const dialog = page.getByRole('dialog', { name: 'Command palette' });
		const field = dialog.getByRole('combobox');
		await field.fill('Field');
		const result = dialog.getByRole('option').first().getByRole('button');
		await field.press('Tab');
		await expect(result).toBeFocused();
		await result.press(key);
		await expect(title).toHaveValue('Field note');
		await expect(title).toBeFocused();
	}
	await page.keyboard.press('Control+o');
	await page.getByRole('button', { name: 'Close command palette' }).click({ position: { x: 5, y: 5 } });
	await expect(title).toBeFocused();
	expect(writes).toBe(0);
});

test('shortcut quick switch excludes metadata and rejects invalid titles', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.keyboard.press('Control+o');
	const dialog = page.getByRole('dialog', { name: 'Command palette' });
	const field = dialog.getByRole('combobox');
	await field.fill('New note');
	await expect(dialog.getByRole('option')).toHaveCount(1);
	await expect(dialog.getByRole('option')).toContainText('Create');
	await field.fill('x'.repeat(201));
	await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
	await field.fill('   ');
	await expect(dialog.getByRole('button', { name: /Create/ })).toHaveCount(0);
});

test('shortcut screenshots capture visible, contained desktop and narrow palette states', async ({ page, baseURL, request, browserName }, testInfo) => {
	await openReferenceNotebook(page, baseURL, request);
	for (const width of [1440, 390]) {
		await page.setViewportSize({ width, height: 844 });
		await page.keyboard.press('Control+o');
		const field = page.getByRole('combobox', { name: 'Switch to a note' });
		await field.fill('Field');
		await expect(field).toBeFocused();
		await expect(field).toBeVisible();
		expect(await field.evaluate(el => !!el.closest('[inert]'))).toBe(false);
		const panel = page.locator('.palette-panel');
		const box = await panel.boundingBox();
		expect(box).not.toBeNull();
		expect(box!.x).toBeGreaterThanOrEqual(0);
		expect(box!.x + box!.width).toBeLessThanOrEqual(width);
		expect(box!.y).toBeGreaterThanOrEqual(0);
		expect(box!.y + box!.height).toBeLessThanOrEqual(844);
		await expect(panel.getByRole('option').first()).toContainText('Field note');
		await page.screenshot({ path: testInfo.outputPath(`shortcut-${browserName}-${width}.png`), animations: 'disabled' });
		await page.keyboard.press('Escape');
	}
});

test('typing [[ offers the reader their own notes', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Attention needs an ending' } });
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room for thought' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Attention needs an ending' }).click();

	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Compare this with [[Walk');

	const picker = page.getByLabel('Link a note');
	await expect(picker).toBeVisible();
	await picker.getByRole('button', { name: 'Link Walking makes room for thought' }).click();

	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const stored = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers });
	// Title-first, like Obsidian: a link names the note until the title cannot identify it.
	expect((await stored.json()).body).toContain('[[Walking makes room for thought]]');
});

test('selected and copied links follow a newly saved note after rename and reload', async ({ page, baseURL, request, browserName }) => {
	if (browserName === 'chromium') {
		await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
	} else {
		// WebKit cannot grant clipboard permissions. Capture the application's real
		// writeText arguments; this does not test the native OS clipboard.
		await page.addInitScript(() => {
			const writes: string[] = [];
			Object.defineProperty(window, '__clipboardWrites', { value: writes });
			Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (text: string) => { writes.push(text); } } });
		});
	}
	const copied = async () => browserName === 'chromium'
		? page.evaluate(() => navigator.clipboard.readText())
		: page.evaluate(() => (window as unknown as { __clipboardWrites: string[] }).__clipboardWrites.at(-1));
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const owner = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Link owner', body: 'Before  after.' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'New note', exact: true }).click();
	await page.getByLabel('Note title').fill('Fresh target');
	await page.getByLabel('Note title').press('Enter');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await page.getByLabel('Markdown note').fill('Target writing belongs here.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const listing = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
	const target = listing.items.find((note: { title: string }) => note.title === 'Fresh target');
	expect(target.id).not.toBe('draft-1');
	await page.getByRole('button', { name: 'Open Link owner', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+Home');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.press('ArrowRight');
	await page.keyboard.type('[[Fresh');
	await page.getByLabel('Link a note').getByRole('button', { name: 'Link Fresh target' }).click();
	const link = '[[Fresh target]]';
	// Raw source while the caret sits in the token, its label once the caret leaves.
	await expect(editor).toHaveText(`Before ${link} after.`);
	await page.keyboard.type('X');
	await expect(editor).toHaveText('Before Fresh targetX after.');
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).toContainText('Fresh target');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const saved = await (await request.get(`${FAKE_API}/v1/notes/${owner.id}`, { headers })).json();
	expect(saved.body).toBe(`Before ${link} after.`);
	await page.locator('.library-row').filter({ has: page.getByRole('button', { name: 'Open Fresh target', exact: true }) }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Copy link', exact: true }).click();
	expect(await copied()).toBe(link);
	await expect(page.getByLabel('Note title')).toHaveValue('Link owner');
	await expect(editor).toContainText('Fresh target');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await expect(page.getByRole('link', { name: 'Fresh target', exact: true })).toBeVisible();
	await page.getByRole('link', { name: 'Fresh target', exact: true }).click();
	await expect(page.locator('#writing-title')).toHaveText('Fresh target');
	await expect(page.getByLabel('Markdown note')).toHaveText('Target writing belongs here.');
	await page.getByRole('tab', { name: 'Links', exact: true }).click();
	await page.getByRole('region', { name: 'Linked from other notes' }).getByRole('button', { name: 'Read Link owner in the margin' }).click();
	await expect(page.getByLabel('Note reference').getByText(`Before Fresh target after.`)).toBeVisible();
	await expect(page.locator('#writing-title')).toHaveText('Fresh target');
	await page.getByRole('button', { name: 'Back to references' }).click();
	await page.getByRole('button', { name: 'Edit note', exact: true }).click();
	await page.getByLabel('Note title').fill('Renamed target');
	await page.getByLabel('Note title').press('Enter');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await page.getByRole('button', { name: 'Open Link owner', exact: true }).click();
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	// The link names the note, so the rename reached the reference and the reading.
	await page.getByRole('link', { name: 'Renamed target', exact: true }).click();
	await expect(page.locator('#writing-title')).toHaveText('Renamed target');
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Link owner', exact: true }).click();
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	// The link names the note, so the rename reached the reference and the reading.
	await page.getByRole('link', { name: 'Renamed target', exact: true }).click();
	await expect(page.locator('#writing-title')).toHaveText('Renamed target');
	await page.locator('.library-row').filter({ has: page.getByRole('button', { name: 'Open Renamed target', exact: true }) }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Copy link', exact: true }).click();
	expect(await copied()).toBe('[[Renamed target]]');
});

test('pending note identity cannot be copied or offered until creation and title save', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const owner = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Persisted owner', body: 'Owner: ' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.addInitScript(() => {
		const writes: string[] = [];
		Object.defineProperty(window, '__clipboardWrites', { value: writes });
		Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (text: string) => { writes.push(text); } } });
	});
	await page.goto('/notes', { waitUntil: 'networkidle' });
	let release = () => {};
	const held = new Promise<void>(resolve => release = resolve);
	let waiting = false;
	await page.route('**/api/notes', async route => {
		if (route.request().method() === 'POST') { waiting = true; await held; }
		await route.continue();
	});
	try {
		await page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'New note', exact: true }).click();
		await expect.poll(() => waiting).toBe(true);
		await page.getByLabel('Note title').fill('Pending target');
		await page.getByLabel('Note title').press('Enter');
		await page.locator('.library-row').filter({ has: page.getByRole('button', { name: 'Open Pending target', exact: true }) }).click({ button: 'right' });
		await expect(page.getByRole('menuitem', { name: 'Copy link', exact: true })).toBeDisabled();
		await page.keyboard.press('Escape');
		await page.getByRole('button', { name: 'Open Persisted owner', exact: true }).click();
		const editor = page.getByLabel('Markdown note');
		await editor.click();
		await page.keyboard.press('ControlOrMeta+End');
		await page.keyboard.type('[[Pending');
		await expect(page.getByLabel('Link a note').getByRole('button', { name: 'Link Pending target' })).toHaveCount(0);
		await expect(editor).toHaveText('Owner: [[Pending');
		expect(await editor.textContent()).not.toContain('draft-');
		release();
		await expect.poll(async () => {
			const listing = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
			return listing.items.find((note: { title: string }) => note.title === 'Pending target')?.id;
		}).toBeTruthy();
		const listing = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
		const target = listing.items.find((note: { title: string }) => note.title === 'Pending target');
		expect(target.id).not.toContain('draft-');
		await expect(page.getByLabel('Link a note').getByRole('button', { name: 'Link Pending target' })).toBeVisible();
		await page.getByLabel('Link a note').getByRole('button', { name: 'Link Pending target' }).click();
		const link = '[[Pending target]]';
		// The caret sits in the token here, so the raw source shows.
		await expect(editor).toHaveText(`Owner: ${link}`);
		await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
		const saved = await (await request.get(`${FAKE_API}/v1/notes/${owner.id}`, { headers })).json();
		expect(saved.body).toBe(`Owner: ${link}`);
		await page.locator('.library-row').filter({ has: page.getByRole('button', { name: 'Open Pending target', exact: true }) }).click({ button: 'right' });
		await page.getByRole('menuitem', { name: 'Copy link', exact: true }).click();
		expect(await page.evaluate(() => (window as unknown as { __clipboardWrites: string[] }).__clipboardWrites)).toEqual([link]);
	} finally { release(); }
});

for (const width of [390, 1024, 1440]) {
	test(`paper settings and reading scale are reachable at ${width}px`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await openReader(page, baseURL);
		const settings = page.getByRole('button', { name: 'Reader settings', exact: true });
		const box = await settings.boundingBox();
		expect(box).not.toBeNull();
		expect(box!.x).toBeGreaterThanOrEqual(0);
		expect(box!.x + box!.width).toBeLessThanOrEqual(width);
		await settings.click();
		const preferences = page.getByRole('dialog', { name: 'Reading preferences' });
		await preferences.getByRole('button', { name: 'Newsprint', exact: true }).click();
		await expect(preferences.getByRole('button', { name: 'Newsprint', exact: true })).toHaveAttribute('aria-pressed', 'true');
		await preferences.getByRole('button', { name: 'Bright', exact: true }).click();
		await preferences.getByRole('button', { name: 'Close settings', exact: true }).click();
		const scale = page.getByLabel('Current reading scale');
		await expect(scale).toBeVisible();
		await expect(scale).toHaveText('Fit');
		await page.getByRole('button', { name: 'Zoom in', exact: true }).click();
		await expect(scale).toHaveText(/^\d+%$/);
		await page.getByRole('button', { name: 'Zoom out', exact: true }).click();
		await expect(scale).toHaveText('Fit');
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
		await page.locator('.reader-bar').screenshot({ path: `test-results/reader-fit-${width}.png`, animations: 'disabled' });
	});

	test(`notebook settings and panes remain usable at ${width}px`, async ({ page, baseURL, request }) => {
		await page.setViewportSize({ width, height: 900 });
		await request.post(`${FAKE_API}/v1/notes`, {
			headers: { cookie: 'tdt_session=x' },
			data: { title: 'A desk that fits', body: '**Keep writing.**' }
		});
		await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
		await page.goto(EDITION, { waitUntil: 'networkidle' });
		await page.getByRole('link', { name: 'Notebook' }).click();
		await expect(page.getByRole('link', { name: '← Return to paper' })).toBeVisible();

		const margin = page.getByRole('button', { name: 'Reference margin', exact: true });
		await expect(libraryPanel(page)).toHaveCount(width >= 1280 ? 1 : 0);
		await expect(librarySpine(page)).toHaveCount(width >= 1280 ? 0 : 1);
		await expect(margin).toHaveAttribute('aria-pressed', String(width > 900));
		if (width < 1280) {
			await openLibrary(page);
			const search = page.getByPlaceholder('Search notes…');
			await search.focus();
			await page.keyboard.press('Control+Shift+p');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeVisible();
			await page.keyboard.press('Escape');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
			await expect(libraryPanel(page)).toBeVisible();
			await expect(search).toBeFocused();
		}
		await page.getByRole('button', { name: 'Open A desk that fits' }).click();
		if (width < 1280) {
			// Opening a note from the overlay library closes it, and the writing takes focus.
			await expect(libraryPanel(page)).toHaveCount(0);
			await expect(page.getByLabel('Note title')).toBeFocused();
		}
		await expect(page.getByLabel('Note title')).toBeVisible();
		if (width > 900) await margin.click();
		await margin.click();
		await expect(page.getByRole('region', { name: 'Reference margin' })).toBeVisible();
		await page.getByRole('button', { name: 'Close reference margin' }).click();
		await expect(margin).toBeFocused();
		await expect(page.getByRole('region', { name: 'Reference margin' })).toHaveCount(0);

		const settings = page.getByLabel('Settings', { exact: true });
		await settings.click();
		const menu = page.locator('.view-menu');
		await menu.getByRole('button', { name: 'Slate', exact: true }).click();
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await menu.getByRole('button', { name: 'Compact', exact: true }).click();
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-density', 'compact');
		await expect(menu).toHaveAttribute('open', '');
		await page.keyboard.press('Escape');
		await expect(menu).not.toHaveAttribute('open', '');
		await expect(settings).toBeFocused();
		await settings.click();
		await page.locator('.writing-footer').click();
		await expect(menu).not.toHaveAttribute('open', '');

		await page.getByRole('button', { name: 'Markdown source', exact: true }).click();
		await expect(page.getByRole('button', { name: 'Markdown source', exact: true })).toHaveAttribute('aria-pressed', 'true');
		await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
		await page.reload({ waitUntil: 'networkidle' });
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await expect(page.locator('.notebook-study')).toHaveAttribute('data-density', 'compact');
		await expect(page.getByRole('button', { name: 'Markdown source', exact: true })).toHaveAttribute('aria-pressed', 'true');
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
		await settings.click();
		await page.screenshot({ path: `test-results/notebook-settings-${width}.png`, animations: 'disabled' });
	});
}

test('personalizes the writing surface and remembers the desktop workspace', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, {
		headers: { cookie: 'tdt_session=x' },
		data: { title: 'My workspace', body: 'A quiet place to write.' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const divider = page.getByRole('slider', { name: 'Resize the margin' });
	await divider.press('ArrowRight');
	await expect(divider).toHaveAttribute('aria-valuenow', '400');
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('group', { name: 'Accent', exact: true }).getByRole('button', { name: 'Sage' }).click();
	await page.getByRole('group', { name: 'Writing font', exact: true }).getByRole('button', { name: 'Sans' }).click();
	await page.getByLabel('Text size', { exact: true }).selectOption('22');
	await page.getByRole('button', { name: 'Full width', exact: true }).click();
	const surface = page.locator('.notebook-study');
	await expect(surface).toHaveAttribute('data-accent', 'sage');
	await expect(surface).toHaveAttribute('data-font', 'sans');
	await expect(surface).toHaveAttribute('data-width', 'full');
	await expect(page.locator('.cm-content')).toHaveCSS('font-size', '22px');
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.reload({ waitUntil: 'networkidle' });
	await expect(surface).toHaveAttribute('data-font', 'sans');
	await expect(surface).toHaveAttribute('data-accent', 'sage');
	await expect(surface).toHaveAttribute('data-width', 'full');
	await expect(libraryPanel(page)).toHaveCount(0);
	await expect(librarySpine(page)).toBeVisible();
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
	await expect(page.locator('.cm-content')).toHaveCSS('font-size', '22px');
	expect(await surface.evaluate((node) => (node as HTMLElement).style.getPropertyValue('--margin-width'))).toBe('400px');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await expect(page.locator('.note-prose').first()).toHaveCSS('font-size', '22px');
	await expect(page.locator('#writing-title')).toHaveCount(1);
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Reset appearance', exact: true }).click();
	await expect(surface).toHaveAttribute('data-font', 'serif');
	await expect(surface).toHaveAttribute('data-width', 'focused');
	await expect(surface).toHaveAttribute('data-accent', 'default');
});

test('optional appearance storage cannot block writing', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, {
		headers: { cookie: 'tdt_session=x' }, data: { title: 'Still writing' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.addInitScript(() => {
		Storage.prototype.getItem = () => { throw new DOMException('Storage blocked', 'SecurityError'); };
		Storage.prototype.setItem = () => { throw new DOMException('Storage blocked', 'SecurityError'); };
	});
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Sage', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Preferences are optional. My words are not.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const stored = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers: { cookie: 'tdt_session=x' } });
	expect((await stored.json()).body).toBe('Preferences are optional. My words are not.');
});

test('account appearance survives a fresh browser without carrying desktop pane geometry', async ({ page, baseURL, browser, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await page.getByRole('button', { name: 'Mono', exact: true }).click();
	await page.getByLabel('Text size', { exact: true }).selectOption('23');
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('slider', { name: 'Resize the margin' }).press('ArrowRight');

	const stored = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers: { cookie: 'tdt_session=x' } });
	expect((await stored.json()).preferences).toEqual({ theme: 'night', font: 'mono', size: 23, width: 'focused', accent: 'default', density: 'comfortable', source_mode: false });

	const clean = await browser.newContext({ baseURL, viewport: { width: 390, height: 900 } });
	try {
		await clean.addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
		const mobile = await clean.newPage();
		await mobile.goto('/notes', { waitUntil: 'networkidle' });
		await expect(mobile.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await expect(mobile.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
		await expect(libraryPanel(mobile)).toHaveCount(0);
		await expect(librarySpine(mobile)).toBeVisible();
		await expect(mobile.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
		expect(await mobile.locator('.notebook-study').evaluate((node) => (node as HTMLElement).style.getPropertyValue('--margin-width'))).toBe('380px');
		expect(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
	} finally { await clean.close(); }
});

test('accounts in one browser do not share appearance or remembered panes', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('slider', { name: 'Resize the margin' }).press('ArrowRight');

	await page.context().addCookies([{ name: 'tdt_session', value: 'y', url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'light');
	await expect(libraryPanel(page)).toBeVisible();
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '380');
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Sepia', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');

	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(libraryPanel(page)).toHaveCount(0);
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '400');
	const keys = await page.evaluate(() => Object.keys(localStorage).filter((key) => key.startsWith('tdt-notebook-device:')));
	expect(keys.sort()).toEqual(['tdt-notebook-device:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'tdt-notebook-device:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb']);
});

test('legacy appearance needs explicit import and cannot replace saved account choices', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.addInitScript(() => localStorage.setItem('tdt-notebook-view', JSON.stringify({ theme: 'night', font: 'mono', libraryOpen: false, marginWidth: 540 })));
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'light');
	await expect(libraryPanel(page)).toBeVisible();
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Use previous appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '380');
	await expect(page.getByRole('button', { name: 'Use previous appearance', exact: true })).toHaveCount(0);
	// Leave the legacy key intact: it may belong to someone else on this device.
	expect(await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-notebook-view')!).marginWidth)).toBe(540);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await page.getByLabel('Settings', { exact: true }).click();
	await expect(page.getByRole('button', { name: 'Use previous appearance', exact: true })).toHaveCount(0);
});

test('a failed appearance load neither overwrites saved choices nor blocks writing', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x' };
	const appearance = { theme: 'night', font: 'sans', accent: 'sage', size: 22, width: 'full', density: 'compact', source_mode: false };
	await request.put(`${FAKE_API}/v1/notebook/prefs`, { headers, data: appearance });
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'An unavailable preference is not an empty record' } });
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { data: { get: 503 } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await expect(page.getByRole('button', { name: 'Slate', exact: true })).toBeDisabled();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'load-error');
	await page.keyboard.press('Escape');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Writing still saves.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { data: { get: 200 } });
	const stored = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers });
	expect((await stored.json()).preferences).toEqual(appearance);
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Retry appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'sans');
	const note = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers });
	expect((await note.json()).body).toBe('Writing still saves.');
});

test('failed appearance saves keep the latest choices for visible retry', async ({ page, baseURL, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.route('**/api/notebook/prefs', (route) => route.fulfill({ status: 503, body: '{}' }));
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await page.getByRole('button', { name: 'Mono', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'save-error');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
	await expect(page.getByRole('button', { name: 'Retry appearance', exact: true })).toBeVisible();
	const before = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers: { cookie: 'tdt_session=x' } });
	expect((await before.json()).saved).toBe(false);
	await page.unroute('**/api/notebook/prefs');
	await page.getByRole('button', { name: 'Retry appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
});

async function openKeptSource(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'My own unfinished paragraph.' } });
	const note = await response.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	if (!await page.getByRole('region', { name: 'Reference margin', exact: true }).isVisible()) await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.getByRole('button', { name: 'Read passage from Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toBeVisible();
	return note;
}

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
		const saved = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: 'tdt_session=x' } });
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
		const rows = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: 'tdt_session=x' } });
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
	const response = await request.patch(`${FAKE_API}/v1/highlights/mark-1`, { headers: { cookie: 'tdt_session=x' }, data: { note: 'Changed elsewhere.' } });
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
	const rows = await request.get(`${FAKE_API}/v1/items/11111111-1111-4111-8111-111111111111/highlights`, { headers: { cookie: 'tdt_session=x' } });
	const saved = (await rows.json()).items.find((row: { note: string }) => row.note === 'Do not lose this separate thought.');
	expect(saved.block_index).toBe(3);
	expect(saved.quote).toBe('The third text block keeps its index.');
	await expect(page.getByLabel('Markdown note')).toContainText('My own unfinished paragraph.');
});

test('changing notes clears old kept reading before the next response arrives', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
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
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'Still my writing.' } });
	const note = await response.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title: 'Another note', body: 'Separate writing.' } });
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
	await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/town-article`, { headers: { cookie: 'tdt_session=x' } });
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
			const result = await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers: { cookie: 'tdt_session=x' } });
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
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const made = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'My own unfinished paragraph.' } });
	const note = await made.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/town-article`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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

async function openCommentNotebook(page: Page, baseURL: string | undefined, request: APIRequestContext, river = false) {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Comment desk', body: 'My writing stays here.' } });
	const note = await response.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/town-article`, { headers });
	const marked = await request.post(`${FAKE_API}/v1/highlights`, { headers, data: { item_version_id: '22222222-2222-4222-8222-222222222222', block_index: 0, start_offset: 0, end_offset: 22, quote: 'Revised saved wording.', colour: 'amber', note: 'A thought about the revision.' } });
	const comment = await marked.json();
	await request.post(`${FAKE_API}/v1/highlights`, { headers, data: { item_version_id: '22222222-2222-4222-8222-222222222222', block_index: 0, start_offset: 0, end_offset: 7, quote: 'Revised', colour: 'sage', note: null } });
	if (river) {
		await request.put(`${FAKE_API}/v1/notes/${note.id}/sources/river-article`, { headers });
		await request.post(`${FAKE_API}/v1/highlights`, { headers, data: { item_version_id: '33333333-3333-4333-8333-333333333333', block_index: 0, start_offset: 0, end_offset: 23, quote: 'The river path is open.', colour: 'sage', note: 'A second source thought.' } });
	}
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	if (!await page.getByRole('region', { name: 'Reference margin', exact: true }).isVisible()) await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	return { note, comment, headers };
}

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

for (const width of [390, 900, 1440]) {
	test(`the settings gear is centered inside its square control at ${width}px`, async ({ page, baseURL }, testInfo) => {
		await page.setViewportSize({ width, height: 900 });
		await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', body: 'Compare with [[Walking makes room for thought]].' }
	});
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Walking makes room for thought' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);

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
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', body: 'Compare with [[Walking makes room for thought]].' }
	});
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room for thought' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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

test('anchored production reader preserves annotation creation and removal semantics', async ({ page, baseURL }, testInfo) => {
	await openReader(page, baseURL);
	await page.locator('.placed-sheet .story-headline').first().click();
	const article = page.locator('.article-surface');
	await expect(article.locator('mark[data-mark-id="mark-1"]')).toBeVisible();
	await expect(article.locator('.inline-notes [data-comment-id="mark-1"]')).toBeVisible();
	await page.screenshot({ path: testInfo.outputPath('anchored-desktop.png') });
	await page.setViewportSize({ width: 676, height: 800 });
	await expect(article.locator('.below-comments')).toBeVisible();
	const mark = article.locator('mark[data-mark-id="mark-1"]');
	expect(await mark.evaluate(element => {
		const range = document.createRange(); range.selectNodeContents(element);
		const selection = window.getSelection()!; selection.removeAllRanges(); selection.addRange(range);
		return selection.toString().length > 0;
	})).toBe(true);
	await article.locator('[data-block-index="0"]').focus();
	await page.keyboard.press('n');
	const composer = article.locator('.below-comments .composer');
	await expect(composer).toBeVisible();
	expect(await composer.evaluate(element => getComputedStyle(element).borderRadius)).toBe('12px');
	expect(await composer.evaluate(element => getComputedStyle(element).boxShadow)).not.toBe('none');
	await article.getByRole('textbox', { name: 'Add comment' }).fill('Synthetic new comment');
	await article.evaluate(element => { element.scrollTop = Math.floor(element.scrollHeight / 3); });
	const scrollBeforeSave = await article.evaluate(element => element.scrollTop);
	const created = page.waitForResponse(response => response.request().method() === 'POST' && response.url().includes('/api/highlights/'));
	await article.getByRole('button', { name: 'Save comment' }).evaluate(button => (button as HTMLButtonElement).click());
	const response = await created;
	expect(response.request().postDataJSON().colour).toBe('amber');
	const card = article.locator('[data-comment-id]').filter({ hasText: 'Synthetic new comment' });
	await expect(card).toBeVisible();
	await expect.poll(() => article.evaluate(element => element.scrollTop)).toBe(scrollBeforeSave);
	const deleted = page.waitForResponse(result => result.request().method() === 'DELETE' && result.url().includes('/api/highlights/'));
	await card.getByRole('button', { name: 'Remove highlight and comment' }).click();
	await deleted;
	await expect(card).toHaveCount(0);
	await expect(article.getByRole('button', { name: 'Undo' })).toHaveCount(0);
	await page.setViewportSize({ width: 390, height: 844 });
	await expect(article.locator('.below-comments [data-comment-id="mark-1"]')).toBeVisible();
	await expect(article.getByRole('button', { name: 'Open comment' })).toBeVisible();
	await article.locator('.below-comments').scrollIntoViewIfNeeded();
	await page.screenshot({ path: testInfo.outputPath('anchored-narrow.png') });
});

test('reading suggestion can be dismissed without attaching', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const note = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Optional context', body: '' } })).json();
	await openReader(page, baseURL);
	await page.locator('.placed-sheet .story-headline').first().click();
	await page.locator('.article-bar').getByRole('link', { name: 'Notebook' }).click();
	await page.getByRole('button', { name: 'Dismiss article suggestion' }).click();
	await expect(page.getByRole('complementary', { name: 'From your reading' })).toHaveCount(0);
	const kept = await (await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers })).json();
	expect(kept.sources).toEqual([]);
});

test('reading context is explicit, preserves exact-version comments and returns to the article', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const note = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Context desk', body: 'Writing stays.' } })).json();
	await openReader(page, baseURL);
	await page.locator('.placed-sheet .story-headline').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect(page.locator('.article-surface mark[data-mark-id="mark-1"]')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Open comment' })).toBeVisible();
	await page.locator('.article-bar').getByRole('link', { name: 'Notebook' }).click();
	await expect(page.getByRole('complementary', { name: 'From your reading' })).toBeVisible();
	let kept = await (await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers })).json();
	expect(kept.sources).toEqual([]);
	await page.getByRole('complementary', { name: 'From your reading' }).getByRole('button', { name: 'Attach' }).click();
	await expect(page.getByRole('complementary', { name: 'From your reading' })).toHaveCount(0);
	await page.getByRole('tab', { name: 'Comments', exact: true }).click();
	const readingComments = page.getByRole('region', { name: /reading version/ });
	await expect(readingComments).toContainText('A saved comment.');
	await readingComments.getByRole('button', { name: 'Pin for this note' }).first().click();
	const pinned = page.getByTestId('kept-capture').first();
	await expect(pinned).toContainText('A saved comment.');
	const selected = await pinned.locator('.capture-note').evaluate(element => {
		const selection = window.getSelection()!; const range = document.createRange();
		range.selectNodeContents(element); selection.removeAllRanges(); selection.addRange(range);
		return selection.toString();
	});
	expect(selected).toContain('A saved comment.');
	await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
	await page.keyboard.press(process.platform === 'darwin' ? 'Meta+c' : 'Control+c');
	await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toContain('A saved comment.');
	await pinned.getByRole('button', { name: /Read passage/ }).focus();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('region', { name: 'Article reader' }).locator('[data-mark-id="mark-1"]')).toBeVisible();
	kept = await (await request.get(`${FAKE_API}/v1/notes/${note.id}/kept`, { headers })).json();
	expect(kept.marks).toHaveLength(1);
	await page.getByRole('link', { name: 'Return to article' }).click();
	await expect(page.locator('.article-surface')).toBeVisible();
});

test('the reader keeps the article into a note, which lists it until let go', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Reading desk', body: 'Desk writing stays here.' } });
	// The sample lead names the stand-in API's town article, so the attach
	// round trip resolves against the same source the notebook journeys use.
	await openReader(page, baseURL);
	await page.locator('.placed-sheet .story-headline').first().click();
	await expect(page.locator('.article-bar')).toBeVisible();
	await page.getByRole('button', { name: 'Keep article in a note', exact: true }).click();
	const picker = page.getByRole('dialog', { name: 'Keep in a note' });
	await picker.getByRole('button', { name: 'Reading desk' }).click();
	await expect(picker).toBeHidden();
	// The notebook lists the source and its comments; letting go detaches it.
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Reading desk' }).click();
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	const attached = page.getByRole('region', { name: 'Attached articles' });
	await expect(attached).toContainText('Town approves Main Street bike corridor after two-year debate');
	await page.getByRole('tab', { name: 'Comments', exact: true }).click();
	await expect(page.getByRole('region', { name: 'Comments from Town approves Main Street bike corridor after two-year debate' })).toBeVisible();
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await attached.getByRole('button', { name: /^Detach/ }).click();
	await expect(attached).toHaveCount(0);
});

test('the library sorts, and a right-click offers the note\'s actions', async ({ page, baseURL, request }) => {
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	for (const title of ['Alpha walk', 'Zeta zone', 'Midnote']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title, body: `${title} body.` } });
		await new Promise((resolve) => setTimeout(resolve, 5)); // Distinct timestamps, so "Newest" can tell.
	}
	// Tag the newest note; the patch also makes it newest-edited.
	const list = await (await request.get(`${FAKE_API}/v1/notes`, { headers })).json();
	const midnote = list.items.find((row: { title: string }) => row.title === 'Midnote');
	await request.patch(`${FAKE_API}/v1/notes/${midnote.id}`, { headers, data: { properties: [{ id: 'p1', name: 'tags', type: 'list', value: 'mid' }] } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
	const headers = { cookie: 'tdt_session=x', 'content-type': 'application/json' };
	const created = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Tagged note', body: 'A body.' } })).json();
	await request.patch(`${FAKE_API}/v1/notes/${created.id}`, {
		headers,
		data: { properties: [{ id: 'p1', name: 'tags', type: 'list', value: 'mid' }, { id: 'p2', name: 'mood', type: 'text', value: 'quiet' }] }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
		headers: { cookie: 'tdt_session=x' },
		data: { title: 'Reading list', properties: [{ id: 't1', name: 'tags', type: 'list', value: 'reading list' }] }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const search = page.getByLabel('Search all notes');
	await search.fill('#');
	await page.getByRole('group', { name: 'Matching tags' }).getByRole('button', { name: '#reading list', exact: true }).click();
	await expect(search).toHaveValue('tag:"reading list" ');
	await expect(page.getByRole('button', { name: 'Open Reading list', exact: true })).toBeVisible();
});

test('a library with more than fifty notes keeps every note reachable', async ({ page, baseURL, request }) => {
	for (let index = 0; index < 51; index += 1) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title: `Note ${String(index).padStart(2, '0')}` } });
	}
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
	await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title: 'Keyboard note' } });
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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

async function arrangementTabs(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	for (const title of ['First tab', 'Second tab', 'Third tab']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title, body: `${title} writing.` } });
		await new Promise((resolve) => setTimeout(resolve, 5));
	}
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open First tab', exact: true }).click();
	await page.getByRole('button', { name: 'Open Second tab', exact: true }).click();
	return page.getByRole('tablist', { name: 'Open notes' });
}

test('the tab strip creates an untitled note', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await tabs.getByRole('button', { name: 'New note', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Untitled note');
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Untitled note');
});

test('arrangement drag moves an inactive tab without switching writing', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	const editor = page.getByLabel('Markdown note');
	await editor.evaluate((element) => { (window as any).__arrangementEditor = element; (window as any).__arrangementActivations = []; new MutationObserver(() => { const selected = document.querySelector('.note-tabs [aria-selected="true"]'); (window as any).__arrangementActivations.push(selected?.textContent); }).observe(document.querySelector('.note-tabs')!, { attributes: true, attributeFilter: ['aria-selected'], subtree: true }); });
	const writes: string[] = [];
	page.on('request', (req) => { if (['POST', 'PATCH', 'PUT', 'DELETE'].includes(req.method()) && req.url().includes('/api/')) writes.push(req.url()); });
	await tabs.getByRole('tab', { name: 'Third tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Second tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await expect(editor).toHaveText('Second tab writing.');
	expect(await editor.evaluate((element) => element === (window as any).__arrangementEditor)).toBe(true);
	expect(await page.evaluate(() => (window as any).__arrangementActivations)).toEqual([]);
	expect(writes).toEqual([]);
});

test('arrangement keyboard moves a focused tab without switching writing', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const focused = tabs.getByRole('tab', { name: 'Second tab', exact: true });
	await focused.focus();
	await focused.press('Alt+Shift+ArrowLeft');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab', 'First tab']);
	await expect(focused).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await expect(page.getByRole('status').filter({ hasText: 'Second tab moved to position 2 of 3' })).toHaveCount(1);
	await focused.press('Alt+Shift+ArrowLeft');
	await focused.press('Alt+Shift+ArrowLeft');
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab', 'First tab']);
	await tabs.getByRole('button', { name: 'Close Third tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'First tab']);
	await page.getByRole('group', { name: 'Writing controls' }).getByLabel('Note actions').click();
		await page.getByRole('button', { name: 'Delete note', exact: true }).click();
	await expect(tabs.getByRole('tab', { name: 'Second tab', exact: true })).toHaveCount(0);
});

test('arrangement cancel restores the original order during a real drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const source = await tabs.getByRole('tab', { name: 'Third tab', exact: true }).boundingBox();
	const target = await tabs.getByRole('tab', { name: 'Second tab', exact: true }).boundingBox();
	await page.mouse.move(source!.x + source!.width / 2, source!.y + source!.height / 2);
	await page.mouse.down();
	await page.mouse.move(target!.x + target!.width / 2, target!.y + target!.height / 2, { steps: 10 });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await page.keyboard.press('Escape');
	await page.mouse.up();
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
});

test('arrangement cancel reconciles a tab closed during a drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const source = tabs.getByRole('tab', { name: 'Third tab', exact: true }).locator('..');
	const target = tabs.getByRole('tab', { name: 'Second tab', exact: true }).locator('..');
	const payload = await page.evaluateHandle(() => new DataTransfer());
	await source.dispatchEvent('dragstart', { dataTransfer: payload });
	await target.dispatchEvent('dragover', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await tabs.getByRole('button', { name: 'Close First tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab']);
	await source.dispatchEvent('dragend', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
});

test('arrangement active drag keeps editor identity and undo', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' Added');
	await expect(editor).toHaveText('Second tab writing. Added');
	await page.keyboard.press('Shift+ArrowLeft');
	await page.keyboard.press('Shift+ArrowLeft');
	await editor.evaluate((element) => { const selection = window.getSelection()!; (window as any).__activeArrangementEditor = element; (window as any).__arrangementSelection = { anchor: selection.anchorOffset, focus: selection.focusOffset, text: selection.toString() }; });
	await tabs.getByRole('tab', { name: 'Second tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Third tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['Second tab', 'Third tab', 'First tab']);
	expect(await editor.evaluate((element) => element === (window as any).__activeArrangementEditor)).toBe(true);
	await expect(page.getByLabel('Note title')).toHaveValue('Second tab');
	await editor.focus();
	expect(await editor.evaluate(() => { const selection = window.getSelection()!; return { anchor: selection.anchorOffset, focus: selection.focusOffset, text: selection.toString() }; })).toEqual(await page.evaluate(() => (window as any).__arrangementSelection));
	await page.keyboard.press('ControlOrMeta+z');
	await expect(editor).toHaveText('Second tab writing.');
	await page.getByRole('button', { name: 'Back', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('First tab');
});

test('arrangement QA outside drop restores state and permits a subsequent drag', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const editor = page.getByLabel('Markdown note');
	await editor.evaluate(element => { (window as any).__qaEditor = element; });
	const source = (await tabs.getByRole('tab', { name: 'Third tab', exact: true }).boundingBox())!;
	const target = (await tabs.getByRole('tab', { name: 'Second tab', exact: true }).boundingBox())!;
	await page.mouse.move(source.x + source.width / 2, source.y + source.height / 2);
	await page.mouse.down();
	await page.mouse.move(target.x + target.width / 2, target.y + target.height / 2, { steps: 10 });
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
	await page.mouse.move(10, 10, { steps: 10 });
	await page.mouse.up();
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
	await expect(editor).toHaveText('Second tab writing.');
	expect(await editor.evaluate(element => element === (window as any).__qaEditor)).toBe(true);
	await tabs.getByRole('tab', { name: 'Third tab', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Second tab', exact: true }));
	await expect(tabs.getByRole('tab')).toHaveText(['First tab', 'Second tab', 'Third tab']);
});

test('arrangement QA rejects synthetic external payload', async ({ page, baseURL, request }) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	const payload = await page.evaluateHandle(() => { const data = new DataTransfer(); data.setData('text/plain', 'Third tab'); return data; });
	const target = tabs.getByRole('tab', { name: 'Second tab', exact: true });
	await target.dispatchEvent('dragenter', { dataTransfer: payload });
	await target.dispatchEvent('dragover', { dataTransfer: payload });
	await target.dispatchEvent('drop', { dataTransfer: payload });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Second tab');
	await expect(page.getByLabel('Markdown note')).toHaveText('Second tab writing.');
});

test('arrangement QA keeps an unfinished source comment in its writing note', async ({ page, baseURL, request }) => {
	await openReferenceNotebook(page, baseURL, request);
	await page.getByRole('button', { name: 'Open Field note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Third note', exact: true }).click();
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	await tabs.getByRole('tab', { name: 'Working note', exact: true }).click();
	await page.getByRole('button', { name: /^Read passage from Town/ }).click();
	const source = page.getByRole('region', { name: 'Article reader' });
	await source.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	const comment = source.getByLabel('Comment', { exact: true });
	await comment.fill('Unfinished thought for this note.');
	await tabs.getByRole('tab', { name: 'Field note', exact: true }).dragTo(tabs.getByRole('tab', { name: 'Third note', exact: true }));
	await expect(tabs.getByRole('tab', { selected: true })).toHaveText('Working note');
	await expect(source).toContainText('Original saved wording.');
	await expect(comment).toHaveValue('Unfinished thought for this note.');
	await expect(page.getByLabel('Markdown note')).toContainText('Working note writing stays here.');
});

test('arrangement QA geometry after arranging', async ({ page, baseURL, request }, testInfo) => {
	const tabs = await arrangementTabs(page, baseURL, request);
	await page.getByLabel('Note title').fill('A deliberately long title for the arranged notebook tab that must be truncated');
	await page.getByLabel('Note title').press('Enter');
	const longTitle = tabs.getByRole('tab', { name: /^A deliberately long title/ });
	for (const width of [1440, 390]) {
		await page.setViewportSize({ width, height: 844 });
		if (width === 390) {
			const closeMargin = page.getByRole('button', { name: 'Close reference margin', exact: true });
			if (await closeMargin.isVisible()) await closeMargin.click();
			const closeLibrary = page.getByRole('button', { name: 'Collapse notes library', exact: true });
			if (await closeLibrary.isVisible()) await closeLibrary.click();
		}
		await expect(page.locator('.writing-panel')).not.toHaveAttribute('inert', '');
		await longTitle.scrollIntoViewIfNeeded();
		await longTitle.click();
		await expect(longTitle).toBeFocused();
		await longTitle.press(width === 1440 ? 'Alt+Shift+ArrowLeft' : 'Alt+Shift+ArrowRight');
		await expect(longTitle).toBeFocused();
		await expect(tabs.getByRole('tab')).toHaveText(width === 1440
			? ['Third tab', 'A deliberately long title for the arranged notebook tab that must be truncated', 'First tab']
			: ['Third tab', 'First tab', 'A deliberately long title for the arranged notebook tab that must be truncated']);
		await longTitle.scrollIntoViewIfNeeded();
		const close = tabs.getByRole('button', { name: /^Close A deliberately long title/ });
		await close.scrollIntoViewIfNeeded();
		await expect(close).toBeVisible();
		await close.click({ trial: true });
		await expect(page.locator('.writing-footer [role="status"]')).toHaveText('Saved');
		const metrics = await tabs.evaluate(element => {
			const title = Array.from(element.querySelectorAll('[role="tab"]')).find(el => el.textContent?.startsWith('A deliberately long title'))!;
			const rect = element.getBoundingClientRect();
			const label = title.querySelector('span')!;
			const style = getComputedStyle(label);
			const close = title.parentElement!.querySelector('button[aria-label^="Close"]')!;
			return { viewport: innerWidth, document: document.documentElement.scrollWidth, strip: { width: rect.width, scrollWidth: element.scrollWidth }, title: { width: label.clientWidth, scrollWidth: label.scrollWidth, overflow: style.overflow, textOverflow: style.textOverflow }, close: { width: close.getBoundingClientRect().width, height: close.getBoundingClientRect().height } };
		});
		console.log(`arrangement geometry ${testInfo.project.name || 'browser'} ${JSON.stringify(metrics)}`);
		expect(metrics.document).toBeLessThanOrEqual(width);
		expect(metrics.title.textOverflow).toBe('ellipsis');
		expect(metrics.title.scrollWidth).toBeGreaterThan(metrics.title.width);
		expect(metrics.close.width).toBeGreaterThan(0);
		expect(metrics.close.height).toBeGreaterThan(0);
		await page.screenshot({ path: `../harness-local/scratch/notebook-tabs/terra-visible-${testInfo.project.name || 'browser'}-${width}.png` });
	}
});

test('note tabs keep their order and support keyboard movement and adjacent close', async ({ page, baseURL, request }) => {
	for (const title of ['First tab', 'Second tab', 'Third tab']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title, body: `${title} writing.` } });
		await new Promise((resolve) => setTimeout(resolve, 5)); // Distinct creation times establish the initial tab.
	}
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open First tab', exact: true }).click();
	await page.getByRole('button', { name: 'Open Second tab', exact: true }).click();
	const tabs = page.getByRole('tablist', { name: 'Open notes' });
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await tabs.getByRole('tab', { name: 'Second tab', exact: true }).focus();
	await page.keyboard.press('ArrowLeft');
	await expect(tabs.getByRole('tab', { name: 'First tab', exact: true })).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('First tab');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'First tab', 'Second tab']);
	await page.keyboard.press('Home');
	await expect(tabs.getByRole('tab', { name: 'Third tab', exact: true })).toBeFocused();
	await page.keyboard.press('End');
	await expect(tabs.getByRole('tab', { name: 'Second tab', exact: true })).toBeFocused();
	await page.keyboard.press('ArrowLeft');
	await tabs.getByRole('button', { name: 'Close First tab tab', exact: true }).click();
	await expect(tabs.getByRole('tab', { name: 'Third tab', exact: true })).toBeFocused();
	await expect(page.getByLabel('Note title')).toHaveValue('Third tab');
	await expect(tabs.getByRole('tab')).toHaveText(['Third tab', 'Second tab']);
	await tabs.getByRole('button', { name: 'Close Second tab tab', exact: true }).click();
	await expect(tabs.getByRole('button', { name: 'Close Third tab tab', exact: true })).toBeDisabled();
	await expect(page.locator('.library-row')).toHaveCount(3); // Closing is not deleting.
});

test('switching and creating notes clears the previous link fragment and read mode', async ({ page, baseURL, request }) => {
	for (const [title, body] of [['Fragment owner', 'Owner writing.'], ['Unchanged target', 'Target writing stays exactly here.']]) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title, body } });
	}
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open Fragment owner', exact: true }).click();
	const editor = page.getByLabel('Markdown note');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type(' [[Unc');
	await expect(page.getByLabel('Link a note')).toBeVisible();
	await page.getByRole('button', { name: 'Open Unchanged target', exact: true }).click();
	await expect(page.getByLabel('Link a note')).toHaveCount(0);
	await expect(editor).toHaveText('Target writing stays exactly here.');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await page.getByRole('button', { name: 'Open Fragment owner', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Fragment owner');
	await expect(editor).toContainText('Owner writing. [[Unc');
	await editor.click();
	await page.keyboard.press('ControlOrMeta+End');
	await page.keyboard.type('h');
	await expect(page.getByLabel('Link a note')).toBeVisible();
	await page.getByRole('navigation', { name: 'Note library' }).getByRole('button', { name: 'New note', exact: true }).click();
	await expect(page.getByLabel('Note title')).toHaveValue('Untitled note');
	await expect(page.getByLabel('Link a note')).toHaveCount(0);
});

test.describe('touch library actions', () => {
	test.use({ hasTouch: true, viewport: { width: 390, height: 844 } });
	test('note actions and sorting have touch-sized controls', async ({ page, baseURL, request }, testInfo) => {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: 'tdt_session=x' }, data: { title: 'Touch note' } });
		await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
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
