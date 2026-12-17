import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { handle } from './hooks.server.js';

let dir = '';

beforeEach(async () => {
	dir = await mkdtemp(join(tmpdir(), 'tdt-web-span-'));
	process.env.TDT_TELEMETRY_DIR = dir;
	delete process.env.TDT_TELEMETRY;
});

afterEach(async () => {
	delete process.env.TDT_TELEMETRY_DIR;
	delete process.env.TDT_TELEMETRY;
	if (dir) await rm(dir, { recursive: true, force: true });
});

function event(options: { routeId?: string | null; pathname?: string } = {}) {
	const url = new URL(`https://paper.test${options.pathname ?? '/papers/private-slug/editions/42'}`);
	return {
		route: { id: options.routeId === undefined ? '/papers/[slug]/editions/[number]' : options.routeId },
		url,
		request: new Request(url),
		locals: {},
		params: { slug: 'private-slug', number: '42' },
		fetch: globalThis.fetch
	};
}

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

	it('writes nothing when telemetry is off', async () => {
		process.env.TDT_TELEMETRY = 'false';
		const resolve = async () => new Response('ok', { status: 200 });
		await handle({
			event: event() as unknown as Parameters<typeof handle>[0]['event'],
			resolve: resolve as unknown as Parameters<typeof handle>[0]['resolve']
		});
		await expect(readFile(join(dir, 'web_spans.jsonl'), 'utf8')).rejects.toThrow();
	});
});

