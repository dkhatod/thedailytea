import { expect, test } from '@playwright/test';
import { EDITION, FAKE_API, openReader, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('a note written in the notebook survives a reload @smoke', async ({ page, baseURL, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);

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
		headers: { cookie: `tdt_session=${session()}` }
	});
	expect((await stored.json()).body).toBe('Parking moves behind the library in January.');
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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Friction' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);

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
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	await request.post(`${FAKE_API}/v1/notes`, {
		headers,
		data: { title: 'Attention needs an ending', tags: ['attention'] }
	});
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Walking makes room' } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);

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
