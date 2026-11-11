import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string) {
	const url = new URL('https://paper.test/api/weather/prefs');
	return { url, request: new Request(url, { method, body, headers: { origin: 'https://paper.test', 'content-type': 'application/json', 'x-weather-token': 'weather-a' } }), cookies: { get: () => 'session-token' }, fetch: vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ user_id: 'a', write_token: 'weather-a', saved: true, preferences: { location: null, unit: 'C' } }))) } as unknown as Parameters<typeof GET>[0];
}

describe('weather preference proxy', () => {
	it('forwards authenticated GET without shared caching', async () => {
		const request = event();
		const response = await GET(request);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/me/weather'), expect.objectContaining({ headers: expect.objectContaining({ cookie: 'tdt_session=session-token' }) }));
	});
	it('forwards the complete PUT and origin', async () => {
		const body = '{"location":null,"unit":"C"}';
		const request = event('PUT', body);
		expect((await PUT(request)).status).toBe(200);
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/me/weather'), expect.objectContaining({ method: 'PUT', body, headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', 'x-weather-token': 'weather-a' }) }));
	});
	it('passes a session conflict without returning the submitted location', async () => {
		const request = event('PUT', '{"location":{"label":"private"},"unit":"C"}');
		vi.mocked(request.fetch).mockResolvedValue(new Response(JSON.stringify({ code: 'weather_session_mismatch' }), { status: 409 }));
		const response = await PUT(request);
		expect(response.status).toBe(409);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(await response.json()).toEqual({ code: 'weather_session_mismatch' });
	});
	it('does not invent a missing weather token', async () => {
		const request = event('PUT', '{"location":null,"unit":"F"}');
		request.request.headers.delete('x-weather-token');
		vi.mocked(request.fetch).mockResolvedValue(new Response(JSON.stringify({ code: 'weather_session_mismatch' }), { status: 409 }));
		expect((await PUT(request)).status).toBe(409);
		expect(request.fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
			headers: expect.not.objectContaining({ 'x-weather-token': expect.anything() })
		}));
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
