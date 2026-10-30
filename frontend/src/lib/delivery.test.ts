import { describe, expect, it } from 'vitest';
import { createDeliveryLifecycle } from './delivery';

function tab() {
	const values = new Map<string, string>();
	return () => ({ getItem: (key: string) => values.get(key) ?? null,
		setItem: (key: string, value: string) => { values.set(key, value); } });
}

describe('tab delivery lifecycle', () => {
	it('claims first Home once, persists across reload, and isolates new tabs', () => {
		const storage = tab();
		const lifecycle = createDeliveryLifecycle(storage);
		expect(lifecycle.claim()).toBe(true);
		expect(lifecycle.claim()).toBe(false);
		expect(createDeliveryLifecycle(storage).claim()).toBe(false);
		expect(createDeliveryLifecycle(tab()).claim()).toBe(true);
	});
	it('auth overrides a visited tab once, including cached Home data', () => {
		const storage = tab();
		const lifecycle = createDeliveryLifecycle(storage);
		lifecycle.claim();
		expect(lifecycle.claim('login-1')).toBe(true);
		expect(lifecycle.claim('login-1')).toBe(false);
		expect(createDeliveryLifecycle(storage).claim('login-1')).toBe(false);
		expect(lifecycle.claim('login-2')).toBe(true);
		expect(lifecycle.claim('login-1')).toBe(false);
		expect(createDeliveryLifecycle(storage).claim('login-2')).toBe(false);
	});
	it('coalesces first Home and auth and consumes before animation completes', () => {
		const lifecycle = createDeliveryLifecycle(tab());
		expect(lifecycle.claim('signup')).toBe(true);
		expect(lifecycle.claim()).toBe(false);
		expect(lifecycle.claim('signup')).toBe(false);
	});
	it('falls back to the layout instance when storage is blocked', () => {
		const lifecycle = createDeliveryLifecycle(() => { throw new Error('blocked'); });
		expect(lifecycle.claim()).toBe(true);
		expect(lifecycle.claim()).toBe(false);
		expect(lifecycle.claim('login')).toBe(true);
		expect(lifecycle.claim('login')).toBe(false);
	});
});
