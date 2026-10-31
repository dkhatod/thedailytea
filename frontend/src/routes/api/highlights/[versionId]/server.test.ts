import { describe, expect, it, vi } from 'vitest';
import { GET, POST, PATCH, DELETE } from './+server';

function event(method = 'GET') {
	const url = new URL('https://paper.test/api/highlights/version?id=mark');
	return {
		params: { versionId: 'version' }, url,
		request: new Request(url, { method, headers: { origin: 'https://paper.test', 'content-type': 'application/json' }, ...(method === 'POST' || method === 'PATCH' ? { body: '{"note":"thought"}' } : {}) }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response('{"code":"unavailable"}', { status: 503, headers: { 'content-type': 'application/problem+json' } }))
	} as unknown as Parameters<typeof GET>[0];
}

describe('annotation proxy failure boundaries', () => {
	it.each([['GET', GET], ['POST', POST], ['PATCH', PATCH], ['DELETE', DELETE]] as const)('%s preserves an upstream failure instead of claiming success', async (method, handler) => {
		const response = await handler(event(method));
		expect(response.status).toBe(503);
		expect(await response.json()).toEqual({ code: 'unavailable' });
		expect(response.headers.get('cache-control')).toBe('private, no-store');
	});

	it.each([['POST', POST], ['PATCH', PATCH], ['DELETE', DELETE]] as const)('%s forwards origin, public host and session to the internal boundary', async (method, handler) => {
		const request = event(method);
		await handler(request);
		expect(request.fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({ headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', cookie: 'tdt_session=session-token' }) }));
	});

	it('preserves a successful empty deletion and rejects an anonymous request', async () => {
		const request = event('DELETE');
		vi.mocked(request.fetch).mockResolvedValue(new Response(null, { status: 204 }));
		const response = await DELETE(request);
		expect(response.status).toBe(204);
		expect(await response.text()).toBe('');
		request.cookies.get = () => undefined;
		await expect(DELETE(request)).rejects.toMatchObject({ status: 401 });
	});

	it('reports a transport failure without exposing the exception', async () => {
		const request = event();
		vi.mocked(request.fetch).mockRejectedValue(new Error('private transport details'));
		const response = await GET(request);
		expect(response.status).toBe(503);
		expect(await response.text()).not.toContain('private transport');
	});
});
