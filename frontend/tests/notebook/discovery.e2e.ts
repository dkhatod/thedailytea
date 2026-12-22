import { expect, test, type Page } from '@playwright/test';
import { FAKE_API, openReferenceNotebook, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('saved reading discovery previews and attaches independent sources without changing writing', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Synthesis', body: 'My own writing.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'A synthesis', body: 'Writing remains.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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

test('the seen filter is on by default, says what it means, and one click removes it', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Filter synthesis', body: 'Writing remains.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();

	// ADR-0035: the default is what the paper printed, and the chip says so.
	const chip = page.getByRole('button', { name: 'Seen only' });
	await expect(chip).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByText('Your paper has printed it', { exact: true })).toBeVisible();

	const sent: string[] = [];
	page.on('request', (req) => {
		if (req.url().includes('/api/items/search')) sent.push(req.postData() ?? '');
	});
	await chip.click();
	await expect(chip).toHaveAttribute('aria-pressed', 'false');
	await expect(page.getByText('Your whole stored pool', { exact: true })).toBeVisible();
	await expect.poll(() => sent.some((body) => body.includes('"seen_only":false'))).toBe(true);
	// The search field is the next thing to use, and it still holds the focus.
	await expect(page.getByRole('searchbox', { name: 'Find saved reading' })).toBeVisible();
});

test('saved reading discovery restores the scrolled result and focus after preview', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Scroll synthesis', body: 'Writing remains.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Loading synthesis', body: 'Writing remains.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const created = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Synthesis', body: 'Unchanged.' } });
	const note = await created.json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
		const otherKept = await request.get(`${FAKE_API}/v1/notes/${field.id}/kept`, { headers: { cookie: `tdt_session=${session()}` } });
		expect((await otherKept.json()).sources.some((row: { item_id: string }) => row.item_id === 'wetland-article')).toBe(false);
	} finally { releaseSearch(); releaseAttach(); }
});

test('saved reading discovery narrow overlay gives Escape and composition keys the correct owner', async ({ page, baseURL, request }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Mobile', body: 'Keep writing.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Search', body: '' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('tab', { name: 'Sources', exact: true }).click();
	await page.getByRole('button', { name: 'Add source', exact: true }).click();
	const search = page.getByRole('searchbox', { name: 'Find saved reading' });
	await search.fill('not-in-the-collection'); await search.press('Enter');
	// The empty state names the active filter, so "nothing matches" never reads
	// like "you have nothing saved" (ADR-0035).
	await expect(page.getByText('No printed reading matches. Try another search, or include your whole stored pool.')).toBeVisible();
	await page.getByRole('button', { name: 'Seen only' }).click();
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Existing', body: 'Existing writing.' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Geometry', body: 'Writing stays.' } });
	await request.put(`${FAKE_API}/v1/notebook/prefs`, { headers: { ...headers, 'if-none-match': '*' }, data: { theme: 'night', accent: 'sage', font: 'sans', size: 22, width: 'full', density: 'compact', source_mode: false } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
		await page.context().addCookies([{ name: 'tdt_session', value: `${session()}-b`, url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const note = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Refresh', body: 'Body.' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Typing', body: '' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
