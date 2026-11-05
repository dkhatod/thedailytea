import { expect, type Page, type APIRequestContext } from '@playwright/test';

// The sample paper the reader suite opens (`frontend/src/lib/server/fixtures.ts`,
// `PLACED`); it answers from the stand-in API in `tests/fake-api.mjs`.
// Notes and their kept marks live in the stand-in API, so the server load that
// renders `/notes` and the browser proxies that write to it share one store. The
// journey therefore exercises the real proxies instead of mocking them.
// Notebook state lives in the stand-in API, keyed by session (`tests/fake-api.mjs`).
// Each spec file takes its own session, so files that run in parallel never
// share a store and cannot wipe one another's fixtures.
let current = 'x';

export const session = (): string => current;

export const sessionFor = (file: string): string =>
	`nb-${file.split('/').pop()!.replace(/\.e2e\.ts$/, '')}-a`;

export function useSession(token: string): void {
	current = token;
}

export const EDITION = '/papers/placed/editions/45';

export const FAKE_API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;

export function libraryPanel(page: Page) {
	return page.getByRole('navigation', { name: 'Note library' });
}

export async function collapseLibrary(page: Page): Promise<void> {
	const minus = page.getByRole('button', { name: 'Collapse notes library', exact: true });
	if (await minus.count()) await minus.click();
}

export function librarySpine(page: Page) {
	return page.getByRole('button', { name: 'Notes library', exact: true });
}

export async function openLibrary(page: Page): Promise<void> {
	if (await librarySpine(page).count()) await librarySpine(page).click();
}

export async function openReader(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: current, url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.placed-sheet').first()).toBeVisible();
}

export async function openReferenceNotebook(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	const headers = { cookie: `tdt_session=${current}`, 'content-type': 'application/json' };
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
	await page.context().addCookies([{ name: 'tdt_session', value: current, url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	// Choose the fixture explicitly: the API orders notes by last edit, not creation.
	if ((page.viewportSize()?.width ?? 1440) < 1280) await openLibrary(page);
	await page.getByRole('button', { name: 'Open Working note', exact: true }).click();
	return { working, field, third, other, headers };
}

export async function openKeptSource(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	const headers = { cookie: `tdt_session=${current}`, 'content-type': 'application/json' };
	const response = await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'My reflection', body: 'My own unfinished paragraph.' } });
	const note = await response.json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/mark-1`, { headers });
	await page.context().addCookies([{ name: 'tdt_session', value: current, url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	if (!await page.getByRole('region', { name: 'Reference margin', exact: true }).isVisible()) await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.getByRole('button', { name: 'Read passage from Town approves Main Street bike corridor after two-year debate' }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toBeVisible();
	return note;
}

export async function openCommentNotebook(page: Page, baseURL: string | undefined, request: APIRequestContext, river = false) {
	const headers = { cookie: `tdt_session=${current}`, 'content-type': 'application/json' };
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
	await page.context().addCookies([{ name: 'tdt_session', value: current, url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	if (!await page.getByRole('region', { name: 'Reference margin', exact: true }).isVisible()) await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	return { note, comment, headers };
}

export async function arrangementTabs(page: Page, baseURL: string | undefined, request: APIRequestContext) {
	for (const title of ['First tab', 'Second tab', 'Third tab']) {
		await request.post(`${FAKE_API}/v1/notes`, { headers: { cookie: `tdt_session=${current}` }, data: { title, body: `${title} writing.` } });
		await new Promise((resolve) => setTimeout(resolve, 5));
	}
	await page.context().addCookies([{ name: 'tdt_session', value: current, url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Open First tab', exact: true }).click();
	await page.getByRole('button', { name: 'Open Second tab', exact: true }).click();
	return page.getByRole('tablist', { name: 'Open notes' });
}

/** The stand-in API holds the notes, so every case starts from this file's store. */
export async function resetFakeApi(request: APIRequestContext): Promise<void> {
	await request.post(`${FAKE_API}/__reset`, { headers: { cookie: `tdt_session=${current}` } });
}
