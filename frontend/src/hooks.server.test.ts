import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { handle } from './hooks.server';
import { EDITION_HTML_CACHE_CONTROL, etagFor } from './lib/server/httpCache';

let dir = '';

beforeEach(async () => {
	dir = await mkdtemp(join(tmpdir(), 'tdt-web-span-'));
	process.env.TDT_TELEMETRY_DIR = dir;
	delete process.env.TDT_LOCAL_TELEMETRY;
	delete process.env.ENVIRONMENT;
});

afterEach(async () => {
	delete process.env.TDT_TELEMETRY_DIR;
	delete process.env.TDT_LOCAL_TELEMETRY;
	delete process.env.ENVIRONMENT;
	if (dir) await rm(dir, { recursive: true, force: true });
});

function event(options: { routeId?: string | null; pathname?: string } = {}) {
	const url = new URL('https://paper.test' + (options.pathname ?? '/papers/private-slug/editions/42'));
	return {
		route: {
			id: options.routeId === undefined ? '/papers/[slug]/editions/[number]' : options.routeId
		},
		url,
		request: new Request(url),
		locals: {},
		params: { slug: 'private-slug', number: '42' },
		fetch: globalThis.fetch
	};
}

const EDITION_ROUTE = '/papers/[slug]/editions/[number]';
const HTML = `<!doctype html><html><body>${'<p>paper</p>'.repeat(200)}</body></html>`;

function call(
	options: {
		routeId?: string | null;
		headers?: Record<string, string>;
		body?: string;
		contentType?: string;
		etag?: string;
	} = {}
) {
	const url = new URL('https://paper.test/papers/demo/editions/42');
	const request = new Request(url, { headers: options.headers ?? { 'accept-encoding': 'gzip' } });
	const response = new Response(options.body ?? HTML, {
		status: 200,
		headers: {
			'content-type': options.contentType ?? 'text/html; charset=utf-8',
			...(options.etag ? { etag: options.etag } : {})
		}
	});
	const event = { request, route: { id: options.routeId ?? EDITION_ROUTE }, url };
	return handle({
		event: event as unknown as Parameters<typeof handle>[0]['event'],
		resolve: async () => response
	});
}

