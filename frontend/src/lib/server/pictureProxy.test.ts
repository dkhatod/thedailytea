import { describe, expect, it, vi } from 'vitest';
import { pictureProxy } from './pictureProxy';

const PATH = '/v1/items/00000000-0000-4000-8000-000000000001/picture?url=x&width=480';

interface ReaderOptions {
	answer: () => Response;
	ifNoneMatch?: string;
	token?: string | null;
}

function makeReader(options: ReaderOptions) {
	const headers = new Headers();
	if (options.ifNoneMatch) headers.set('if-none-match', options.ifNoneMatch);
	return {
		cookies: {
			get: (name: string) =>
				name === 'tdt_session'
					? options.token === null
						? undefined
						: (options.token ?? 'session-token')
					: undefined
		},
		request: new Request('https://paper.test/api/pictures/x/480', { headers }),
		fetch: vi.fn<typeof globalThis.fetch>(async () => options.answer())
	};
}

describe('pictureProxy', () => {
	it('forwards the backend revalidation header, ETag and conditional request instead of forcing immutable', async () => {
		const reader = makeReader({
			ifNoneMatch: '"sha-a"',
			answer: () =>
				new Response(new Uint8Array([1, 2]), {
					status: 200,
					headers: {
						'content-type': 'image/webp',
						'cache-control': 'private, no-cache',
						etag: '"sha-a"'
					}
				})
		});

		const response = await pictureProxy(reader, PATH);

		expect(response.status).toBe(200);
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(new Uint8Array([1, 2]));
		expect(response.headers.get('content-type')).toBe('image/webp');
		expect(response.headers.get('cache-control')).toBe('private, no-cache');
		expect(response.headers.get('cache-control')).not.toContain('immutable');
		expect(response.headers.get('etag')).toBe('"sha-a"');
		expect(reader.fetch).toHaveBeenCalledWith(
			expect.stringContaining(PATH),
			expect.objectContaining({
				headers: expect.objectContaining({
					cookie: 'tdt_session=session-token',
					'if-none-match': '"sha-a"'
				})
			})
		);
	});

	it('passes a 304 revalidation through with the validator and no body', async () => {
		const reader = makeReader({
			ifNoneMatch: '"sha-a"',
			answer: () =>
				new Response(null, {
					status: 304,
					headers: { etag: '"sha-a"', 'cache-control': 'private, no-cache' }
				})
		});

		const response = await pictureProxy(reader, PATH);

		expect(response.status).toBe(304);
		expect(await response.text()).toBe('');
		expect(response.headers.get('etag')).toBe('"sha-a"');
		expect(response.headers.get('cache-control')).toBe('private, no-cache');
	});

	it('keeps a digest-addressed cutout immutable when the backend sends it', async () => {
		const reader = makeReader({
			answer: () =>
				new Response(new Uint8Array([3]), {
					status: 200,
					headers: {
						'content-type': 'image/webp',
						'cache-control': 'private, max-age=31536000, immutable',
						etag: '"digest"'
					}
				})
		});

		const response = await pictureProxy(reader, '/v1/items/x/cutout?url=%2Fcutouts%2Fabc.webp');

		expect(response.status).toBe(200);
		expect(response.headers.get('cache-control')).toBe('private, max-age=31536000, immutable');
		expect(response.headers.get('etag')).toBe('"digest"');
	});

	it('keeps a missing or foreign picture a 404', async () => {
		const reader = makeReader({ answer: () => new Response(null, { status: 404 }) });

		await expect(pictureProxy(reader, PATH)).rejects.toMatchObject({ status: 404 });
	});

	it('does not fetch without a session', async () => {
		const reader = makeReader({ token: null, answer: () => new Response(null, { status: 200 }) });

		await expect(pictureProxy(reader, PATH)).rejects.toMatchObject({ status: 401 });
		expect(reader.fetch).not.toHaveBeenCalled();
	});
});
