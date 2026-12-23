import { describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const EDITION = '00000000-0000-4000-8000-0000000000e1';
const CACHE = 'private, max-age=31536000, immutable';
const PACKED_BR = new Uint8Array([0x8b, 0x02, 0x80]);
const PACKED_GZIP = new Uint8Array([31, 139, 8, 0]);
const JSON_BODY = '{"frame_id":"a4","pages":[]}';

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
	const encoding = parsed.searchParams.get('encoding') ?? 'identity';
	const coded = encoding === 'br' || encoding === 'gzip';
	const etag = coded ? `"${encoding}-strong"` : '"identity-strong"';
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
			headers: { etag, 'x-plan-encoding': encoding }
		});
	}
	return new Response(coded ? (encoding === 'br' ? PACKED_BR : PACKED_GZIP) : JSON_BODY, {
		status: 200,
		headers: {
			etag,
			'x-plan-encoding': encoding,
			'content-type': coded
				? encoding === 'br'
					? 'application/octet-stream'
					: 'application/gzip'
				: 'application/json'
		}
	});
}

describe('the reader page-plan proxy (ADR-0197)', () => {
	it('streams the publish-time brotli bytes with Content-Encoding, ETag and the immutable cache', async () => {
		const request = event({ acceptEncoding: 'br, gzip', page: '1', ifNoneMatch: '"stale"' });
		vi.mocked(request.fetch).mockImplementation(answerWire);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(PACKED_BR);
		expect(response.headers.get('content-encoding')).toBe('br');
		expect(response.headers.get('content-type')).toBe('application/json; charset=utf-8');
		expect(response.headers.get('etag')).toBe('"br-strong"');
		expect(response.headers.get('etag')?.startsWith('W/')).toBe(false);
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(response.headers.get('vary')).toBe('accept-encoding');
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&page=1&encoding=br`,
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

	it('answers canonical JSON with its own strong ETag when the browser accepts no coding', async () => {
		const request = event({ acceptEncoding: 'identity' });
		vi.mocked(request.fetch).mockImplementation(answerWire);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(await response.text()).toBe(JSON_BODY);
		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('etag')).toBe('"identity-strong"');
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=identity`,
			expect.objectContaining({ method: 'GET' })
		);
	});

	it('treats gzip;q=0 as brotli when br is accepted and both q=0 as identity', async () => {
		const brotli = event({ acceptEncoding: 'gzip;q=0, br' });
		vi.mocked(brotli.fetch).mockImplementation(answerWire);
		const response = await GET(brotli as never);
		expect(response.status).toBe(200);
		expect(response.headers.get('content-encoding')).toBe('br');
		expect(brotli.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=br`,
			expect.anything()
		);
		const identity = event({ acceptEncoding: 'gzip;q=0, br;q=0' });
		vi.mocked(identity.fetch).mockImplementation(answerWire);
		const plain = await GET(identity as never);
		expect(plain.headers.get('content-encoding')).toBeNull();
		expect(identity.fetch).toHaveBeenCalledWith(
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

		expect(gzip.headers.get('etag')).toBe('"gzip-strong"');
		expect(identity.headers.get('etag')).toBe('"identity-strong"');
		expect(gzip.headers.get('etag')).not.toBe(identity.headers.get('etag'));
	});

	it('passes the API 304 for a matching tag, a list and * through as a bodiless 304', async () => {
		for (const ifNoneMatch of ['"gzip-strong"', '"other", "gzip-strong"', '*']) {
			const request = event({ acceptEncoding: 'gzip', ifNoneMatch });
			vi.mocked(request.fetch).mockImplementation(answerWire);

			const response = await GET(request as never);

			expect(response.status, ifNoneMatch).toBe(304);
			expect(await response.text()).toBe('');
			expect(response.headers.get('etag')).toBe('"gzip-strong"');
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
		await expect(GET(badFrame as never)).rejects.toMatchObject({ status: 400 });
		expect(badFrame.fetch).not.toHaveBeenCalled();
		for (const page of ['0', '-1', 'x', '1.5', '']) {
			const badPage = event({ page });
			await expect(GET(badPage as never)).rejects.toMatchObject({ status: 400 });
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
		await expect(GET(missing as never)).rejects.toMatchObject({ status: 404 });

		const broken = event({ acceptEncoding: 'gzip' });
		vi.mocked(broken.fetch).mockResolvedValue(
			new Response('{"code":"unavailable"}', {
				status: 503,
				headers: { 'content-type': 'application/problem+json' }
			})
		);
		await expect(GET(broken as never)).rejects.toMatchObject({ status: 502 });
	});
});
