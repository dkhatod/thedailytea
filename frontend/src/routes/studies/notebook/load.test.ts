import { beforeEach, describe, expect, it, vi } from 'vitest';
const env = vi.hoisted(() => ({ dev: false }));
vi.mock('$app/env', () => env);
import { load } from './+page.server';

describe('isolated notebook study', () => {
	beforeEach(() => { env.dev = false; });
	it('is not available in production', () => {
		expect(() => load()).toThrow(expect.objectContaining({ status: 404 }));
	});
	it('is available during development without API access', () => {
		env.dev = true;
		expect(load()).toEqual({});
	});
});
