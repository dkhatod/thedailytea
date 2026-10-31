import { expect, test } from '@playwright/test';
import { FAKE_API, openReader, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('typing [[ offers the reader their own notes', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Attention needs an ending' } });
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room for thought' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const owner = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Link owner', body: 'Before  after.' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const owner = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Persisted owner', body: 'Owner: ' } })).json();
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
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
