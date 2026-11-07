import { describe, expect, it, vi } from 'vitest';
import { POST } from './+server';
import { PATCH, DELETE as deleteNote } from './[noteId]/+server';
import { PUT, DELETE as deleteKeep } from './[noteId]/kept/+server';

type Event = Parameters<typeof POST>[0];
type Handler = (event: never) => ReturnType<typeof POST>;

function event(method: string, origin = 'http://localhost:5173', session = 'test-session') {
	const url = new URL('http://localhost:5173/api/notes/n1/kept?mark=m1');
	const fetch = vi.fn(async (_input: RequestInfo | URL, init?: RequestInit) => {
		const headers = new Headers(init?.headers);
		// Model the development API's origin/host check at its boundary.
		const accepted = headers.get('origin') === `http://${headers.get('x-forwarded-host')}`;
		return new Response(JSON.stringify(accepted ? { id: 'n1' } : { code: 'origin_mismatch' }), {
			status: accepted ? 200 : 403,
			headers: { 'content-type': 'application/json' }
		});
	});
	return {
		url,
		request: new Request(url, { method, headers: { origin, 'x-forwarded-host': 'evil.test' }, ...(method === 'POST' || method === 'PATCH' ? { body: '{}' } : {}) }),
		params: { noteId: 'n1' }, cookies: { get: () => session || undefined }, fetch
	} as unknown as Event;
}

const mutations: [string, Handler][] = [
	['POST', POST], ['PATCH', PATCH], ['DELETE', deleteNote], ['PUT', PUT], ['DELETE', deleteKeep]
];

describe('notebook mutation proxy', () => {
	it.each(mutations)('forwards public host and browser origin for %s', async (method, handler) => {
		const e = event(method);
		const response = await handler(e as never);
		expect(response.status).toBe(200);
		expect(e.fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
			headers: expect.objectContaining({ origin: 'http://localhost:5173', 'x-forwarded-host': 'localhost:5173', cookie: 'tdt_session=test-session' })
		}));
	});

	it.each(mutations)('preserves a hostile origin and rejects spoofed forwarded host for %s', async (method, handler) => {
		const e = event(method, 'http://evil.test');
		const response = await handler(e as never);
		expect(response.status).toBe(403);
		expect(e.fetch).toHaveBeenCalledWith(expect.any(String), expect.objectContaining({
			headers: expect.objectContaining({ origin: 'http://evil.test', 'x-forwarded-host': 'localhost:5173' })
		}));
	});

	it('refuses a queued delete when the session belongs to another account', async () => {
		const e = event('DELETE');
		(e as unknown as { request: Request }).request = new Request(e.url, {
			method: 'DELETE', headers: { 'x-note-owner': 'account-a', origin: e.url.origin }
		});
		vi.mocked(e.fetch).mockResolvedValue(new Response(JSON.stringify({ user_id: 'account-b' }), { status: 200 }));
		const response = await deleteNote(e as never);
		expect(response.status).toBe(409);
		expect(e.fetch).toHaveBeenCalledTimes(1);
		expect(vi.mocked(e.fetch).mock.calls[0][0]).toContain('/v1/notebook/prefs');
	});

	it('uses the same captured session for the owner check and the delete', async () => {
		const e = event('DELETE');
		(e as unknown as { request: Request }).request = new Request(e.url, {
			method: 'DELETE', headers: { 'x-note-owner': 'account-a', origin: e.url.origin }
		});
		vi.mocked(e.fetch).mockResolvedValueOnce(new Response(JSON.stringify({ user_id: 'account-a' }), { status: 200 }))
			.mockResolvedValueOnce(new Response(null, { status: 204 }));
		const response = await deleteNote(e as never);
		expect(response.status).toBe(204);
		expect(e.fetch).toHaveBeenCalledTimes(2);
		for (const [, options] of vi.mocked(e.fetch).mock.calls) {
			expect(new Headers(options?.headers).get('cookie')).toBe('tdt_session=test-session');
		}
	});

	it('does not send a mutation without a session', async () => {
		const e = event('POST', 'http://localhost:5173', '');
		await expect(POST(e)).rejects.toMatchObject({ status: 401 });
		expect(e.fetch).not.toHaveBeenCalled();
	});
});
