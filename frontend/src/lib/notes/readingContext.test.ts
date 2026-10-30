import { describe, expect, it, vi } from 'vitest';
import { readReadingContext, writeReadingContext } from './readingContext';

describe('reading context', () => {
	it('round trips article and edition context without article content', () => {
		let value = '';
		const storage = { setItem: vi.fn((_key, data) => { value = data; }), getItem: () => value } as unknown as Storage;
		const context = { path: '/papers/daily/editions/2', itemId: 'item', versionId: 'version' };
		writeReadingContext(storage, context);
		expect(readReadingContext(storage)).toEqual(context);
		writeReadingContext(storage, { ...context, itemId: '', versionId: '' });
		expect(readReadingContext(storage)?.path).toBe(context.path);
	});
	it('rejects external, malformed and partial article context and tolerates blocked storage', () => {
		for (const value of [
			'{',
			JSON.stringify({ path: '//evil.test', itemId: 'i', versionId: 'v' }),
			JSON.stringify({ path: '/papers/daily/editions/2', itemId: 'i', versionId: '' })
		]) expect(readReadingContext({ getItem: () => value } as unknown as Storage)).toBeNull();
		const blocked = { getItem: () => { throw Error('blocked'); }, setItem: () => { throw Error('blocked'); } } as unknown as Storage;
		expect(readReadingContext(blocked)).toBeNull();
		expect(() => writeReadingContext(blocked, { path: '/papers/a/editions/1', itemId: '', versionId: '' })).not.toThrow();
	});
});
