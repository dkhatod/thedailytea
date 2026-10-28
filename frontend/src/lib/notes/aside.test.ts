import { expect, test } from 'vitest';
import { asideStorageKey, readAsideIds, writeAsideIds } from './aside';

/** A minimal in-memory stand-in for the browser's storage. */
function stub(blocked = false): Storage {
	const table = new Map<string, string>();
	return {
		getItem: (key) => {
			if (blocked) throw new Error('blocked');
			return table.get(key) ?? null;
		},
		setItem: (key, value) => {
			if (blocked) throw new Error('blocked');
			table.set(key, value);
		},
		removeItem: (key) => table.delete(key),
		clear: () => table.clear(),
		key: () => null,
		get length() {
			return table.size;
		},
	};
}

test('the key scopes by account', () => {
	expect(asideStorageKey('acct-1')).toBe('tdt-notebook-aside:acct-1');
	expect(asideStorageKey('a/b')).toBe('tdt-notebook-aside:a%2Fb');
});

test('a judgment round-trips and stays on its own note', () => {
	const store = stub();
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	expect(writeAsideIds('acct-1', 'note-a', ['m1', 'm2'], store)).toBe(true);
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual(['m1', 'm2']);
	expect(readAsideIds('acct-1', 'note-b', store)).toEqual([]);
	expect(readAsideIds('acct-2', 'note-a', store)).toEqual([]);
});

test('emptying a note clears its entry without touching the rest', () => {
	const store = stub();
	writeAsideIds('acct-1', 'note-a', ['m1'], store);
	writeAsideIds('acct-1', 'note-b', ['m2'], store);
	expect(writeAsideIds('acct-1', 'note-a', [], store)).toBe(true);
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	expect(readAsideIds('acct-1', 'note-b', store)).toEqual(['m2']);
});

test('corrupt and mismatched values read as empty instead of failing', () => {
	const store = stub();
	store.setItem(asideStorageKey('acct-1'), 'not json');
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	store.setItem(asideStorageKey('acct-1'), '{"note-a": "nope"}');
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	store.setItem(asideStorageKey('acct-1'), '{"note-a": ["m1", 7]}');
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	expect(writeAsideIds('acct-1', 'note-a', ['m1'], store)).toBe(true);
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual(['m1']);
});

test('a blocked store keeps its state honest: reads empty, writes report failure', () => {
	const store = stub(true);
	expect(readAsideIds('acct-1', 'note-a', store)).toEqual([]);
	expect(writeAsideIds('acct-1', 'note-a', ['m1'], store)).toBe(false);
});

test('a blank note key never reads or writes', () => {
	const store = stub();
	expect(readAsideIds('acct-1', '', store)).toEqual([]);
	expect(writeAsideIds('acct-1', '', ['m1'], store)).toBe(false);
});
