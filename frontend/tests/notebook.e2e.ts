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

test('a passage kept from the reader is waiting in the notebook', async ({ page, baseURL }) => {
	const QUOTE = 'The Town Council voted 5–2';
	const notes = new Map<string, { id: string; title: string; body: string; properties: object[] }>();
	const kept = new Set<string>();

	// Notes and what they keep, held here: the picker writes to this store and the
	// notebook reads the same one, so the two halves of the journey cannot disagree.
	await page.route('**/api/notes**', async (route) => {
		const request = route.request();
		const url = new URL(request.url());
		const rest = url.pathname.slice('/api/notes'.length);
		const json = (body: unknown, status = 200) =>
			route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });

		if (rest === '' && request.method() === 'GET') return json({ items: [...notes.values()] });
		if (rest === '' && request.method() === 'POST') {
			const input = (await request.postDataJSON()) as { title?: string; body?: string };
			const note = { id: `note-${notes.size + 1}`, title: input.title ?? '', body: input.body ?? '', properties: [] };
			notes.set(note.id, note);
			return json(note);
		}

		const one = rest.match(/^\/([^/]+)$/);
		if (one && request.method() === 'PATCH') {
			const found = notes.get(one[1]);
			if (!found) return json({ code: 'not_found' }, 404);
			const stored = { ...found, ...((await request.postDataJSON()) as object) };
			notes.set(stored.id, stored);
			return json(stored);
		}

		const keptPath = rest.match(/^\/([^/]+)\/kept$/);
		if (keptPath && request.method() === 'GET') {
			return json({
				marks: [...kept].map((highlightId) => ({
					highlight_id: highlightId,
					item_version_id: '11111111-1111-4111-8111-111111111111',
					block_index: 0,
					quote: QUOTE,
					colour: 'amber',
					item_title: 'Town approves Main Street bike corridor after two-year debate',
					item_url: 'https://example.com/front/0'
				})),
				sources: []
			});
		}
		if (keptPath && (request.method() === 'PUT' || request.method() === 'DELETE')) {
			const mark = url.searchParams.get('mark');
			if (mark) {
				if (request.method() === 'PUT') kept.add(mark);
				else kept.delete(mark);
			}
			return route.fulfill({ status: 204, body: '' });
		}

		return json({ code: 'not_found' }, 404);
	});

	// One commented mark on the story the sample paper opens, so the reader's own
	// notes panel has a row to keep. The reader asks for marks only when the item
	// names its version; `PLACED` names one on its first item for this test.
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
						end_offset: QUOTE.length,
						quote: QUOTE,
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
	await expect(page.locator('.article-bar').getByRole('link', { name: 'Notebook' })).toBeVisible();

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

	// The notebook reads the same store the picker wrote to.
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await expect(page.getByRole('button', { name: 'Attention' })).toBeVisible();
	await expect(
		page.getByRole('region', { name: 'Kept from the reading' }).locator('blockquote').first()
	).toContainText(QUOTE);
});
