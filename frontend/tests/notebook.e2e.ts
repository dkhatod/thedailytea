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
