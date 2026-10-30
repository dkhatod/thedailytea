import { afterEach, describe, expect, it, vi } from 'vitest';

import { NotebookStore } from './store.svelte';

/** Answer `/api/notes` and `/api/notes/{id}` with canned shapes. */
function stubFetch(handler: (url: string, init?: RequestInit) => Response | Promise<Response>) {
	const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) =>
		Promise.resolve(handler(String(input), init))
	);
	vi.stubGlobal('fetch', fetchMock);
	return fetchMock;
}

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

afterEach(() => {
	vi.unstubAllGlobals();
});

describe('NotebookStore', () => {
	it('hydrates the notebook from the server', async () => {
		stubFetch((url) => {
			if (url === '/api/notes') {
				return json({
					items: [
						{
							id: 'n1',
							title: 'A stopping point',
							body: 'An ending gives an experience a shape.',
							properties: []
						}
					]
				});
			}
			return json({}, 404);
		});
		const store = new NotebookStore();

		await store.load();

		expect(store.notes).toHaveLength(1);
		expect(store.notes[0]).toMatchObject({ key: 'n1', id: 'n1', pending: false, error: null });
		expect(store.unreachable).toBe(false);
		expect(store.unsaved).toBe(0);
	});

	it('keeps the page usable when the server does not answer', async () => {
		stubFetch(() => json({ detail: 'nope' }, 500));
		const store = new NotebookStore();

		await store.load();

		// No throw, no empty-page pretence: the surface can say it is not connected.
		expect(store.unreachable).toBe(true);
		expect(store.notes).toEqual([]);
		expect(store.loading).toBe(false);
	});

	it('shows a new note at once and adopts the id the server returns', async () => {
		const fetchMock = stubFetch((url, init) => {
			if (url === '/api/notes' && init?.method === 'POST') {
				return json({ id: 'server-1', title: 'Untitled note', body: '', properties: [] }, 201);
			}
			return json({ detail: 'unexpected' }, 404);
		});
		const store = new NotebookStore();

		const draft = store.create('Untitled note');

		// Local truth first: the note exists before the request does.
		expect(store.notes[0].key).toBe(draft.key);
		expect(store.notes[0].pending).toBe(true);
		expect(store.unsaved).toBe(1);

		await store.save();

		expect(fetchMock).toHaveBeenCalledWith('/api/notes', expect.objectContaining({ method: 'POST' }));
		expect(store.notes[0].id).toBe('server-1');
		expect(store.notes[0].pending).toBe(false);
		expect(store.unsaved).toBe(0);
	});

	it('retains a failed body edit and saves it when a later edit retries', async () => {
		let attempts = 0;
		let savedBody = '';
		stubFetch((_url, init) => {
			attempts += 1;
			if (attempts === 1) return json({ code: 'unavailable' }, 503);
			savedBody = (JSON.parse(String(init?.body)) as { body: string }).body;
			return json({ id: 'n1' });
		});
		const store = new NotebookStore();
		store.adopt([{ id: 'n1', title: 'Draft', body: '', properties: [] }], false);
		store.edit('n1', { body: 'First words' });
		await store.save();
		expect(store.notes[0]).toMatchObject({ body: 'First words', pending: true });
		expect(store.notes[0].error).toContain('Your words are still here');
		store.edit('n1', { body: 'First words, continued' });
		await store.save();
		expect(savedBody).toBe('First words, continued');
		expect(store.notes[0]).toMatchObject({ pending: false, error: null });
	});

	it('marks a note as not saved when the server refuses it, and keeps the words', async () => {
		stubFetch((url, init) => {
			if (url === '/api/notes' && init?.method === 'POST') return json({ code: 'title_taken' }, 409);
			return json({ items: [] });
		});
		const store = new NotebookStore();

		store.create('Walking');
		await store.save();

		expect(store.notes[0].title).toBe('Walking');
		expect(store.notes[0].error).toContain('Your words are still here');
		expect(store.notes[0].pending).toBe(true);
	});
});

describe('NotebookStore.adopt', () => {
	it('renders the list the server already loaded, without a request', async () => {
		const fetchMock = stubFetch(() => json({ items: [] }));
		const store = new NotebookStore();

		store.adopt(
			[{ id: 'n1', title: 'A stopping point', body: 'Body.', properties: [] }],
			false
		);

		// No fetch: the point of a server load is that the first paint is the real
		// notebook.
		expect(fetchMock).not.toHaveBeenCalled();
		expect(store.notes[0]).toMatchObject({ key: 'n1', id: 'n1', pending: false });
		expect(store.unreachable).toBe(false);
	});

	it('says the API did not answer, and still shows what it has', () => {
		stubFetch(() => json({ items: [] }));
		const store = new NotebookStore();

		store.adopt([], true);

		expect(store.unreachable).toBe(true);
		expect(store.notes).toEqual([]);
	});
});
