import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string) {
	const url = new URL('https://paper.test/api/appearance/prefs');
	return {
		url,
		request: new Request(url, { method, body, headers: { origin: url.origin, 'content-type': 'application/json' } }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof fetch>().mockResolvedValue(Response.json({ user_id: 'reader', saved: true, preferences: { time_preference: 'night' } }))
	} as unknown as Parameters<typeof GET>[0];
}

describe('appearance preference proxy', () => {
	it('forwards authenticated reads privately', async () => {
		const request = event();
		const response = await GET(request);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(await response.json()).toEqual({ user_id: 'reader', saved: true, preferences: { time_preference: 'night' } });
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/me/appearance'), expect.objectContaining({ headers: expect.objectContaining({ cookie: 'tdt_session=session-token' }) }));
	});

	it('forwards writes with origin and the complete body', async () => {
		const body = '{"time_preference":"night"}';
		const request = event('PUT', body);
		request.request.headers.set('x-appearance-token', 'session-bound-token');
		expect((await PUT(request)).status).toBe(200);
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/me/appearance'), expect.objectContaining({ method: 'PUT', body, headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', 'x-appearance-token': 'session-bound-token' }) }));
	});

	it('forwards a create-only precondition and preserves a private conflict', async () => {
		const request = event('PUT', '{"time_preference":"night"}');
		request.request.headers.set('if-none-match', '*');
		vi.mocked(request.fetch).mockResolvedValueOnce(Response.json({ code: 'already_saved' }, { status: 412 }));
		const response = await PUT(request);
		expect(response.status).toBe(412);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(request.fetch).toHaveBeenCalledWith(expect.anything(), expect.objectContaining({ headers: expect.objectContaining({ 'if-none-match': '*' }) }));
	});
	it('preserves a session conflict from upstream', async () => {
		const request = event('PUT', '{"time_preference":"night"}');
		request.request.headers.set('x-appearance-token', 'old-token');
		vi.mocked(request.fetch).mockResolvedValueOnce(Response.json({ code: 'session_changed' }, { status: 409 }));
		const response = await PUT(request);
		expect(response.status).toBe(409); expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(await response.json()).toEqual({ code: 'session_changed' });
	});
	it('rejects unsupported preconditions without forwarding', async () => {
		const request = event('PUT', '{"time_preference":"night"}');
		request.request.headers.set('if-none-match', '"version"');
		expect((await PUT(request)).status).toBe(400);
		expect(request.fetch).not.toHaveBeenCalled();
	});

	it('rejects anonymous and malformed requests and returns private upstream errors', async () => {
		const anonymous = event(); anonymous.cookies.get = () => undefined;
		expect((await GET(anonymous)).status).toBe(401);
		const invalid = event('PUT', '[]');
		expect((await PUT(invalid)).status).toBe(400);
		expect(invalid.fetch).not.toHaveBeenCalled();
		const offline = event(); vi.mocked(offline.fetch).mockRejectedValue(new Error('offline'));
		const response = await GET(offline);
		expect(response.status).toBe(503);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
	});
});
