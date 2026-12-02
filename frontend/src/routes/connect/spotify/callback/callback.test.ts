import { beforeEach, describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const fetchMock = vi.hoisted(() => vi.fn());

vi.mock('../../../../lib/server/api', () => ({ apiFetch: fetchMock }));

function call(query: string) {
	const event = {
		url: new URL(`https://tea.example/connect/spotify/callback${query}`),
		request: new Request(`https://tea.example/connect/spotify/callback${query}`),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof GET>[0];
	return GET(event);
}

/** The redirect the handler threw (SvelteKit's `redirect` throws). */
async function landing(query: string): Promise<{ status: number; location: string }> {
	try {
		await call(query);
	} catch (thrown) {
		return thrown as { status: number; location: string };
	}
	throw new Error('expected a redirect');
}

beforeEach(() => fetchMock.mockReset());

describe('the return from Spotify', () => {
	it('hands the state and code to the API and lands on Sources, connected', async () => {
		fetchMock.mockResolvedValue({ ok: true, data: { return_to: '/sources' } });
		const result = await landing('?code=abc&state=xyz');
		expect(result).toMatchObject({ status: 303, location: '/sources?connected=spotify' });
		expect(fetchMock).toHaveBeenCalledWith(
			expect.anything(),
			'/v1/connections/spotify/callback',
			{ method: 'POST', body: { state: 'xyz', code: 'abc' }, origin: 'https://tea.example' }
		);
	});

	it('never puts the code or the state in the address it redirects to', async () => {
		fetchMock.mockResolvedValue({ ok: true, data: { return_to: '/sources' } });
		const { location } = await landing('?code=SECRETCODE&state=SECRETSTATE');
		expect(location).not.toContain('SECRETCODE');
		expect(location).not.toContain('SECRETSTATE');
	});

	it('passes Spotify’s error through when the user pressed Cancel, with no code', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 400, code: 'connection_refused' });
		const result = await landing('?error=access_denied&state=xyz');
		expect(result.location).toBe('/sources?connect_error=connection_refused&provider=spotify');
		expect(fetchMock.mock.calls[0][2].body).toEqual({ state: 'xyz', error: 'access_denied' });
	});

	it('refuses a return that has no state without calling the API', async () => {
		const result = await landing('?code=abc');
		expect(result.location).toBe('/sources?connect_error=invalid_state&provider=spotify');
		expect(fetchMock).not.toHaveBeenCalled();
	});

	it('says an expired or reused state was refused', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 400, code: 'invalid_state' });
		const result = await landing('?code=abc&state=old');
		expect(result.location).toBe('/sources?connect_error=invalid_state&provider=spotify');
	});

	it('sends a signed-out user to sign in', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 401, code: 'authentication_required' });
		const result = await landing('?code=abc&state=xyz');
		expect(result).toMatchObject({ status: 303, location: '/login' });
	});

	it('lands on Sources, not an outside address, whatever return_to the API sent', async () => {
		for (const bad of ['https://evil.example/', '//evil.example', 'javascript:alert(1)']) {
			fetchMock.mockResolvedValue({ ok: true, data: { return_to: bad } });
			const { location } = await landing('?code=abc&state=xyz');
			expect(location).toBe('/sources?connected=spotify');
		}
	});

	it('answers a failure it has no code for with the safe default', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 503 });
		const result = await landing('?code=abc&state=xyz');
		expect(result.location).toBe('/sources?connect_error=connection_refused&provider=spotify');
	});
});
