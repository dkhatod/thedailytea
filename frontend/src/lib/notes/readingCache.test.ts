import { describe, expect, it } from 'vitest';
import { once } from './readingCache';

function deferred<T>() {
	let resolve!: (value: T) => void;
	const promise = new Promise<T>((done) => { resolve = done; });
	return { promise, resolve };
}

describe('fenced reads', () => {
	it('shares one request per key and fence', async () => {
		const cache = new Map<string, string>();
		let calls = 0;
		const fetcher = () => { calls += 1; return Promise.resolve('value'); };
		await Promise.all([once('dedupe', cache, fetcher), once('dedupe', cache, fetcher)]);
		expect(calls).toBe(1);
	});

	it('never lets a read issued before a mutation overwrite one issued after it', async () => {
		const cache = new Map<string, string>();
		const before = deferred<string>();
		const after = deferred<string>();
		const stale = once('pin', cache, () => before.promise, 1);
		const current = once('pin', cache, () => after.promise, 2);
		// The post-mutation read lands first, as it must if the server answered in order.
		after.resolve('unpinned');
		await current;
		// The pre-mutation snapshot arrives late; it must not resurrect the pin.
		before.resolve('pinned');
		await stale;
		expect(cache.get('pin')).toBe('unpinned');
	});

	it('does not join a request from an older fence', async () => {
		const cache = new Map<string, string>();
		let calls = 0;
		const fetcher = (value: string) => () => { calls += 1; return Promise.resolve(value); };
		await Promise.all([once('join', cache, fetcher('old'), 1), once('join', cache, fetcher('new'), 2)]);
		expect(calls).toBe(2);
		expect(cache.get('join')).toBe('new');
	});

	it('answers a superseded read from the cache instead of the network', async () => {
		const cache = new Map<string, string>();
		await once('superseded', cache, () => Promise.resolve('current'), 1);
		let called = false;
		const value = await once('superseded', cache, () => { called = true; return Promise.resolve('stale'); }, 0);
		expect(value).toBe('current');
		expect(called).toBe(false);
	});

	it('leaves unfenced reads on the old path', async () => {
		const cache = new Map<string, string>();
		expect(await once('plain', cache, () => Promise.resolve('value'))).toBe('value');
		expect(cache.get('plain')).toBe('value');
	});
});
