import { describe, expect, it, vi } from 'vitest';

import { NoteQueue, SAVE_FAILED } from './syncQueue';
import type { NoteContent, NoteTransport } from './syncQueue';

/** A transport that records what it was asked to do. */
function fakeTransport(overrides: Partial<NoteTransport> = {}) {
	const calls = {
		create: [] as NoteContent[],
		edit: [] as { id: string; patch: Partial<NoteContent> }[],
		remove: [] as string[]
	};
	let seq = 0;
	const transport: NoteTransport = {
		create: vi.fn(async (input: NoteContent) => {
			calls.create.push(input);
			seq += 1;
			return { id: `server-${seq}` };
		}),
		edit: vi.fn(async (id: string, patch: Partial<NoteContent>) => {
			calls.edit.push({ id, patch });
			return true;
		}),
		remove: vi.fn(async (id: string) => {
			calls.remove.push(id);
			return true;
		}),
		...overrides
	};
	return { transport, calls };
}

describe('NoteQueue', () => {
	it('carries server timestamps through create and edit without replacing local content', async () => {
		const createdAt = '2026-01-01T00:00:00Z';
		const updatedAt = '2026-01-02T00:00:00Z';
		const { transport } = fakeTransport({
			create: async () => ({ id: 'server-1', createdAt, updatedAt: createdAt }),
			edit: async () => ({ updatedAt })
		});
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'New note' });
		expect(Number.isFinite(Date.parse(draft.createdAt ?? ''))).toBe(true);
		await queue.flush();
		expect(draft.createdAt).toBe(createdAt);
		queue.edit(draft.key, { body: 'Fresh words' });
		expect(Date.parse(draft.updatedAt ?? '')).toBeGreaterThan(Date.parse(createdAt));
		await queue.flush();
		expect(draft.updatedAt).toBe(updatedAt);
		expect(draft.createdAt).toBe(createdAt);
		expect(draft.body).toBe('Fresh words');
	});

	it('shows the note at once and adopts the server id when the save lands', async () => {
		const { transport, calls } = fakeTransport();
		const queue = new NoteQueue(transport);

		const draft = queue.add({ title: 'Attention needs an ending' });

		// Local truth first: the note is here, and it says it is not saved yet.
		expect(queue.drafts).toHaveLength(1);
		expect(draft.id).toBeNull();
		expect(draft.pending).toBe(true);

		await queue.flush();

		expect(calls.create).toEqual([
			{ title: 'Attention needs an ending', body: '', properties: [] }
		]);
		expect(queue.drafts[0].id).toBe('server-1');
		expect(queue.drafts[0].pending).toBe(false);
		expect(queue.unsaved).toBe(0);
	});

	it('folds edits made before the note has an id into the create', async () => {
		const { transport, calls } = fakeTransport();
		const queue = new NoteQueue(transport);

		const draft = queue.add({ title: 'Untitled' });
		queue.edit(draft.key, { title: 'A stopping point' });
		queue.edit(draft.key, { body: 'An ending gives an experience a shape.' });

		await queue.flush();

		// One note, one request: there was never an id to PATCH.
		expect(calls.create).toEqual([
			{
				title: 'A stopping point',
				body: 'An ending gives an experience a shape.',
				properties: []
			}
		]);
		expect(calls.edit).toEqual([]);
	});

	it('merges two keystrokes into one patch once the note is saved', async () => {
		const { transport, calls } = fakeTransport();
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Saved first' });
		await queue.flush();

		queue.edit(draft.key, { title: 'Saved first, renamed' });
		queue.edit(draft.key, { body: 'Then this.' });
		await queue.flush();

		expect(calls.edit).toEqual([
			{ id: 'server-1', patch: { title: 'Saved first, renamed', body: 'Then this.' } }
		]);
		expect(queue.drafts[0].pending).toBe(false);
	});

	it('cancels the create when an unsaved note is removed', async () => {
		const { transport, calls } = fakeTransport();
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Changed my mind' });

		queue.remove(draft.key);
		await queue.flush();

		expect(queue.drafts).toHaveLength(0);
		expect(calls.create).toEqual([]);
		expect(calls.remove).toEqual([]);
	});

	it('deletes the note on the server when a saved note is removed', async () => {
		const { transport, calls } = fakeTransport();
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Temporary' });
		await queue.flush();

		queue.remove(draft.key);
		await queue.flush();

		expect(calls.remove).toEqual(['server-1']);
		expect(queue.drafts).toHaveLength(0);
	});

	it('keeps the words and the request when the save fails, then retries', async () => {
		let attempts = 0;
		const { transport, calls } = fakeTransport({
			create: vi.fn(async (input: NoteContent) => {
				calls.create.push(input);
				attempts += 1;
				return attempts === 1 ? null : { id: 'server-late' };
			})
		});
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Do not lose this', body: 'Words in progress.' });

		await queue.flush();

		// The reader's paragraph is still on screen, and the note says why.
		expect(draft.title).toBe('Do not lose this');
		expect(draft.error).toBe(SAVE_FAILED);
		expect(draft.pending).toBe(true);
		expect(queue.unsaved).toBe(1);

		await queue.flush();

		expect(draft.id).toBe('server-late');
		expect(draft.error).toBeNull();
		expect(queue.unsaved).toBe(0);
	});

	it('sends the difference when a keystroke lands while the create is in flight', async () => {
		// A deferred created up front, so the test decides when the server answers.
		let release: (value: { id: string } | null) => void = () => {};
		const pending = new Promise<{ id: string } | null>((resolve) => {
			release = resolve;
		});
		const { transport, calls } = fakeTransport({ create: vi.fn(() => pending) });
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'First words' });

		const flushing = queue.flush();
		// The reader keeps typing before the server has answered.
		queue.edit(draft.key, { title: 'First words, revised' });
		release({ id: 'server-1' });
		await flushing;

		expect(calls.edit).toEqual([{ id: 'server-1', patch: { title: 'First words, revised' } }]);
		expect(queue.drafts[0].title).toBe('First words, revised');
		expect(queue.drafts[0].pending).toBe(false);
	});

	it('keeps pending drafts alongside server truth on hydrate', () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		queue.add({ title: 'Local only' });

		queue.hydrate([
			{ id: 'server-9', title: 'From the server', body: '', properties: [] }
		]);

		expect(queue.drafts.map((draft) => draft.key)).toEqual(['draft-1', 'server-9']);
		expect(queue.drafts[0].pending).toBe(true);
		expect(queue.drafts[1].pending).toBe(false);
	});

	it('retains pending edits over a stale server record', async () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		queue.hydrate([{ id: 'n1', title: 'Original', body: '', properties: [] }]);
		queue.edit('n1', { title: 'Unsaved' });
		queue.hydrate([{ id: 'n1', title: 'Original', body: '', properties: [] }]);
		expect(queue.drafts).toMatchObject([{ key: 'n1', title: 'Unsaved', pending: true }]);
		await queue.flush();
		expect(queue.drafts[0]).toMatchObject({ title: 'Unsaved', pending: false });
	});

	it('merges a stale read with edits and removals completed since its snapshot', async () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		const edited = { id: 'n1', title: 'Old', body: '', properties: [] };
		const removed = { id: 'n2', title: 'Removed', body: '', properties: [] };
		const other = { id: 'n3', title: 'From server', body: '', properties: [] };
		queue.hydrate([edited, removed]);
		const snapshot = queue.snapshot();
		queue.edit('n1', { title: 'New' });
		queue.remove('n2');
		await queue.flush();
		queue.hydrate([edited, removed, other], snapshot);
		expect(queue.drafts).toMatchObject([
			{ id: 'n1', title: 'New' },
			{ id: 'n3', title: 'From server' }
		]);
	});

	it('does not resurrect a draft saved and deleted while a read is in flight', async () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Transient' });
		const snapshot = queue.snapshot();
		await queue.flush();
		queue.remove(draft.key);
		await queue.flush();
		queue.hydrate([{ id: 'server-1', title: 'Transient', body: '', properties: [] }], snapshot);
		expect(queue.drafts).toEqual([]);
	});

	it('keeps deletions out of every overlapping read, including notes created during them', async () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		const first = queue.snapshot();
		const second = queue.snapshot();
		const draft = queue.add({ title: 'Transient' });
		await queue.flush();
		queue.remove(draft.key);
		await queue.flush();
		const stale = [{ id: 'server-1', title: 'Transient', body: '', properties: [] }];
		queue.hydrate(stale, first);
		queue.hydrate(stale, second);
		expect(queue.drafts).toEqual([]);
	});

	it('retries cleanup when deleting a cancelled in-flight create fails', async () => {
		let release!: (value: { id: string } | null) => void;
		const creating = new Promise<{ id: string } | null>((resolve) => { release = resolve; });
		const remove = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true);
		const { transport } = fakeTransport({ create: vi.fn(() => creating), remove });
		const queue = new NoteQueue(transport);
		const draft = queue.add({ title: 'Cancel me' });
		const flushing = queue.flush();
		queue.remove(draft.key);
		release({ id: 'server-1' });
		await flushing;
		expect(remove).toHaveBeenCalledTimes(1);
		await queue.flush();
		expect(remove).toHaveBeenCalledTimes(2);
		expect(remove).toHaveBeenLastCalledWith('server-1');
	});

	it('snapshots proxied note properties', () => {
		const { transport } = fakeTransport();
		const queue = new NoteQueue(transport);
		queue.add({ title: 'Proxied', properties: [new Proxy({ value: 'test' }, {})] });
		expect(() => queue.snapshot()).not.toThrow();
	});

	it('does not resurrect an in-flight removal on hydrate', async () => {
		let release!: (value: boolean) => void;
		const removal = new Promise<boolean>((resolve) => { release = resolve; });
		const { transport } = fakeTransport({ remove: vi.fn(() => removal) });
		const queue = new NoteQueue(transport);
		const record = { id: 'n1', title: 'Deleted', body: '', properties: [] };
		queue.hydrate([record]);
		queue.remove('n1');
		const flushing = queue.flush();
		queue.hydrate([record]);
		expect(queue.drafts).toEqual([]);
		release(true);
		await flushing;
	});
});
