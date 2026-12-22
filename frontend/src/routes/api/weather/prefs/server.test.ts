import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string) {
	const url = new URL('https://paper.test/api/weather/prefs');
	return {
		url,
		request: new Request(url, { method, body, headers: { origin: 'https://paper.test', 'content-type': 'application/json', 'if-match': '"weather-a"' } }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ user_id: 'a', saved: true, preferences: { location: null, unit: 'C' } }), { headers: { etag: '"weather-a"' } }))
	} as unknown as Parameters<typeof GET>[0];
}

describe('weather preference proxy', () => {
	it('forwards authenticated GET without shared caching and preserves ETag', async () => {
		const request = event();
		const response = await GET(request);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(response.headers.get('etag')).toBe('"weather-a"');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/account/weather'), expect.objectContaining({ headers: expect.objectContaining({ cookie: 'tdt_session=session-token' }) }));
	});
	it('forwards the complete PUT, origin and precondition', async () => {
		const body = '{"location":null,"unit":"C"}';
		const request = event('PUT', body);
		const response = await PUT(request);
		expect(response.status).toBe(200);
		expect(response.headers.get('etag')).toBe('"weather-a"');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/account/weather'), expect.objectContaining({ method: 'PUT', body, headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', 'if-match': '"weather-a"' }) }));
	});
	it('passes a precondition failure without returning the submitted location', async () => {
		const request = event('PUT', '{"location":{"label":"private"},"unit":"C"}');
		vi.mocked(request.fetch).mockResolvedValue(new Response(JSON.stringify({ code: 'precondition_failed' }), { status: 412 }));
		const response = await PUT(request);
		expect(response.status).toBe(412);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		const body = await response.json();
		expect(body).toEqual({ code: 'precondition_failed' });
		expect(JSON.stringify(body)).not.toContain('private');
	});
	it('forwards create-only preconditions without inventing a conditional header', async () => {
		const request = event('PUT', '{"location":null,"unit":"F"}');
		request.request.headers.delete('if-match');
		request.request.headers.set('if-none-match', '*');
		await PUT(request);
		expect(request.fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
			headers: expect.objectContaining({ 'if-none-match': '*' })
		}));
		expect(vi.mocked(request.fetch).mock.calls[0][1]?.headers).not.toHaveProperty('if-match');
	});
	it('rejects anonymous and malformed requests and reports upstream failure', async () => {
		const anonymous = event(); anonymous.cookies.get = () => undefined;
		expect((await GET(anonymous)).status).toBe(401);
		const invalid = event('PUT', '[]');
		expect((await PUT(invalid)).status).toBe(400);
		expect(invalid.fetch).not.toHaveBeenCalled();
		const offline = event(); vi.mocked(offline.fetch).mockRejectedValue(new Error('offline'));
		expect((await GET(offline)).status).toBe(503);
	});
});
