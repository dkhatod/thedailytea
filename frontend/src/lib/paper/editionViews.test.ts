import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { markEditionViewed, readEditionView, VIEW_STORAGE_PREFIX } from './editionViews';

let values: Map<string, string>;

beforeEach(() => {
	values = new Map();
	vi.stubGlobal('window', {
		localStorage: {
			getItem: (key: string) => values.get(key) ?? null,
			setItem: (key: string, value: string) => void values.set(key, value)
		}
	});
});

afterEach(() => vi.unstubAllGlobals());

describe('edition views', () => {
	it('marks only the viewed edition of the stable paper id', () => {
		expect(readEditionView('paper-id', 1)).toBe(false);
		expect(markEditionViewed('paper-id', 1)).toBe(true);
		expect(markEditionViewed('paper-id', 1)).toBe(true);
		expect(readEditionView('paper-id', 1)).toBe(true);
		expect(readEditionView('paper-id', 2)).toBe(false);
		expect(readEditionView('other-paper', 1)).toBe(false);
		expect(markEditionViewed('other-paper', 1)).toBe(true);
		expect(readEditionView('paper-id', 1)).toBe(true);
		expect(readEditionView('other-paper', 1)).toBe(true);
	});

	it('encodes ids without key collisions and stores only a versioned marker', () => {
		expect(markEditionViewed('paper:1/tea', 2)).toBe(true);
		expect(values).toEqual(new Map([[`${VIEW_STORAGE_PREFIX}paper%3A1%2Ftea:2`, '1']]));
		expect(readEditionView('paper:1/tea', 2)).toBe(true);
	});

	it.each(['', '0', 'true', 'null', '{broken', '{"version":2}', '2'])('rejects malformed marker %j', (value) => {
		values.set(`${VIEW_STORAGE_PREFIX}paper:1`, value);
		expect(readEditionView('paper', 1)).toBeNull();
	});

	it('does not interpret an unknown key version', () => {
		values.set('tdt-edition-view-v2:paper:1', '1');
		expect(readEditionView('paper', 1)).toBe(false);
	});

	it.each(['', ' ', '\t', ' paper', 'paper ', '\ud800', null, undefined, 123])('rejects invalid id %j', (id) => {
		expect(readEditionView(id as string, 1)).toBeNull();
		expect(markEditionViewed(id as string, 1)).toBe(false);
		expect(values.size).toBe(0);
	});

	it.each([0, -1, 1.5, NaN, Infinity, Number.MAX_SAFE_INTEGER + 1, '1', null, undefined])('rejects invalid edition %j', (number) => {
		expect(readEditionView('paper', number as number)).toBeNull();
		expect(markEditionViewed('paper', number as number)).toBe(false);
		expect(values.size).toBe(0);
	});

	it('is safe outside the browser', () => {
		vi.stubGlobal('window', undefined);
		expect(readEditionView('paper', 1)).toBeNull();
		expect(markEditionViewed('paper', 1)).toBe(false);
	});

	it('handles a blocked storage getter', () => {
		vi.stubGlobal('window', { get localStorage() { throw new Error('blocked'); } });
		expect(readEditionView('paper', 1)).toBeNull();
		expect(markEditionViewed('paper', 1)).toBe(false);
	});

	it('handles read errors and write quota errors', () => {
		vi.stubGlobal('window', {
			localStorage: {
				getItem() { throw new Error('blocked'); },
				setItem() { throw new Error('quota'); }
			}
		});
		expect(readEditionView('paper', 1)).toBeNull();
		expect(markEditionViewed('paper', 1)).toBe(false);
	});
});
