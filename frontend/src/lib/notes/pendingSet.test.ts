import { describe, expect, it } from 'vitest';
import { intentFor, settlePending, withPending, type MemberIntent } from './pendingSet';

function intents(entries: [string, MemberIntent][]): Map<string, MemberIntent> {
	return new Map(entries);
}

describe('membership intents', () => {
	it('turns the visible state into the opposite intent', () => {
		expect(intentFor(false)).toBe('add');
		expect(intentFor(true)).toBe('remove');
	});

	it('shows an addition the server has not confirmed yet', () => {
		expect(withPending(['a'], intents([['b', 'add']]))).toEqual(['a', 'b']);
	});

	it('hides a removal the server has not confirmed yet', () => {
		expect(withPending(['a', 'b'], intents([['b', 'remove']]))).toEqual(['a']);
	});

	it('keeps server order and appends new members', () => {
		expect(withPending(['a', 'c'], intents([['b', 'add']]))).toEqual(['a', 'c', 'b']);
	});

	it('does not clear an intent until the server agrees with it', () => {
		const add = intents([['a', 'add']]);
		const remove = intents([['a', 'remove']]);
		// A stale read still lists the member: the reader's removal stands.
		expect(settlePending(['a'], remove)).toBe(remove);
		// ...and it still hides the not-yet-confirmed addition.
		expect(settlePending([], add)).toBe(add);
	});

	it('clears an intent once the server list matches it', () => {
		expect(settlePending(['a'], intents([['a', 'add']])).size).toBe(0);
		expect(settlePending([], intents([['a', 'remove']])).size).toBe(0);
	});

	it('settles one intent without touching another', () => {
		const settled = settlePending(['a'], intents([['a', 'add'], ['b', 'add']]));
		expect([...settled.keys()]).toEqual(['b']);
	});

	it('treats a removal for a member the server already dropped as settled', () => {
		expect(settlePending(['a'], intents([['b', 'remove']])).size).toBe(0);
	});

	it('survives the add-then-remove interleaving that used to flip the row back', () => {
		// Pin clicked: optimistic row, server has nothing yet.
		let pending = intents([['a', 'add']]);
		expect(withPending([], pending)).toEqual(['a']);
		// Unpin clicked before the first refresh lands. That refresh still says "pinned".
		pending = new Map(pending).set('a', 'remove');
		const staleRead = ['a'];
		pending = new Map(settlePending(staleRead, pending));
		expect(withPending(staleRead, pending)).toEqual([]);
		// The fresher read arrives without the member; now the intent can go.
		pending = new Map(settlePending([], pending));
		expect(pending.size).toBe(0);
		expect(withPending([], pending)).toEqual([]);
	});

	it('works the same for set-aside, which is the same shape', () => {
		let pending = intents([['mark-1', 'add']]);
		expect(withPending([], pending)).toEqual(['mark-1']);
		pending = new Map(pending).set('mark-1', 'remove');
		expect(withPending(['mark-1'], pending)).toEqual([]);
		// The server still lists it, so the removal stands until a fresher read agrees.
		expect(settlePending(['mark-1'], pending).size).toBe(1);
		expect(settlePending([], pending).size).toBe(0);
	});
});