describe('the read path hook: compression, ETag and cache policy (read-path-1)', () => {
	it('gzips SSR HTML when the reader accepts gzip, keeps an ETag over the sent bytes', async () => {
		const response = await call({ etag: '"render"' });

		expect(response.headers.get('content-encoding')).toBe('gzip');
		expect(response.headers.get('content-type')).toContain('text/html');
		const compressed = new Uint8Array(await response.arrayBuffer());
		expect(new TextDecoder().decode(gunzipSync(compressed))).toBe(HTML);
		expect(response.headers.get('etag')).toBe(etagFor(compressed));
		expect(response.headers.get('etag')).not.toBe('"render"');
		expect(response.headers.get('vary')?.toLowerCase()).toContain('accept-encoding');
	});

	it('gives the edition HTML a private, revalidating cache policy', async () => {
		const response = await call();

		expect(response.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
		expect(response.headers.get('cache-control')).toContain('private');
	});

	it('leaves other routes without the edition cache policy', async () => {
		const response = await call({ routeId: '/login' });

		expect(response.headers.get('cache-control')).toBeNull();
		expect(response.headers.get('content-encoding')).toBe('gzip');
	});

	it('answers 304 for a comma list or * in If-None-Match (weak comparison)', async () => {
		const first = await call();
		const etag = first.headers.get('etag')!;

		for (const header of [`"other", ${etag}`, '*']) {
			const conditional = await call({
				headers: { 'accept-encoding': 'gzip', 'if-none-match': header }
			});
			expect(conditional.status).toBe(304);
			expect(conditional.headers.get('etag')).toBe(etag);
			expect(conditional.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
			expect(conditional.headers.get('vary')?.toLowerCase()).toContain('accept-encoding');
			expect(await conditional.text()).toBe('');
		}

		const stale = await call({
			headers: { 'accept-encoding': 'gzip', 'if-none-match': '"stale"' }
		});
		expect(stale.status).toBe(200);
	});

	it('gives the gzip and identity HTML different strong ETags (different bytes)', async () => {
		const gzip = await call();
		const identity = await call({ headers: { 'accept-encoding': 'identity' } });

		expect(gzip.headers.get('etag')).not.toBe(identity.headers.get('etag'));
		expect(gzip.headers.get('etag')).not.toMatch(/^W\//);
		expect(identity.headers.get('etag')).not.toMatch(/^W\//);
	});

	it('serves identity HTML with an ETag when the reader refuses gzip', async () => {
		const response = await call({ headers: { 'accept-encoding': 'identity' } });

		expect(response.headers.get('content-encoding')).toBeNull();
		expect(await response.text()).toBe(HTML);
		expect(response.headers.get('etag')).toBe(etagFor(HTML));
		expect(response.headers.get('cache-control')).toBe(EDITION_HTML_CACHE_CONTROL);
	});

	it('gives a no-store page no ETag and never answers a conditional 304', async () => {
		const request = new Request('https://paper.test/papers/demo/editions/42/replay', {
			headers: { 'accept-encoding': 'gzip', 'if-none-match': '*' }
		});
		const response = await handle({
			event: {
				request,
				route: { id: '/papers/[slug]/editions/[number]/replay' },
				url: new URL(request.url)
			} as unknown as Parameters<typeof handle>[0]['event'],
			resolve: async () =>
				new Response(HTML, {
					status: 200,
					headers: {
						'content-type': 'text/html; charset=utf-8',
						'cache-control': 'private, no-store'
					}
				})
		});
		expect(response.status).toBe(200);
		expect(response.headers.get('cache-control')).toBe('private, no-store');
		expect(response.headers.get('etag')).toBeNull();

		const missing = await handle({
			event: {
				request: new Request('https://paper.test/papers/demo/editions/42/replay'),
				route: { id: '/papers/[slug]/editions/[number]/replay' },
				url: new URL('https://paper.test/papers/demo/editions/42/replay')
			} as unknown as Parameters<typeof handle>[0]['event'],
			resolve: async () =>
				new Response('missing', {
					status: 404,
					headers: {
						'content-type': 'text/html; charset=utf-8',
						'cache-control': 'private, no-store',
						etag: '"svelte-error"'
					}
				})
		});
		expect(missing.status).toBe(404);
		expect(missing.headers.get('cache-control')).toBe('private, no-store');
		expect(missing.headers.get('etag')).toBeNull();
	});

	it('does not touch JSON responses', async () => {
		const response = await call({
			routeId: '/api/editions/[id]/plan/[frame]',
			body: '{"pages":[]}',
			contentType: 'application/json'
		});

		expect(response.headers.get('content-encoding')).toBeNull();
		expect(response.headers.get('cache-control')).toBeNull();
		expect(await response.text()).toBe('{"pages":[]}');
	});
});

describe('SvelteKit web span (open-edition eval row)', () => {
	it('writes a route-template span with ms and outcome, never URL params', async () => {
		const resolve = async () => new Response('ok', { status: 200 });
		const response = await handle({
			event: event() as unknown as Parameters<typeof handle>[0]['event'],
			resolve: resolve as unknown as Parameters<typeof handle>[0]['resolve']
		});
		expect(response.status).toBe(200);
		const text = await readFile(join(dir, 'web_spans.jsonl'), 'utf8');
		const lines = text.trim().split('\n');
		expect(lines).toHaveLength(1);
		const row = JSON.parse(lines[0]);
		expect(row.route).toBe('/papers/[slug]/editions/[number]');
		expect(row.method).toBe('GET');
		expect(typeof row.duration_ms).toBe('number');
		expect(row.duration_ms).toBeGreaterThanOrEqual(0);
		expect(row.outcome).toBe('ok');
		expect(row.status).toBe(200);
		expect(text).not.toContain('private-slug');
		expect(text).not.toContain('/editions/42');
	});

	it('records an error outcome for a failed response and unmatched routes by template', async () => {
		const resolve = async () => new Response('missing', { status: 404 });
		await handle({
			event: event({ routeId: null, pathname: '/papers/private-slug/editions/42' }) as unknown as Parameters<typeof handle>[0]['event'],
			resolve: resolve as unknown as Parameters<typeof handle>[0]['resolve']
		});
		const row = JSON.parse((await readFile(join(dir, 'web_spans.jsonl'), 'utf8')).trim());
		expect(row.route).toBe('/{unmatched}');
		expect(row.outcome).toBe('error');
		expect(row.status).toBe(404);
	});

	it('records the API plan proxy route by template', async () => {
		const url = new URL('https://paper.test/api/editions/abc/plan/a4');
		const resolve = async () => new Response('{}', { status: 200 });
		await handle({
			event: {
				route: { id: '/api/editions/[id]/plan/[frame]' },
				url,
				request: new Request(url),
				locals: {},
				params: { id: 'abc', frame: 'a4' },
				fetch: globalThis.fetch
			} as unknown as Parameters<typeof handle>[0]['event'],
			resolve: resolve as unknown as Parameters<typeof handle>[0]['resolve']
		});
		const row = JSON.parse((await readFile(join(dir, 'web_spans.jsonl'), 'utf8')).trim());
		expect(row.route).toBe('/api/editions/[id]/plan/[frame]');
		expect(row.outcome).toBe('ok');
	});

	const spanWritten = async () =>
		readFile(join(dir, 'web_spans.jsonl'), 'utf8').then(
			() => true,
			() => false
		);

	const requestOnce = async () => {
		const resolve = async () => new Response('ok', { status: 200 });
		await handle({
			event: event() as unknown as Parameters<typeof handle>[0]['event'],
			resolve: resolve as unknown as Parameters<typeof handle>[0]['resolve']
		});
	};

	it('writes nothing in production when the switch is unset', async () => {
		process.env.ENVIRONMENT = 'production';
		await requestOnce();
		expect(await spanWritten()).toBe(false);
	});

	it.each([undefined, 'development', 'test'])(
		'writes spans by default when ENVIRONMENT is %s',
		async (environment) => {
			if (environment !== undefined) process.env.ENVIRONMENT = environment;
			await requestOnce();
			expect(await spanWritten()).toBe(true);
		}
	);

	it('writes spans in production when TDT_LOCAL_TELEMETRY opts in', async () => {
		process.env.ENVIRONMENT = 'production';
		process.env.TDT_LOCAL_TELEMETRY = 'true';
		await requestOnce();
		expect(await spanWritten()).toBe(true);
	});

	const OFF_TOKENS = ['false', 'False', 'FALSE', '0', 'off', 'OFF', 'no', 'f', 'n'];
	const ON_TOKENS = ['true', 'True', 'TRUE', '1', 'on', 'ON', 'yes', 't', 'y'];

	it.each(OFF_TOKENS.map((token) => [token] as const))(
		'writes nothing when TDT_LOCAL_TELEMETRY=%s turns telemetry off',
		async (token) => {
			process.env.TDT_LOCAL_TELEMETRY = token;
			await requestOnce();
			expect(await spanWritten()).toBe(false);
		}
	);

	it.each(ON_TOKENS.map((token) => [token] as const))(
		'writes spans when TDT_LOCAL_TELEMETRY=%s opts in under production',
		async (token) => {
			process.env.ENVIRONMENT = 'production';
			process.env.TDT_LOCAL_TELEMETRY = token;
			await requestOnce();
			expect(await spanWritten()).toBe(true);
		}
	);
});

