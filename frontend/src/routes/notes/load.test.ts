import { describe, expect, it, vi } from 'vitest';
import { isRedirect } from '@sveltejs/kit';
import { load } from './+page.server';
import { accountAppearance, defaultView, toPayload } from '../../lib/notes/preferences';

const prefs = { user_id: 'own-user', saved: true, preferences: { ...toPayload(accountAppearance(defaultView())), theme: 'night' } };
const notes = [{ id: 'note-1', title: 'A real note', body: 'Writing', properties: [] }];

function event(preferences: Response, noteResponse = new Response(JSON.stringify({ items: notes })), session: string | undefined = 'session') {
	const url = new URL('https://paper.test/notes');
	return {
		url, request: new Request(url), cookies: { get: () => session }, setHeaders: vi.fn(),
		fetch: vi.fn(async (input: RequestInfo | URL) => new URL(String(input)).pathname === '/v1/notebook/prefs' ? preferences : noteResponse)
	} as unknown as Parameters<typeof load>[0];
}

describe('the account notebook server load', () => {
	it('renders from account appearance and real notes on the first paint', async () => {
		const request = event(new Response(JSON.stringify(prefs)));
		const result = await load(request);
		expect(result).toMatchObject({ notes, problem: null, preferences: { userId: 'own-user', saved: true, appearance: { theme: 'night' } } });
		expect(request.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
	});

	it('does not call an unavailable preference endpoint an absent saved row', async () => {
		for (const response of [new Response(null, { status: 503 }), new Response('{}')]) {
			const result = await load(event(response));
			expect(result).toMatchObject({ notes, problem: null, preferences: null });
		}
	});

	it('still loads appearance when the notes endpoint fails', async () => {
		expect(await load(event(new Response(JSON.stringify(prefs)), new Response(null, { status: 503 })))).toMatchObject({ notes: [], preferences: { appearance: { theme: 'night' } } });
	});

	it('redirects an expired account session instead of displaying disconnected settings', async () => {
		let failure: unknown;
		try { await load(event(new Response(null, { status: 401 }))); } catch (error) { failure = error; }
		expect(isRedirect(failure)).toBe(true);
	});
});
