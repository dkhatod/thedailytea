import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string, search = '', token: string | undefined = 'session-token') {
	const url = new URL(`https://paper.test/api/notebook/prefs${search}`);
	const fetch = vi.fn<typeof globalThis.fetch>().mockResolvedValue(new Response(JSON.stringify({ saved: true, preferences: {} })));
	return { url, request: new Request(url, { method, body, headers: { origin: 'https://paper.test', 'content-type': 'application/json' } }), cookies: { get: () => token }, fetch } as unknown as Parameters<typeof GET>[0];
}

describe('the notebook preference proxy', () => {
	it('keeps personalized responses out of shared caches and forwards authenticated GET', async () => {
		const request = event();
		const response = await GET(request);
		expect(response.status).toBe(200);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/notebook/prefs'), expect.objectContaining({ headers: expect.objectContaining({ cookie: 'tdt_session=session-token' }) }));
	});

	it('forwards PUT body, Origin and public host to the internal auth boundary', async () => {
		const request = event('PUT', '{"theme":"night"}', '?only_if_unset=true');
		const response = await PUT(request);
		expect(response.status).toBe(200);
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/notebook/prefs?only_if_unset=true'), expect.objectContaining({ method: 'PUT', body: '{"theme":"night"}', headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', cookie: 'tdt_session=session-token' }) }));
	});

	it('does not forward malformed bodies or ambiguous conditional-write flags', async () => {
		for (const [body, query] of [['{', ''], ['[]', ''], ['null', ''], ['{}', '?only_if_unset=maybe']]) {
			const request = event('PUT', body, query);
			expect((await PUT(request)).status).toBe(400);
			expect(request.fetch).not.toHaveBeenCalled();
		}
	});

	it('fails closed without a session and reports upstream failure truthfully', async () => {
		const anonymous = event('GET', undefined, '', undefined);
		// Explicit absence, without the helper's default argument.
		anonymous.cookies.get = () => undefined;
		expect((await GET(anonymous)).status).toBe(401);
		expect(anonymous.fetch).not.toHaveBeenCalled();
		const offline = event();
		vi.mocked(offline.fetch).mockRejectedValue(new Error('offline'));
		expect((await GET(offline)).status).toBe(503);
	});
});
