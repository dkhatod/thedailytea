import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string, token: string | undefined = 'session-token') {
	const url = new URL('https://paper.test/api/notebook/prefs');
	const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(JSON.stringify({ saved: true, preferences: {} }), { headers: { etag: '"notebook-a"' } }));
	return { url, request: new Request(url, { method, body, headers: { origin: 'https://paper.test', 'content-type': 'application/json' } }), cookies: { get: () => token }, fetch } as unknown as Parameters<typeof GET>[0];
}

describe('the notebook preference proxy', () => {
	it('keeps personalized responses out of shared caches and forwards authenticated GET', async () => {
		const request = event();
		const response = await GET(request);
		expect(response.status).toBe(200);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(response.headers.get('etag')).toBe('"notebook-a"');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/notebook/prefs'), expect.objectContaining({ headers: expect.objectContaining({ cookie: 'tdt_session=session-token' }) }));
	});

	it('forwards PUT body, Origin, precondition and public host to the internal auth boundary', async () => {
		const request = event('PUT', '{"theme":"night"}');
		request.request.headers.set('if-match', '"notebook-a"');
		const response = await PUT(request);
		expect(response.status).toBe(200);
		expect(response.headers.get('etag')).toBe('"notebook-a"');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/notebook/prefs'), expect.objectContaining({ method: 'PUT', body: '{"theme":"night"}', headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', cookie: 'tdt_session=session-token', 'if-match': '"notebook-a"' }) }));
		expect(String(vi.mocked(request.fetch).mock.calls[0][0])).not.toContain('only_if_unset');
	});

	it('forwards create-only preconditions and rejects malformed bodies or preconditions', async () => {
		const create = event('PUT', '{"theme":"night"}');
		create.request.headers.set('if-none-match', '*');
		expect((await PUT(create)).status).toBe(200);
		expect(vi.mocked(create.fetch).mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'if-none-match': '*' }));
		for (const [body, header, value] of [['{', 'if-match', '"etag"'], ['[]', 'if-match', '"etag"'], ['null', 'if-match', '"etag"'], ['{}', 'if-none-match', 'maybe']] as const) {
			const request = event('PUT', body);
			request.request.headers.set(header, value);
			expect((await PUT(request)).status).toBe(400);
			expect(request.fetch).not.toHaveBeenCalled();
		}
	});

	it('fails closed without a session and reports upstream failure truthfully', async () => {
		const anonymous = event();
		anonymous.cookies.get = () => undefined;
		expect((await GET(anonymous)).status).toBe(401);
		expect(anonymous.fetch).not.toHaveBeenCalled();
		const offline = event();
		vi.mocked(offline.fetch).mockRejectedValue(new Error('offline'));
		expect((await GET(offline)).status).toBe(503);
	});
});
