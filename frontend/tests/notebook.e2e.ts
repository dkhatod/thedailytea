import { expect, test, type Page } from '@playwright/test';

// The sample paper the reader suite opens (`frontend/src/lib/server/fixtures.ts`,
// `PLACED`); it answers from the stand-in API in `tests/fake-api.mjs`.
const EDITION = '/papers/placed/editions/45';

async function openReader(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

test('a note written in the notebook is saved, and a kept mark is released', async ({
	page,
	baseURL
}) => {
	// The notebook, held in memory here, so the keep the page writes and the kept
	// material the notebook later reads can never disagree. The backend is not
	// running, so every `/api/notes/**` answer comes from this store.
	const notes = new Map<string, { id: string; title: string; body: string; properties: object[] }>();
	// What this note keeps lives here too. A release that only *reported* a
	// request would prove nothing about the page, so the mock forgets the mark and
	// the assertion below watches the quote leave the screen.
	const keptMarks = new Set(['mark-1']);
	const QUOTES: Record<string, string> = { 'mark-1': 'The Town Council voted 5–2' };

	await page.route('**/api/notes**', async (route) => {
		const request = route.request();
		const url = new URL(request.url());
		const rest = url.pathname.slice('/api/notes'.length);
		const json = (body: unknown, status = 200) =>
			route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });

		if (rest === '' && request.method() === 'GET') return json({ items: [...notes.values()] });

		if (rest === '' && request.method() === 'POST') {
			const input = (await request.postDataJSON()) as { title?: string; body?: string };
			const note = {
				id: `note-${notes.size + 1}`,
				title: input.title ?? '',
				body: input.body ?? '',
				properties: []
			};
			notes.set(note.id, note);
			return json(note);
		}

		const one = rest.match(/^\/([^/]+)$/);
		if (one && request.method() === 'PATCH') {
			const found = notes.get(one[1]);
			if (!found) return json({ code: 'not_found' }, 404);
			const patch = (await request.postDataJSON()) as { title?: string; body?: string };
			const stored = { ...found, ...patch };
			notes.set(stored.id, stored);
			return json(stored);
		}

		const kept = rest.match(/^\/([^/]+)\/kept$/);
		if (kept && request.method() === 'GET') {
			return json({
				marks: [...keptMarks].map((highlightId) => ({
					highlight_id: highlightId,
					item_version_id: 'version-1',
					block_index: 0,
					quote: QUOTES[highlightId] ?? 'A kept passage',
					colour: 'amber',
					item_title: 'Town approves Main Street bike corridor after two-year debate',
					item_url: 'https://example.com/front/0'
				})),
				sources: []
			});
		}

		if (kept && (request.method() === 'PUT' || request.method() === 'DELETE')) {
			const mark = url.searchParams.get('mark');
			if (mark) {
				if (request.method() === 'PUT') keptMarks.add(mark);
				else keptMarks.delete(mark);
			}
			return route.fulfill({ status: 204, body: '' });
		}

		return json({ code: 'not_found' }, 404);
	});

	await openReader(page, baseURL);

	// The reader bar's icon link carries the hidden text "Notebook" (ReaderBar),
	// so the test walks the road a reader walks instead of typing the URL.
	const notebook = page.getByRole('link', { name: 'Notebook' });
	await expect(notebook).toBeVisible();

	await notebook.click();
	await expect(page).toHaveURL(/\/notes$/);
	await expect(page.getByRole('heading', { name: 'Notebook' })).toBeVisible();
	await expect(page.locator('.empty')).toHaveText('No notes yet.');

	await page.getByRole('button', { name: 'New note' }).click();
	await page.getByLabel('Note body').fill('Parking moves behind the library in January.');
	await expect(page.getByLabel('Note title')).toHaveValue('Untitled note');
	await page.getByLabel('Note title').fill('Main Street parking');

	// The notebook saves on a pause in typing, so wait for the unsaved count to
	// clear rather than sleeping: that badge is the queue's own report.
	await expect(page.locator('.status.unsaved')).toHaveCount(0);

	// A fresh visit reads only what the server holds, so the reload proves the
	// note was saved rather than merely still on screen.
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Main Street parking' })).toBeVisible();
	await expect(page.getByLabel('Note body')).toHaveValue(
		'Parking moves behind the library in January.'
	);

	const keptSection = page.getByRole('region', { name: 'Kept from the reading' });
	await expect(keptSection.locator('blockquote').first()).toContainText('The Town Council voted');

	// Releasing is the write this half of the journey promises to prove, and the
	// page re-reads what the note keeps afterwards, so the quote must go.
	await keptSection.getByRole('button', { name: 'Let go' }).first().click();
	await expect(keptSection.locator('blockquote')).toHaveCount(0);
	await expect(keptSection).toHaveCount(0);
});
