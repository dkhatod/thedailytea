import { describe, expect, it, vi } from 'vitest';
import { POST } from './+server';
import { DELETE } from './[itemId]/+server';

const EDITION = '00000000-0000-4000-8000-0000000000e1';
const ITEM = '00000000-0000-4000-8000-0000000000a1';
const OTHER = '00000000-0000-4000-8000-0000000000e2';

function event(body: unknown, options: { method?: string; session?: string; id?: string; itemId?: string } = {}) {
	const url = new URL('https://paper.test/api/editions/reads');
	return {
		params: { id: options.id ?? EDITION, itemId: options.itemId ?? ITEM },
		url,
		request: new Request(url, {
			method: options.method ?? 'POST',
			headers: { origin: 'https://paper.test', 'content-type': 'application/json' },
			...(options.method === 'DELETE' ? {} : { body: JSON.stringify(body) })
		}),
		cookies: { get: () => ('session' in options ? options.session : 'session-token') },
		fetch: vi
			.fn<typeof globalThis.fetch>()
			.mockResolvedValue(
				new Response('{"code":"unavailable"}', {
					status: 503,
					headers: { 'content-type': 'application/problem+json' }
				})
			)
	} as unknown as Parameters<typeof POST>[0];
}

/** One stub event. The two routes' `$types` differ only in which params they name. */
type Event = Parameters<typeof POST>[0];

function asForgetEvent(stub: Event): Parameters<typeof DELETE>[0] {
	return stub as unknown as Parameters<typeof DELETE>[0];
}

describe('the outcome writer proxy (ADR-0096 §3c)', () => {
	it('posts the open as the signed-in reader, on the API path the edition names', async () => {
		const request = event({ item_id: ITEM });
		vi.mocked(request.fetch).mockResolvedValue(new Response(null, { status: 204 }));

		const response = await POST(request);

		expect(response.status).toBe(204);
		expect(await response.text()).toBe('');
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/reads`,
			expect.objectContaining({
				method: 'POST',
				body: JSON.stringify({ item_id: ITEM }),
				headers: expect.objectContaining({
					cookie: 'tdt_session=session-token',
					origin: 'https://paper.test',
					'x-forwarded-host': 'paper.test'
				})
			})
		);
	});

	it("preserves the API's 404 for another reader's edition instead of claiming success", async () => {
		const request = event({ item_id: ITEM });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response('{"code":"not_found"}', {
				status: 404,
				headers: { 'content-type': 'application/problem+json' }
			})
		);

		const response = await POST(request);

		expect(response.status).toBe(404);
		expect(await response.json()).toEqual({ code: 'not_found' });
		expect(response.headers.get('cache-control')).toBe('private, no-store');
	});

	it("preserves the API's own refusal of an id it does not accept", async () => {
		// The API owns what a valid id is; a proxy that re-decided would be a second answer.
		const request = event({ item_id: 'one-story' });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response('{"code":"validation_error"}', {
				status: 422,
				headers: { 'content-type': 'application/problem+json' }
			})
		);

		const response = await POST(request);

		expect(response.status).toBe(422);
		expect(await response.json()).toEqual({ code: 'validation_error' });
	});

	it('refuses an anonymous request without asking the API', async () => {
		const request = event({ item_id: ITEM }, { session: undefined });

		await expect(POST(request)).rejects.toMatchObject({ status: 401 });
		expect(request.fetch).not.toHaveBeenCalled();
	});

	it('refuses a body that names no item without asking the API', async () => {
		const request = event({});

		await expect(POST(request)).rejects.toMatchObject({ status: 400 });
		expect(request.fetch).not.toHaveBeenCalled();
	});

	it('reports a transport failure without exposing the exception', async () => {
		const request = event({ item_id: ITEM });
		vi.mocked(request.fetch).mockRejectedValue(new Error('private transport details'));

		const response = await POST(request);

		expect(response.status).toBe(503);
		expect(await response.text()).not.toContain('private transport');
	});
});

describe('the forget-one-open proxy (ADR-0096 §4)', () => {
	it('deletes the row at the API path the two ids name', async () => {
		const request = event(null, { method: 'DELETE' });
		vi.mocked(request.fetch).mockResolvedValue(new Response(null, { status: 204 }));

		const response = await DELETE(asForgetEvent(request));

		expect(response.status).toBe(204);
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/reads/${ITEM}`,
			expect.objectContaining({
				method: 'DELETE',
				headers: expect.objectContaining({ cookie: 'tdt_session=session-token' })
			})
		);
	});

	it('preserves an upstream 404 rather than reporting a deletion that did not happen', async () => {
		const request = event(null, { method: 'DELETE', id: OTHER });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response('{"code":"not_found"}', {
				status: 404,
				headers: { 'content-type': 'application/problem+json' }
			})
		);

		const response = await DELETE(asForgetEvent(request));

		expect(response.status).toBe(404);
		expect(await response.json()).toEqual({ code: 'not_found' });
	});

	it('refuses an anonymous request', async () => {
		const request = event(null, { method: 'DELETE', session: undefined });

	await expect(DELETE(asForgetEvent(request))).rejects.toMatchObject({
			status: 401
		});
	});
});
