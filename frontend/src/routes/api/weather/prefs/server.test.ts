import { describe, expect, it, vi } from 'vitest';
import { GET, PUT } from './+server';

function event(method = 'GET', body?: string) {
	const url = new URL('https://paper.test/api/weather/prefs');
	return { url, request: new Request(url, { method, body, headers: { origin: 'https://paper.test', 'content-type': 'application/json' } }), cookies: { get: () => 'session-token' }, fetch: vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ saved: true, preferences: { location: null, unit: 'C' } }))) } as unknown as Parameters<typeof GET>[0];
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
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/me/weather'), expect.objectContaining({ method: 'PUT', body, headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test' }) }));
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
