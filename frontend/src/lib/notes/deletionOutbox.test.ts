import { describe, expect, it } from 'vitest';
import { DeletionOutbox } from './deletionOutbox';

function memoryStorage(): Storage {
	const values = new Map<string, string>();
	return {
		get length() { return values.size; },
		clear: () => values.clear(),
		getItem: (key) => values.get(key) ?? null,
		key: (index) => [...values.keys()][index] ?? null,
		removeItem: (key) => { values.delete(key); },
		setItem: (key, value) => { values.set(key, value); }
	};
}

describe('DeletionOutbox', () => {
	it('persists only ids and isolates accounts across reloads', () => {
		const storage = memoryStorage();
		new DeletionOutbox(storage, 'reader/a').add('note/1');
		new DeletionOutbox(storage, 'reader-b').add('note-2');
		expect(new DeletionOutbox(storage, 'reader/a').list()).toEqual(['note/1']);
		expect(new DeletionOutbox(storage, 'reader-b').list()).toEqual(['note-2']);
		expect([...Array(storage.length)].map((_, i) => storage.getItem(storage.key(i)!))).toEqual(['1', '1']);
	});

	it('keeps independent intents and removes only acknowledged ids', () => {
		const storage = memoryStorage();
		const first = new DeletionOutbox(storage, 'reader');
		const second = new DeletionOutbox(storage, 'reader');
		first.add('a');
		second.add('b');
		first.remove('a');
		expect(second.list()).toEqual(['b']);
	});

	it('reports blocked storage rather than pretending to persist', () => {
		const storage = memoryStorage();
		storage.setItem = () => { throw new Error('blocked'); };
		expect(() => new DeletionOutbox(storage, 'reader').add('note')).toThrow();
	});
});
