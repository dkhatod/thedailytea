import { afterEach, describe, expect, it, vi } from 'vitest';
import { loadEdition } from './editions';

const unreachable = vi.fn(async () => {
	throw new Error('the API must not be called for a sample paper');
});
const reader = { fetch: unreachable as unknown as typeof fetch, cookies: { get: () => 'e2e' } };

afterEach(() => {
	vi.unstubAllEnvs();
	unreachable.mockClear();
});

describe('loadEdition in sample mode', () => {
	it('serves a sample edition without calling the API', async () => {
		vi.stubEnv('SAMPLE_EDITIONS', '1');
		const data = await loadEdition(reader, 'demo', 42);
		expect(data.edition.number).toBe(42);
		expect(data.previous?.number).toBe(41);
		expect(unreachable).not.toHaveBeenCalled();
	});

	it('answers 404, not a network error, for a sample paper with an unknown number', async () => {
		vi.stubEnv('SAMPLE_EDITIONS', '1');
		await expect(loadEdition(reader, 'demo', 999)).rejects.toMatchObject({ status: 404 });
		expect(unreachable).not.toHaveBeenCalled();
	});

	it('reads the API for a slug that is not a sample', async () => {
		vi.stubEnv('SAMPLE_EDITIONS', '1');
		await expect(loadEdition(reader, 'not-a-sample', 1)).rejects.toMatchObject({ status: 503 });
		expect(unreachable).toHaveBeenCalled();
	});
});

describe('loadEdition without sample mode', () => {
	it('redirects to /login when there is no session cookie', async () => {
		vi.stubEnv('SAMPLE_EDITIONS', '');
		const anonymous = { fetch: unreachable as unknown as typeof fetch, cookies: { get: () => undefined } };
		await expect(loadEdition(anonymous, 'demo', 42)).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
		expect(unreachable).not.toHaveBeenCalled();
	});
});
