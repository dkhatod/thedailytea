/**
 * The browser's door to "Forget what I opened" (ADR-0096 amendment 1 §4.2, §9).
 *
 * One route, one statement: the API clears this reader's opens, depth and passes and keeps what
 * they set aside. The route forwards the session and passes the API's answer through, so a
 * refusal is the API's refusal and no status is invented here.
 */
import { describe, expect, it, vi } from 'vitest';
import { DELETE } from './+server';

function event(options: { session?: string } = {}) {
	const url = new URL('https://paper.test/api/reads');
	return {
		params: {},
		url,
		request: new Request(url, { method: 'DELETE', headers: { origin: 'https://paper.test' } }),
		cookies: { get: () => ('session' in options ? options.session : 'session-token') },
		fetch: vi
			.fn<typeof globalThis.fetch>()
			.mockResolvedValue(new Response(null, { status: 204 }))
	} as unknown as Parameters<typeof DELETE>[0];
}

describe('the forget proxy (ADR-0096 amendment 1 §9)', () => {
	it('forgets the whole reading as the signed-in reader, in one call', async () => {
		const request = event();

		const response = await DELETE(request);

		expect(response.status).toBe(204);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(request.fetch).toHaveBeenCalledWith(
			'http://localhost:8000/v1/reads',
			expect.objectContaining({
				method: 'DELETE',
				headers: expect.objectContaining({ cookie: 'tdt_session=session-token' })
			})
		);
	});

	it('refuses an anonymous request without asking the API', async () => {
		const request = event({ session: undefined });

		await expect(DELETE(request)).rejects.toMatchObject({ status: 401 });
		expect(request.fetch).not.toHaveBeenCalled();
	});

	it('reports a transport failure without exposing the exception', async () => {
		const request = event();
		vi.mocked(request.fetch).mockRejectedValue(new Error('private transport details'));

		const response = await DELETE(request);

		expect(response.status).toBe(503);
		expect(await response.text()).not.toContain('private transport');
	});
});
