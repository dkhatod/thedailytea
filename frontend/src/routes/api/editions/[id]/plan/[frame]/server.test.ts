import { createHash } from 'node:crypto';
import { gzipSync } from 'node:zlib';
import { describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const EDITION = '00000000-0000-4000-8000-0000000000e1';
const CACHE = 'private, max-age=31536000, immutable';
const JSON_BODY = '{"frame_id":"a4","pages":[]}';
const PACKED = new Uint8Array(gzipSync(JSON_BODY));
const PACKED_TAG = `"${createHash('sha256').update(PACKED).digest('hex')}"`;
const IDENTITY_TAG = `"${createHash('sha256').update(JSON_BODY).digest('hex')}"`;


function event(options: {
	frame?: string;
	page?: string;
	acceptEncoding?: string;
	ifNoneMatch?: string;
} = {}) {
	const params = new URLSearchParams();
	if (options.page !== undefined) params.set('page', options.page);
	const url = new URL(
		`https://paper.test/api/editions/${EDITION}/plan/${options.frame ?? 'a4'}${
			params.size ? `?${params}` : ''
		}`
	);
	const headers = new Headers();
	if (options.acceptEncoding !== undefined) headers.set('accept-encoding', options.acceptEncoding);
	if (options.ifNoneMatch !== undefined) headers.set('if-none-match', options.ifNoneMatch);
	return {
		params: { id: EDITION, frame: options.frame ?? 'a4' },
		url,
		request: new Request(url, { method: 'GET', headers }),
		cookies: { get: () => 'session-token' },
		fetch: vi.fn<typeof globalThis.fetch>()
	} as unknown as Parameters<typeof GET>[0];
}

/** The API's wire answer: strong per-encoding ETags and a bodiless 304 on a list or `*`. */
async function answerWire(
	input: string | Request | URL,
	init?: RequestInit
): Promise<Response> {
	const parsed = new URL(
		input instanceof Request ? input.url : input instanceof URL ? input.href : input
	);
	const gzip = parsed.searchParams.get('encoding') === 'gzip';
	const etag = gzip ? PACKED_TAG : IDENTITY_TAG;
	const incoming = new Headers(init?.headers).get('if-none-match');
	const matches =
		incoming !== null &&
		incoming.split(',').some((raw) => {
			const tag = raw.trim();
			return tag === '*' || tag === etag;
		});
	if (matches) {
		return new Response(null, {
			status: 304,
			headers: { etag, 'x-plan-encoding': gzip ? 'gzip' : 'identity' }
		});
	}
	return new Response(gzip ? PACKED : JSON_BODY, {
		status: 200,
		headers: {
			etag,
			'x-plan-encoding': gzip ? 'gzip' : 'identity',
			'content-type': gzip ? 'application/gzip' : 'application/json'
		}
	});
}

describe('the reader page-plan proxy (ADR-0197)', () => {
	it('streams the publish-time gzip bytes with Content-Encoding, ETag and the immutable cache', async () => {
		const request = event({ acceptEncoding: 'br, gzip', page: '1', ifNoneMatch: '"stale"' });
		vi.mocked(request.fetch).mockImplementation(answerWire);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(PACKED);
		expect(response.headers.get('content-length')).toBe(String(PACKED.byteLength));
		expect(response.headers.get('content-encoding')).toBe('gzip');
		expect(response.headers.get('content-type')).toBe('application/json; charset=utf-8');
		expect(response.headers.get('etag')).toBe(PACKED_TAG);
		expect(response.headers.get('etag')?.startsWith('W/')).toBe(false);
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(response.headers.get('vary')).toBe('accept-encoding');
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&page=1&encoding=gzip`,
			expect.objectContaining({
				method: 'GET',
				headers: expect.objectContaining({
					cookie: 'tdt_session=session-token',
					'x-forwarded-host': 'paper.test',
					'accept-encoding': 'identity',
					'if-none-match': '"stale"'
				})
			})
		);
	});

	it('answers canonical JSON with its own strong ETag when the browser does not accept gzip', async () => {
		const request = event({ acceptEncoding: 'identity' });
		vi.mocked(request.fetch).mockImplementation(answerWire);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(await response.text()).toBe(JSON_BODY);
		expect(response.headers.get('content-length')).toBe(String(JSON_BODY.length));
		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('etag')).toBe(IDENTITY_TAG);
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=identity`,
			expect.objectContaining({ method: 'GET' })
		);
	});

	it('treats gzip;q=0 as identity', async () => {
		const request = event({ acceptEncoding: 'gzip;q=0, br' });
		vi.mocked(request.fetch).mockImplementation(answerWire);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(response.headers.get('content-encoding')).toBeNull();
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=identity`,
			expect.anything()
		);
	});

	it('keeps distinct strong per-encoding ETags: the gzip tag is not the identity tag', async () => {
		const gzipRequest = event({ acceptEncoding: 'gzip' });
		vi.mocked(gzipRequest.fetch).mockImplementation(answerWire);
		const identityRequest = event({ acceptEncoding: 'identity' });
		vi.mocked(identityRequest.fetch).mockImplementation(answerWire);

		const gzip = await GET(gzipRequest as never);
		const identity = await GET(identityRequest as never);

		expect(gzip.headers.get('etag')).toBe(PACKED_TAG);
		expect(identity.headers.get('etag')).toBe(IDENTITY_TAG);
		expect(gzip.headers.get('etag')).not.toBe(identity.headers.get('etag'));
	});

	it('passes the API 304 for a matching tag, a list and * through as a bodiless 304', async () => {
		for (const ifNoneMatch of [PACKED_TAG, `"other", ${PACKED_TAG}`, '*']) {
			const request = event({ acceptEncoding: 'gzip', ifNoneMatch });
			vi.mocked(request.fetch).mockImplementation(answerWire);

			const response = await GET(request as never);

			expect(response.status, ifNoneMatch).toBe(304);
			expect(await response.text()).toBe('');
			expect(response.headers.get('etag')).toBe(PACKED_TAG);
			expect(response.headers.get('cache-control')).toBe(CACHE);
			expect(response.headers.get('vary')).toBe('accept-encoding');
			expect(response.headers.get('content-encoding')).toBeNull();
			expect(request.fetch).toHaveBeenCalledWith(
				`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=gzip`,
				expect.objectContaining({
					headers: expect.objectContaining({ 'if-none-match': ifNoneMatch })
				})
			);
		}
	});

	it('refuses a bad frame or page before calling the API', async () => {
		const badFrame = event({ frame: 'A4/whole' });
		const badFrameResponse = await GET(badFrame as never);
		expect(badFrameResponse.status).toBe(400);
		expect(badFrameResponse.headers.get('cache-control')).toBe('private, no-store');
		expect(badFrame.fetch).not.toHaveBeenCalled();
		for (const page of ['0', '-1', 'x', '1.5', '']) {
			const badPage = event({ page });
			const response = await GET(badPage as never);
			expect(response.status, page).toBe(400);
			expect(response.headers.get('cache-control')).toBe('private, no-store');
			expect(badPage.fetch).not.toHaveBeenCalled();
		}
	});

	it("keeps the API's 404 for another reader's edition and reports a broken API as 502", async () => {
		const missing = event({ acceptEncoding: 'gzip' });
		vi.mocked(missing.fetch).mockResolvedValue(
			new Response('{"code":"not_found"}', {
				status: 404,
				headers: { 'content-type': 'application/problem+json' }
			})
		);
		const missingResponse = await GET(missing as never);
		expect(missingResponse.status).toBe(404);
		expect(missingResponse.headers.get('cache-control')).toBe('private, no-store');

		const broken = event({ acceptEncoding: 'gzip' });
		vi.mocked(broken.fetch).mockResolvedValue(
			new Response('{"code":"unavailable"}', {
				status: 503,
				headers: { 'content-type': 'application/problem+json' }
			})
		);
		const brokenResponse = await GET(broken as never);
		expect(brokenResponse.status).toBe(502);
		expect(brokenResponse.headers.get('cache-control')).toBe('private, no-store');
	});

	it('never caches an empty upstream plan and answers a non-cacheable 502 instead', async () => {
		const empty = new Uint8Array(0);
		const emptyTag = `"${createHash('sha256').update(empty).digest('hex')}"`;
		for (const [acceptEncoding, upstream] of [
			[
				'gzip',
				{
					etag: emptyTag,
					'x-plan-encoding': 'gzip',
					'content-type': 'application/gzip'
				}
			],
			[
				'identity',
				{
					etag: emptyTag,
					'x-plan-encoding': 'identity',
					'content-type': 'application/json'
				}
			]
		] as const) {
			const request = event({ acceptEncoding, page: '1' });
			vi.mocked(request.fetch).mockResolvedValue(
				new Response(empty, { status: 200, headers: upstream })
			);

			const response = await GET(request as never);

			expect(response.status, acceptEncoding).toBe(502);
			expect(response.headers.get('cache-control')).toBe('private, no-store');
			expect(response.headers.get('etag')).toBeNull();
			expect(response.headers.get('content-encoding')).toBeNull();
		}
	});

	it('answers a non-cacheable 502 for an aborted stream, mismatched ETag or wrong encoding', async () => {
		const aborted = event({ acceptEncoding: 'gzip', page: '1' });
		vi.mocked(aborted.fetch).mockResolvedValue(
			new Response(
				new ReadableStream<Uint8Array>({
					start(controller) {
						controller.enqueue(PACKED);
						controller.error(new Error('upstream aborted'));
					}
				}),
				{
					status: 200,
					headers: {
						etag: PACKED_TAG,
						'x-plan-encoding': 'gzip',
						'content-type': 'application/gzip'
					}
				}
			)
		);
		const abortedResponse = await GET(aborted as never);
		expect(abortedResponse.status).toBe(502);
		expect(abortedResponse.headers.get('cache-control')).toBe('private, no-store');

		const wrongTag = event({ acceptEncoding: 'identity', page: '1' });
		vi.mocked(wrongTag.fetch).mockResolvedValue(
			new Response(JSON_BODY, {
				status: 200,
				headers: {
					etag: '"not-these-bytes"',
					'x-plan-encoding': 'identity',
					'content-type': 'application/json'
				}
			})
		);
		const wrongTagResponse = await GET(wrongTag as never);
		expect(wrongTagResponse.status).toBe(502);
		expect(wrongTagResponse.headers.get('cache-control')).toBe('private, no-store');

		const wrongEncoding = event({ acceptEncoding: 'gzip', page: '1' });
		vi.mocked(wrongEncoding.fetch).mockResolvedValue(
			new Response(JSON_BODY, {
				status: 200,
				headers: {
					etag: IDENTITY_TAG,
					'x-plan-encoding': 'identity',
					'content-type': 'application/json'
				}
			})
		);
		const wrongEncodingResponse = await GET(wrongEncoding as never);
		expect(wrongEncodingResponse.status).toBe(502);
		expect(wrongEncodingResponse.headers.get('cache-control')).toBe('private, no-store');
	});

	it('passes a restored edition raw gzip, identity and each own ETag through with conditional 304 and wrong-frame 404', async () => {
		const document = {
			edition_id: EDITION,
			frame_id: 'a4',
			page_count: 3,
			pages: [
				{ n: 1, role: 'lead', section: 'read', primitives: [] },
				{ n: 2, role: 'continuation', section: 'read', primitives: [] }
			],
			reading_order: [
				{ index: 0, page_n: 1 },
				{ index: 1, page_n: 2 }
			],
			schema_version: '14'
		};
		const identity = new TextEncoder().encode(JSON.stringify(document));
		const gzip = gzipSync(identity);
		const gzipTag = `"${createHash('sha256').update(gzip).digest('hex')}"`;
		const identityTag = `"${createHash('sha256').update(identity).digest('hex')}"`;
		const restored = vi.fn<typeof globalThis.fetch>(async (input, init) => {
			const url = new URL(
				input instanceof Request ? input.url : input instanceof URL ? input.href : input
			);
			if (url.searchParams.get('frame') !== 'a4') {
				return new Response('{"code":"not_found"}', {
					status: 404,
					headers: { 'content-type': 'application/problem+json' }
				});
			}
			const isGzip = url.searchParams.get('encoding') === 'gzip';
			const tag = isGzip ? gzipTag : identityTag;
			const incoming = new Headers(init?.headers).get('if-none-match');
			if (incoming === tag) {
				return new Response(null, { status: 304, headers: { etag: tag } });
			}
			return new Response(isGzip ? gzip : identity, {
				status: 200,
				headers: {
					etag: tag,
					'x-plan-encoding': isGzip ? 'gzip' : 'identity',
					'content-type': isGzip ? 'application/gzip' : 'application/json'
				}
			});
		});
		const gzipRequest = event({ frame: 'a4', page: '2', acceptEncoding: 'gzip' });
		vi.mocked(gzipRequest.fetch).mockImplementation(restored);
		const gzipResponse = await GET(gzipRequest as never);
		expect(gzipResponse.status).toBe(200);
		expect(new Uint8Array(await gzipResponse.arrayBuffer())).toEqual(new Uint8Array(gzip));
		expect(gzipResponse.headers.get('content-encoding')).toBe('gzip');
		expect(gzipResponse.headers.get('etag')).toBe(gzipTag);
		expect(gzipResponse.headers.get('content-length')).toBe(String(gzip.byteLength));

		const identityRequest = event({ frame: 'a4', page: '2', acceptEncoding: 'identity' });
		vi.mocked(identityRequest.fetch).mockImplementation(restored);
		const identityResponse = await GET(identityRequest as never);
		expect(identityResponse.status).toBe(200);
		expect(await identityResponse.text()).toBe(JSON.stringify(document));
		expect(identityResponse.headers.get('etag')).toBe(identityTag);
		expect(identityResponse.headers.get('content-encoding')).toBeNull();
		expect(gzipTag).not.toBe(identityTag);

		const cachedRequest = event({
			frame: 'a4',
			page: '2',
			acceptEncoding: 'gzip',
			ifNoneMatch: gzipTag
		});
		vi.mocked(cachedRequest.fetch).mockImplementation(restored);
		const cached = await GET(cachedRequest as never);
		expect(cached.status).toBe(304);
		expect(await cached.text()).toBe('');
		expect(cached.headers.get('etag')).toBe(gzipTag);

		const wrongFrame = event({ frame: 'tall', acceptEncoding: 'gzip' });
		vi.mocked(wrongFrame.fetch).mockImplementation(restored);
		const wrongFrameResponse = await GET(wrongFrame as never);
		expect(wrongFrameResponse.status).toBe(404);
		expect(wrongFrameResponse.headers.get('cache-control')).toBe('private, no-store');
	});
});
