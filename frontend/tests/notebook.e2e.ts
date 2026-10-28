import { expect, test, type Page } from '@playwright/test';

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

async function openReader(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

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

	// The reader's comments UI is the notes panel, so that is where keeping starts.
	// (The `CommentCard` with its own Keep button is the annotation study's card.)
	await page.getByRole('button', { name: /^Notes/ }).click();
	const panel = page.locator('#article-notes');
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
	await expect(kept.locator('blockquote').first()).toContainText('The Town Council voted 5–2');

	await kept.getByRole('button', { name: 'Let go' }).first().click();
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

	// ⌘K (Ctrl-K here) opens the palette; the note it opens becomes the active tab.
	await page.keyboard.press('Control+k');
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
	expect((await stored.json()).body).toContain('[[Walking makes room for thought]]');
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
		await expect(page.getByRole('link', { name: '← Paper' })).toBeVisible();

		const library = page.getByRole('button', { name: 'Notes library', exact: true });
		const margin = page.getByRole('button', { name: 'Reference margin', exact: true });
		await expect(library).toHaveAttribute('aria-pressed', String(width >= 1280));
		await expect(margin).toHaveAttribute('aria-pressed', String(width > 900));
		if (width < 1280) {
			await library.click();
			const search = page.getByPlaceholder('Search notes…');
			await search.focus();
			await page.keyboard.press('Control+k');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toBeVisible();
			await page.keyboard.press('Escape');
			await expect(page.getByRole('dialog', { name: 'Command palette' })).toHaveCount(0);
			await expect(library).toHaveAttribute('aria-pressed', 'true');
			await expect(search).toBeFocused();
		}
		await page.getByRole('button', { name: 'Open A desk that fits' }).click();
		if (width < 1280) {
			await expect(library).toHaveAttribute('aria-pressed', 'false');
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
	await page.getByRole('button', { name: 'Notes library', exact: true }).click();
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.reload({ waitUntil: 'networkidle' });
	await expect(surface).toHaveAttribute('data-font', 'sans');
	await expect(surface).toHaveAttribute('data-accent', 'sage');
	await expect(surface).toHaveAttribute('data-width', 'full');
	await expect(page.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'false');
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
	await page.getByRole('button', { name: 'Notes library', exact: true }).click();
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
		await expect(mobile.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'false');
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
	await page.getByRole('button', { name: 'Notes library', exact: true }).click();
	await page.getByRole('slider', { name: 'Resize the margin' }).press('ArrowRight');

	await page.context().addCookies([{ name: 'tdt_session', value: 'y', url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'light');
	await expect(page.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'true');
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '380');
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Sepia', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');

	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'false');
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
	await expect(page.getByRole('button', { name: 'Notes library', exact: true })).toHaveAttribute('aria-pressed', 'true');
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
