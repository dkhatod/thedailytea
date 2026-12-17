import { describe, expect, it, vi } from 'vitest';
import { GET } from './+server';

const EDITION = '00000000-0000-4000-8000-0000000000e1';
const CACHE = 'private, max-age=31536000, immutable';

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

describe('the reader page-plan proxy (ADR-0196)', () => {
	it('streams the publish-time gzip bytes with Content-Encoding, ETag and the immutable cache', async () => {
		const packed = new Uint8Array([31, 139, 8, 0]);
		const request = event({ acceptEncoding: 'br, gzip', page: '1', ifNoneMatch: '"g"' });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response(packed, {
				status: 200,
				headers: { 'x-plan-encoding': 'gzip', etag: '"g"', 'content-type': 'application/octet-stream' }
			})
		);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(packed);
		expect(response.headers.get('content-encoding')).toBe('gzip');
		expect(response.headers.get('content-type')).toBe('application/json; charset=utf-8');
		expect(response.headers.get('etag')).toBe('"g"');
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(response.headers.get('vary')).toBe('accept-encoding');
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&page=1&encoding=gzip`,
			expect.objectContaining({
				method: 'GET',
				headers: expect.objectContaining({
					cookie: 'tdt_session=session-token',
					'x-forwarded-host': 'paper.test',
					'if-none-match': '"g"'
				})
			})
		);
	});

	it('answers canonical JSON with its own ETag when the browser does not accept gzip', async () => {
		const body = '{"frame_id":"a4","pages":[]}';
		const request = event({ acceptEncoding: 'identity' });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response(body, {
				status: 200,
				headers: { 'x-plan-encoding': 'identity', etag: '"j"' }
			})
		);

		const response = await GET(request as never);

		expect(response.status).toBe(200);
		expect(await response.text()).toBe(body);
		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('etag')).toBe('"j"');
		expect(response.headers.get('cache-control')).toBe(CACHE);
		expect(request.fetch).toHaveBeenCalledWith(
			`http://localhost:8000/v1/editions/${EDITION}/plan/wire?frame=a4&encoding=identity`,
			expect.objectContaining({ method: 'GET' })
		);
	});

	it('passes the API 304 through with its ETag and no body', async () => {
		const request = event({ acceptEncoding: 'gzip', ifNoneMatch: '"g"' });
		vi.mocked(request.fetch).mockResolvedValue(
			new Response(null, { status: 304, headers: { etag: '"g"', 'x-plan-encoding': 'gzip' } })
		);

		const response = await GET(request as never);

		expect(response.status).toBe(304);
		expect(await response.text()).toBe('');
		expect(response.headers.get('etag')).toBe('"g"');
		expect(response.headers.get('cache-control')).toBe(CACHE);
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
