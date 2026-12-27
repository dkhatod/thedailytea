import { describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const EDITION = '00000000-0000-4000-8000-000000000123';
const DIGEST = 'a'.repeat(64);

function event(edition = EDITION, digest = DIGEST) {
	const url = new URL(`https://paper.test/api/editions/${edition}/pictures/${digest}`);
	return {
		params: { id: edition, digest },
		url,
		request: new Request(url, { method: 'GET' }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof globalThis.fetch>()
	} as unknown as Parameters<typeof GET>[0];
}

describe('the edition-bound picture proxy', () => {
	it('streams stored rendition bytes from the edition route with the session', async () => {
		const request = event();
		vi.mocked(request.fetch).mockResolvedValue(
			new Response(new Uint8Array([1, 2, 3]), {
				status: 200,
				headers: {
					'content-type': 'image/webp',
					'cache-control': 'private, max-age=31536000, immutable',
					etag: `"${DIGEST}"`
				}
			})
		);
		const response = await GET(request as never);
		expect(response.status).toBe(200);
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(new Uint8Array([1, 2, 3]));
		expect(response.headers.get('content-type')).toBe('image/webp');
		expect(response.headers.get('etag')).toBe(`"${DIGEST}"`);
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/pictures/${DIGEST}`,
			expect.objectContaining({
				headers: expect.objectContaining({ cookie: 'tdt_session=session-token' })
			})
		);
	});

	it('rejects a malformed edition or rendition digest before proxying', async () => {
		for (const request of [
			event('not-an-edition'),
			event(EDITION, '../secret.webp'),
			event(EDITION, `${DIGEST}.png`)
		]) {
			await expect(Promise.resolve().then(() => GET(request as never))).rejects.toMatchObject({
				status: 400
			});
			expect(request.fetch).not.toHaveBeenCalled();
		}
	});

	it('keeps the refusals opaque and never substitutes a source url', async () => {
		const request = event();
		vi.mocked(request.fetch).mockResolvedValue(new Response(null, { status: 404 }));
		await expect(GET(request as never)).rejects.toMatchObject({ status: 404 });
		expect(request.fetch).toHaveBeenCalledTimes(1);
	});
});
