import { describe, expect, it, vi } from 'vitest';
import { POST } from './+server';

function event(body = '{"query":"memory","limit":20}', origin = 'https://paper.test') {
	const url = new URL('https://paper.test/api/items/search');
	return {
		url, request: new Request(url, { method: 'POST', headers: { origin, 'content-type': 'application/json' }, body }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof globalThis.fetch>().mockResolvedValue(Response.json({ items: [], next_cursor: null }))
	} as unknown as Parameters<typeof POST>[0];
}

describe('saved reading search proxy', () => {
	it('forwards JSON, origin, host and session and disables caching', async () => {
		const request = event();
		const response = await POST(request);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(await response.json()).toEqual({ items: [], next_cursor: null });
		expect(request.fetch).toHaveBeenCalledWith(expect.stringContaining('/v1/items/search'), expect.objectContaining({ method: 'POST', body: '{"query":"memory","limit":20}', headers: expect.objectContaining({ origin: 'https://paper.test', 'x-forwarded-host': 'paper.test', cookie: 'tdt_session=session-token' }) }));
	});
	it('rejects anonymous, malformed and non-object requests', async () => {
		const anonymous = event(); anonymous.cookies.get = () => undefined;
		await expect(POST(anonymous)).rejects.toMatchObject({ status: 401 });
		await expect(POST(event('{'))).rejects.toMatchObject({ status: 400 });
		await expect(POST(event('[]'))).rejects.toMatchObject({ status: 400 });
	});
	it('preserves upstream rejection and outages without exposing transport errors', async () => {
		const request = event();
		vi.mocked(request.fetch).mockResolvedValueOnce(Response.json({ code: 'forbidden_origin' }, { status: 403 })).mockRejectedValueOnce(new Error('private'));
		const rejected = await POST(request);
		expect(rejected.status).toBe(403);
		expect(await rejected.json()).toEqual({ code: 'forbidden_origin' });
		const outage = event();
		vi.mocked(outage.fetch).mockRejectedValueOnce(new Error('private'));
		const unavailable = await POST(outage);
		expect(unavailable.status).toBe(503);
		expect(await unavailable.text()).not.toContain('private');
	});
});
