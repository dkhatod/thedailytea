import { afterEach, describe, expect, it, vi } from 'vitest';

import { NotebookStore } from './store.svelte';
import { DeletionOutbox } from './deletionOutbox';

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

	it('keeps a new note and its edits when a load finishes during its create', async () => {
		let finishCreate!: (response: Response) => void;
		const createResponse = new Promise<Response>((resolve) => { finishCreate = resolve; });
		const fetchMock = stubFetch((_url, init) => {
			if (init?.method === 'POST') return createResponse;
			if (init?.method === 'PATCH') return json({ id: 'n1' });
			return json({ items: [] });
		});
		const store = new NotebookStore();
		const draft = store.create('Keep me');
		store.edit(draft.key, { body: 'Unfinished words' });
		await store.load();
		expect(store.notes).toMatchObject([{ key: draft.key, body: 'Unfinished words', pending: true }]);
		finishCreate(json({ id: 'n1' }, 201));
		await store.save();
		expect(store.notes).toMatchObject([{ key: draft.key, id: 'n1', body: 'Unfinished words', pending: false }]);
		expect(fetchMock).toHaveBeenCalledWith('/api/notes/n1', expect.objectContaining({ method: 'PATCH' }));
	});
	it('keeps a newly saved note when an older load finishes afterward', async () => {
		let finishLoad!: (response: Response) => void;
		const loadResponse = new Promise<Response>((resolve) => { finishLoad = resolve; });
		stubFetch((_url, init) => {
			if (init?.method === 'POST') return json({ id: 'n1' }, 201);
			return loadResponse;
		});
		const store = new NotebookStore();
		const loading = store.load();
		store.create('Saved while loading');
		await store.save();
		finishLoad(json({ items: [] }));
		await loading;
		expect(store.notes).toMatchObject([{ id: 'n1', title: 'Saved while loading' }]);
	});
	it('does not let an older load overwrite a newer load', async () => {
		let finishFirst!: (response: Response) => void;
		const first = new Promise<Response>((resolve) => { finishFirst = resolve; });
		let reads = 0;
		stubFetch(() => {
			reads += 1;
			return reads === 1 ? first : json({ items: [] });
		});
		const store = new NotebookStore();
		const older = store.load();
		await store.load();
		finishFirst(json({ items: [{ id: 'n1', title: 'Old', body: '', properties: [] }] }));
		await older;
		expect(store.notes).toEqual([]);
	});
	it('ignores a superseded load failure and keeps loading until the latest load ends', async () => {
		let finishFirst!: (response: Response) => void;
		let finishSecond!: (response: Response) => void;
		const first = new Promise<Response>((resolve) => { finishFirst = resolve; });
		const second = new Promise<Response>((resolve) => { finishSecond = resolve; });
		let reads = 0;
		stubFetch(() => ++reads === 1 ? first : second);
		const store = new NotebookStore();
		const older = store.load();
		const newer = store.load();
		finishFirst(json({}, 500));
		await older;
		expect(store.loading).toBe(true);
		expect(store.unreachable).toBe(false);
		finishSecond(json({ items: [] }));
		await newer;
		expect(store.loading).toBe(false);
		expect(store.unreachable).toBe(false);
	});
	it('blocks deletion if durable storage is not available', () => {
		const fetchMock = stubFetch(() => json({}));
		const store = new NotebookStore();
		store.adopt([{ id: 'n1', title: 'Keep', body: '', properties: [] }], false);
		store.remove('n1');
		expect(store.notes).toHaveLength(1);
		expect(store.deletionError).toBeTruthy();
		expect(fetchMock).not.toHaveBeenCalled();
	});
	it('does not send a delete if writing the intent fails', async () => {
		const storage: Storage = {
			length: 0, clear: () => {}, key: () => null, getItem: () => null,
			setItem: () => { throw new Error('blocked'); }, removeItem: () => {}
		};
		const fetchMock = stubFetch(() => json({}));
		const store = new NotebookStore();
		await store.configureDeletions(new DeletionOutbox(storage, 'user-1'));
		store.adopt([{ id: 'n1', title: 'Keep', body: '', properties: [] }], false);
		store.remove('n1');
		expect(store.notes).toHaveLength(1);
		expect(store.deletionError).toBeTruthy();
		expect(fetchMock).not.toHaveBeenCalled();
	});
	it('retries a persisted deletion after a new store starts', async () => {
		const entries = new Map<string, string>();
		const storage: Storage = {
			get length() { return entries.size; }, clear: () => entries.clear(),
			key: (i) => [...entries.keys()][i] ?? null,
			getItem: (k) => entries.get(k) ?? null,
			setItem: (k, v) => { entries.set(k, v); },
			removeItem: (k) => { entries.delete(k); }
		};
		const outbox = new DeletionOutbox(storage, 'user-1');
		let online = false;
		const fetchMock = stubFetch((_url, init) => init?.method === 'DELETE' ? json({}, online ? 200 : 500) : json({ items: [] }));
		const first = new NotebookStore();
		await first.configureDeletions(outbox);
		first.adopt([{ id: 'n1', title: 'Delete', body: '', properties: [] }], false);
		first.remove('n1');
		await first.save();
		expect(outbox.list()).toEqual(['n1']);
		online = true;
		const restarted = new NotebookStore();
		restarted.adopt([{ id: 'n1', title: 'Delete', body: '', properties: [] }], false);
		await restarted.configureDeletions(new DeletionOutbox(storage, 'user-1'));
		expect(restarted.notes).toEqual([]);
		expect(outbox.list()).toEqual([]);
		expect(fetchMock).toHaveBeenCalledWith('/api/notes/n1', expect.objectContaining({ method: 'DELETE' }));
	});
	it('acknowledges a persisted deletion when the note is already gone', async () => {
		const entries = new Map<string, string>();
		const storage: Storage = {
			get length() { return entries.size; }, clear: () => entries.clear(),
			key: (i) => [...entries.keys()][i] ?? null, getItem: (k) => entries.get(k) ?? null,
			setItem: (k, v) => { entries.set(k, v); }, removeItem: (k) => { entries.delete(k); }
		};
		const outbox = new DeletionOutbox(storage, 'user-1');
		outbox.add('n1');
		stubFetch(() => json({}, 404));
		const store = new NotebookStore();
		await store.configureDeletions(outbox);
		expect(outbox.list()).toEqual([]);
		expect(store.deletionError).toBeNull();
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
