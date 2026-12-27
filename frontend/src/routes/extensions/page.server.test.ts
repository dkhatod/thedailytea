import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { paths } from '../../lib/api/generated/client';
import { load } from './+page.server';

const apiFetch = vi.hoisted(() => vi.fn());

vi.mock('../../lib/server/api', () => ({
	apiFetch,
	messageFor: (code: string) => code
}));

const EXTENSIONS_PATH = '/v1/extensions' satisfies keyof paths;

function event() {
	return {
		url: new URL('http://localhost/extensions'),
		request: new Request('http://localhost/extensions'),
		cookies: { get: () => 'tdt_session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof load>[0];
}

describe('the Extensions loader', () => {
	beforeEach(() => apiFetch.mockReset());

	it('reads the catalog from the generated path', async () => {
		apiFetch.mockResolvedValue({ ok: true, data: [] });

		await load(event());

		expect(apiFetch).toHaveBeenCalledWith(expect.anything(), EXTENSIONS_PATH);
	});
});
