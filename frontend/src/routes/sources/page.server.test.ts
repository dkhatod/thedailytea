import { beforeEach, describe, expect, it, vi } from 'vitest';
import { actions, load } from './+page.server';

const fetchMock = vi.hoisted(() => vi.fn());

vi.mock('../../lib/server/api', () => ({
	apiFetch: fetchMock,
	messageFor: (code: string) => `message:${code}`,
	postAuth: vi.fn()
}));

const SETTINGS = { id: 'src-1', config: { url: 'https://a.example' } };

function makeEvent(formData: FormData) {
	return {
		url: new URL('http://localhost/sources?settings=src-1'),
		request: new Request('http://localhost/sources', { method: 'POST', body: formData }),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof actions.save>[0];
}

beforeEach(() => {
	fetchMock.mockReset();
});

describe('scheduled compose status', () => {
	it('loads an unresolved page-limit failure for the current paper', async () => {
		fetchMock.mockImplementation(async (_event: unknown, path: string) => {
			if (path === '/v1/profiles/default' || path === '/v1/profiles/paper-1') return { ok: true, data: { id: 'paper-1' } };
			if (path === '/v1/profiles/other') return { ok: false, status: 404 };
			if (path.includes('/v1/jobs/failures?')) return { ok: true, data: { items: [{ id: 42 }] } };
			return { ok: true, data: [] };
		});
		const event = { ...makeEvent(new FormData()), params: { slug: 'paper-1' }, url: new URL('http://localhost/sources') };
		const result = await load(event as unknown as Parameters<typeof load>[0]);
		expect(result).toMatchObject({ pageLimitFailure: true });
		expect(fetchMock).toHaveBeenCalledWith(expect.anything(),
			'/v1/jobs/failures?profile_id=paper-1&unresolved=true&error_code=edition_page_limit&limit=1');
	});
});

describe('the generate action', () => {
	it('redirects to Sources with the pour marker for the queued compose job', async () => {
		fetchMock
			.mockResolvedValueOnce({ ok: true, data: { id: 'paper-1' } })
			.mockResolvedValueOnce({ ok: true, data: { job_id: 'compose-1' } });
		await expect(actions.generate(makeEvent(new FormData()))).rejects.toMatchObject({
			status: 303,
			location: '/sources?build=compose-1'
		});
		expect(fetchMock).toHaveBeenNthCalledWith(2, expect.anything(), '/v1/profiles/paper-1/editions', { method: 'POST' });
	});
});

describe('the save action', () => {
	it('puts a JavaScript save straight: the client carries the whole config, no read', async () => {
		const form = new FormData();
		form.set('source_id', 'src-1');
		form.set('config_json', '{"url": "https://a.example", "limit": 3}');
		form.set('original_json', '{"url": "https://a.example"}');
		form.set('secret.token', 'new-token');
		form.set('clear.token', 'on'); // A replacement takes precedence over removal.

		fetchMock.mockResolvedValue({ ok: true, data: { ...SETTINGS, config: { url: 'https://a.example', limit: 3 } } });
		const result = await actions.save(makeEvent(form));

		expect(fetchMock).toHaveBeenCalledTimes(1);
		expect(fetchMock).toHaveBeenCalledWith(
			expect.anything(),
			'/v1/sources/src-1/settings',
			expect.objectContaining({
				method: 'PUT',
				body: { config: { url: 'https://a.example', limit: 3 }, secrets: { token: 'new-token' } }
			})
		);
		expect(result).toMatchObject({ action: 'save', saved: true });
	});

	it('keeps the read-merge path when the form carries no changed JSON (no-JS view)', async () => {
		const original = '{"url": "https://a.example", "filters": ["x"]}';
		const form = new FormData();
		form.set('source_id', 'src-1');
		form.set('config_json', original);
		form.set('original_json', original);
		form.set('cfg.limit', '3');

		const stored = {
			...SETTINGS,
			config_schema: { type: 'object', properties: { limit: { type: 'integer' } } },
			config: { url: 'https://a.example', filters: ['x'] }
		};
		fetchMock
			.mockResolvedValueOnce({ ok: true, data: stored }) // the read
			.mockResolvedValueOnce({ ok: true, data: { ...stored, config: { ...stored.config, limit: 3 } } }); // the PUT
		await actions.save(makeEvent(form));

		expect(fetchMock).toHaveBeenCalledTimes(2);
		expect(fetchMock).toHaveBeenNthCalledWith(1, expect.anything(), '/v1/sources/src-1/settings');
		expect(fetchMock).toHaveBeenNthCalledWith(
			2,
			expect.anything(),
			'/v1/sources/src-1/settings',
			expect.objectContaining({ method: 'PUT', body: expect.objectContaining({ config: expect.objectContaining({ filters: ['x'] }) }) })
		);
	});

	it.each([[404, 404], [422, 422], [503, 502]])(
		'preserves direct-save errors (%i → %i) without a preliminary read',
		async (status, expected) => {
			const form = new FormData();
			form.set('source_id', 'src-1');
			form.set('config_json', '{}');
			form.set('original_json', '');
			const errors = [{ path: ['config', 'url'], code: 'invalid_url' }];
			fetchMock.mockResolvedValue({ ok: false, status, code: 'invalid_config', errors });
			const result = await actions.save(makeEvent(form));
			expect(result).toMatchObject({
				status: expected,
				data: { action: 'save', message: 'message:invalid_config', errors }
			});
			expect(fetchMock).toHaveBeenCalledTimes(1);
		}
	);

	it('redirects an expired session on a direct save', async () => {
		const form = new FormData();
		form.set('source_id', 'src-1');
		form.set('config_json', '{}');
		form.set('original_json', '');
		fetchMock.mockResolvedValue({ ok: false, status: 401, code: 'not_authenticated' });
		await expect(actions.save(makeEvent(form))).rejects.toMatchObject({ status: 303, location: '/login' });
		expect(fetchMock).toHaveBeenCalledTimes(1);
	});

	it('fails a JavaScript save without touching the network when the JSON is broken', async () => {
		const form = new FormData();
		form.set('source_id', 'src-1');
		form.set('config_json', '{nope');
		form.set('original_json', '{}');

		const result = (await actions.save(makeEvent(form))) as { status?: number; data?: unknown };
		expect(result.status).toBe(400);
		expect(result.data).toMatchObject({ action: 'save', message: 'message:invalid_json' });
		expect(fetchMock).not.toHaveBeenCalled();
	});
});

describe('the legacy layout model is gone (ADR-0088 am.09)', () => {
	it('reads no /layout and offers no blockLook action', async () => {
		fetchMock.mockImplementation(async (_event: unknown, path: string) => {
			if (path === '/v1/profiles/default' || path === '/v1/profiles/paper-1') return { ok: true, data: { id: 'paper-1' } };
			if (path.includes('/v1/jobs/failures?')) return { ok: true, data: { items: [] } };
			return { ok: true, data: [] };
		});
		const event = { ...makeEvent(new FormData()), params: { slug: 'paper-1' }, url: new URL('http://localhost/papers/paper-1/sources') };
		await load(event as unknown as Parameters<typeof load>[0]);
		expect(fetchMock.mock.calls.map((call) => String(call[1]))).not.toContain('/v1/profiles/paper-1/layout');
		expect(Object.keys(actions)).not.toContain('blockLook');
	});
});

describe('sources belong to a paper (ADR-0140)', () => {
	beforeEach(() => {
		fetchMock.mockImplementation(async (_event: unknown, path: string) => {
			if (path === '/v1/profiles/default' || path === '/v1/profiles/paper-1') return { ok: true, data: { id: 'paper-1' } };
			if (path === '/v1/profiles/other') return { ok: false, status: 404 };
			if (path.includes('/v1/jobs/failures?')) return { ok: true, data: { items: [] } };
			return { ok: true, data: [] };
		});
	});
	it('/sources forwards to the paper page and keeps the query', async () => {
		const event = { ...makeEvent(new FormData()), params: {}, url: new URL('http://localhost/sources?setup=anilist') };
		await expect(load(event as Parameters<typeof load>[0])).rejects.toMatchObject({
			status: 303,
			location: '/papers/paper-1/sources?setup=anilist'
		});
	});
	it("another paper's page is a 404", async () => {
		const { load: paperLoad } = await import('../papers/[slug]/sources/+page.server');
		const event = { ...makeEvent(new FormData()), params: { slug: 'other' }, url: new URL('http://localhost/papers/other/sources') };
		await expect(paperLoad(event as never)).rejects.toMatchObject({ status: 404 });
	});
});

it('loads the requested paper rather than the default paper', async () => {
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/profiles/paper-2') return { ok: true, data: { id: 'paper-2', name: 'Second paper' } };
		if (path === '/v1/profiles/default') return { ok: true, data: { id: 'paper-1' } };
		if (path.includes('/v1/jobs/failures?')) return { ok: true, data: { items: [] } };
		return { ok: true, data: [] };
	});
	const { load: paperLoad } = await import('../papers/[slug]/sources/+page.server');
	const request = { ...makeEvent(new FormData()), params: { slug: 'paper-2' }, url: new URL('http://localhost/papers/paper-2/sources') };
	const result = await paperLoad(request as never);
	expect(result).toMatchObject({ paper: { id: 'paper-2' } });
	expect(fetchMock).toHaveBeenCalledWith(expect.anything(), '/v1/profiles/paper-2/sources');
});

it('generates the addressed paper and keeps its pour on that paper', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: { id: 'paper-2' } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { job_id: 'compose-2' } });
	const request = { ...makeEvent(new FormData()), params: { slug: 'paper-2' } };
	await expect(actions.generate(request as never)).rejects.toMatchObject({ status: 303, location: '/papers/paper-2/sources?build=compose-2' });
	expect(fetchMock).toHaveBeenNthCalledWith(2, expect.anything(), '/v1/profiles/paper-2/editions', { method: 'POST' });
});
