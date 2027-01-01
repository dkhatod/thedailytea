import { describe, expect, it, vi } from 'vitest';
import { actions, load } from '../../routes/papers/[slug]/settings/+page.server';

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock('../server/api', () => ({ apiFetch: fetchMock, messageFor: () => 'error' }));

const constraints = {
	allowed_capabilities: null,
	required_capabilities: [],
	forbidden: [],
	assignments: [],
	featured_source: null,
	optional: [],
	palette_from: null,
	obligations: [],
	require: []
};

const sectionsOut = {
	rooms: ['less', 'usual', 'more'],
	sections: [
		{
			id: 'news', name: 'News', parent: null, position: 0, hidden: false, room: 'usual',
			origin: 'style', intent: { emphasis: 'image_first' }, mode: 'derived',
			constraints, priority: 0, cap: null, fallback: false
		}
	],
	routes: [{ source: 'alpha', source_id: 'id-alpha', section: 'news', relation: 'home' }],
	graph: { groups: [], relations: [] }
};

const receipt = { changes: [], dropped_routes: [], unfiled_sources: [], unfiled: [] };

const eventFor = (method: string, path: string, form?: FormData) => {
	const request = form
		? new Request(`http://localhost${path}`, { method, body: form })
		: new Request(`http://localhost${path}`, { method });
	return {
		params: { slug: 'paper-b' },
		cookies: { get: () => 'session' },
		url: new URL(`http://localhost${path}`),
		request,
		fetch: vi.fn()
	};
};

const answerLoad = (overrides: Record<string, unknown> = {}) =>
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (overrides[path]) return overrides[path];
		if (path === '/v1/papers/paper-b') return { ok: true, data: { id: 'paper-b', name: 'Second' } };
		if (path.endsWith('/schedule')) return { ok: true, data: { days: [], time: '07:00', timezone: 'UTC' } };
		if (path.endsWith('/memory')) return { ok: true, data: { placed: 0, opened: 0, editions: 0 } };
		if (path.endsWith('/sections')) return { ok: true, data: sectionsOut };
		if (path.includes('/library/sources')) {
			return { ok: true, data: { items: [], summary: { total: 0, in_paper: 0, changed: 0, failing: 0, quiet: 0, by_desk: [], by_kind: [] }, next_name: null, next_id: null } };
		}
		if (path.includes('/editions')) return { ok: true, data: [] };
		return { ok: false, status: 404, code: 'not_found' };
	});

describe('the settings load', () => {
	it('lands on the Settings pane unless the Following tab is named', async () => {
		answerLoad();
		expect(await load(eventFor('GET', '/papers/paper-b/settings') as never)).toMatchObject({ tab: 'settings' });
		expect(await load(eventFor('GET', '/papers/paper-b/settings?tab=following') as never)).toMatchObject({ tab: 'following' });
		expect(await load(eventFor('GET', '/papers/paper-b/settings?tab=settings') as never)).toMatchObject({ tab: 'settings' });
	});

	it('reads the paper’s sections from the sections contract, never the legacy desks list', async () => {
		answerLoad();
		const result = await load(eventFor('GET', '/papers/paper-b/settings') as never);
		const paths = fetchMock.mock.calls.map((call) => call[1] as string);
		expect(paths).toContain('/v1/papers/paper-b/sections');
		expect(paths.some((path) => path.endsWith('/desks'))).toBe(false);
		expect(result).toMatchObject({ paperName: 'Second', sectionsConfig: sectionsOut });
	});
});

describe('the save action', () => {
	const config = {
		sections: [{ id: 'news', name: 'News', parent: null, position: 0, hidden: false, room: 'usual', priority: 0, cap: null, fallback: false }],
		routes: [{ source: 'alpha', section: 'news', relation: 'home' }],
		graph: { groups: [], relations: [] }
	};

	it('replaces sections, routes and graph in one atomic PUT and returns receipt and saved config', async () => {
		fetchMock.mockReset();
		fetchMock.mockImplementation(async (_event: unknown, path: string, init?: { method?: string }) => {
			if (path === '/v1/papers/paper-b/sections' && init?.method === 'PUT') {
				return { ok: true, data: { sections: sectionsOut, receipt } };
			}
			return { ok: false, status: 404, code: 'not_found' };
		});
		const form = new FormData();
		form.set('sections', JSON.stringify(config));
		const result = await actions.save(eventFor('POST', '/papers/paper-b/settings?/save', form) as never);
		expect(result).toMatchObject({ saved: ['sections: saved'], sections: sectionsOut, receipt });
		const puts = fetchMock.mock.calls.filter((call) => (call[2] as { method?: string } | undefined)?.method === 'PUT');
		expect(puts).toHaveLength(1);
		expect(puts[0]?.[1]).toBe('/v1/papers/paper-b/sections');
		expect(puts[0]?.[2]).toMatchObject({ body: config });
		expect(fetchMock.mock.calls.some((call) => (call[1] as string).endsWith('/desks'))).toBe(false);
	});

	it('reports an invalid configuration as a 422 form failure without pretending it saved', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 422, code: 'invalid_section_config' });
		const form = new FormData();
		form.set('sections', JSON.stringify(config));
		const result = await actions.save(eventFor('POST', '/papers/paper-b/settings?/save', form) as never);
		expect(result).toMatchObject({ status: 422 });
		expect((result as { data: { message: string } }).data.message).toContain('not valid');
	});

	it('refuses a section payload that is not JSON', async () => {
		fetchMock.mockReset();
		const form = new FormData();
		form.set('sections', '{');
		const result = await actions.save(eventFor('POST', '/papers/paper-b/settings?/save', form) as never);
		expect(result).toMatchObject({ status: 400 });
		expect(fetchMock).not.toHaveBeenCalled();
	});
});

describe('the preview action', () => {
	const config = { sections: [], routes: [], graph: { groups: [], relations: [] } };
	const preview = { forecast: { sections: [], unfiled: [], reasons: [] }, receipt };

	it('dry-runs the proposed configuration over the paper’s material and writes nothing', async () => {
		fetchMock.mockReset();
		fetchMock.mockImplementation(async (_event: unknown, path: string, init?: { method?: string; body?: unknown }) => {
			if (path === '/v1/papers/paper-b/routing/preview' && init?.method === 'POST') {
				return { ok: true, data: preview };
			}
			return { ok: false, status: 404, code: 'not_found' };
		});
		const form = new FormData();
		form.set('sections', JSON.stringify(config));
		const result = await actions.preview(eventFor('POST', '/papers/paper-b/settings?/preview', form) as never);
		expect(result).toMatchObject({ preview });
		const posts = fetchMock.mock.calls.filter((call) => (call[2] as { method?: string } | undefined)?.method === 'POST');
		expect(posts).toHaveLength(1);
		expect(posts[0]?.[1]).toBe('/v1/papers/paper-b/routing/preview');
		expect(posts[0]?.[2]).toMatchObject({ body: { config } });
	});

	it('reports an invalid configuration as a 422 form failure', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 422, code: 'invalid_section_config' });
		const form = new FormData();
		form.set('sections', JSON.stringify(config));
		const result = await actions.preview(eventFor('POST', '/papers/paper-b/settings?/preview', form) as never);
		expect(result).toMatchObject({ status: 422 });
	});
});

describe('the sourceChange action', () => {
	const customSection = {
		id: 'blockbusters', name: 'Blockbusters', parent: 'news', position: 1, hidden: false, room: 'usual',
		origin: 'custom', intent: { emphasis: 'image_first' }, mode: 'derived',
		constraints, priority: 0, cap: null, fallback: false
	};
	const sectionsWithCustom = { ...sectionsOut, sections: [...sectionsOut.sections, customSection] };
	const sourceEvent = (desk: string) => {
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('desk', desk);
		return eventFor('POST', '/papers/paper-b/settings?/sourceChange', form);
	};
	const answerSource = () => {
		fetchMock.mockReset();
		fetchMock.mockImplementation(async (_event: unknown, path: string, init?: { method?: string }) => {
			if (path === '/v1/papers/paper-b/sections') return { ok: true, data: sectionsWithCustom };
			if (path === '/v1/papers/paper-b/sources/source-1' && init?.method === 'PUT') return { ok: true, data: null };
			return { ok: false, status: 404, code: 'not_found' };
		});
	};

	it('files a source into a paper-owned custom section from the paper’s /sections contract', async () => {
		answerSource();
		const result = await actions.sourceChange(sourceEvent('blockbusters') as never);
		expect(result).toMatchObject({ ok: true, id: 'source-1' });
		expect(fetchMock.mock.calls.map((call) => call[1])).toContain('/v1/papers/paper-b/sections');
		const puts = fetchMock.mock.calls.filter((call) => (call[2] as { method?: string } | undefined)?.method === 'PUT');
		expect(puts).toHaveLength(1);
		expect(puts[0]?.[1]).toBe('/v1/papers/paper-b/sources/source-1');
		expect(puts[0]?.[2]).toMatchObject({ body: { desk: 'blockbusters' } });
	});

	it('still files a source into one of the paper’s style desks', async () => {
		answerSource();
		const result = await actions.sourceChange(sourceEvent('news') as never);
		expect(result).toMatchObject({ ok: true, id: 'source-1' });
		expect(fetchMock.mock.calls.some((call) => (call[2] as { method?: string } | undefined)?.method === 'PUT')).toBe(true);
	});

	it('restores a source into a style desk the current derived sections omit', async () => {
		answerSource();
		const result = await actions.sourceChange(sourceEvent('practical') as never);
		expect(result).toMatchObject({ ok: true, id: 'source-1' });
		const puts = fetchMock.mock.calls.filter((call) => (call[2] as { method?: string } | undefined)?.method === 'PUT');
		expect(puts).toHaveLength(1);
		expect(puts[0]?.[2]).toMatchObject({ body: { desk: 'practical' } });
	});

	it.each(['blockbusters-other-paper', 'reader_legacy', 'topic-local', 'not-a-section'])(
		'refuses %s without writing the source',
		async (desk) => {
			answerSource();
			const result = await actions.sourceChange(sourceEvent(desk) as never);
			expect(result).toMatchObject({
				status: 400,
				data: { message: 'That section is not on this paper’s style.' }
			});
			expect(fetchMock.mock.calls.some((call) => (call[2] as { method?: string } | undefined)?.method === 'PUT')).toBe(false);
		}
	);

	it('removes a source through the paper-scoped DELETE and reports its id', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: true, status: 204, data: null });
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('remove', '1');
		const result = await actions.sourceChange(
			eventFor('POST', '/papers/paper-b/settings?/sourceChange', form) as never
		);
		expect(result).toMatchObject({ ok: true, id: 'source-1' });
		expect(fetchMock).toHaveBeenCalledTimes(1);
		expect(fetchMock).toHaveBeenCalledWith(
			expect.anything(),
			'/v1/papers/paper-b/sources/source-1',
			{ method: 'DELETE' }
		);
	});

	it('treats a stale DELETE 404 as already gone instead of a retryable failure', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'not_found' });
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('remove', '1');
		const result = await actions.sourceChange(
			eventFor('POST', '/papers/paper-b/settings?/sourceChange', form) as never
		);
		expect(result).toMatchObject({ ok: true, id: 'source-1', outcome: 'gone' });
	});

	it('restores a removed link through the follow route with its saved choices', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({
			ok: true,
			data: { source_id: 'source-1', paper_id: 'paper-b', alias: 'alpha', desk: 'news', treatment: null, muted: true }
		});
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('alias', 'alpha');
		form.set('desk', 'news');
		form.set('treatment', 'auto');
		form.set('muted', '1');
		expect(actions.restoreSource).toBeTypeOf('function');
		const result = await actions.restoreSource(
			eventFor('POST', '/papers/paper-b/settings?/restoreSource', form) as never
		);
		expect(result).toMatchObject({ ok: true, id: 'source-1' });
		expect(fetchMock).toHaveBeenCalledWith(
			expect.anything(),
			'/v1/papers/paper-b/sources/source-1?alias=alpha',
			{
				method: 'POST',
				body: { desk: 'news', treatment: null, muted: true }
			}
		);
	});

	it('reports a failed restore as a form failure without claiming success', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'not_found' });
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('alias', 'alpha');
		const result = await actions.restoreSource(
			eventFor('POST', '/papers/paper-b/settings?/restoreSource', form) as never
		);
		expect(result).toMatchObject({ status: 404 });
	});

	it('refuses a remove without a source id before calling the API', async () => {
		fetchMock.mockReset();
		const form = new FormData();
		form.set('remove', '1');
		const result = await actions.sourceChange(
			eventFor('POST', '/papers/paper-b/settings?/sourceChange', form) as never
		);
		expect(result).toMatchObject({
			status: 400,
			data: { message: 'No source was selected.' }
		});
		expect(fetchMock).not.toHaveBeenCalled();
	});

	it('reconciles a DELETE 404 as already removed from this paper', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'not_found' });
		const form = new FormData();
		form.set('id', 'foreign-source');
		form.set('remove', '1');
		const result = await actions.sourceChange(
			eventFor('POST', '/papers/paper-b/settings?/sourceChange', form) as never
		);
		expect(result).toMatchObject({ ok: true, id: 'foreign-source', outcome: 'gone' });
		expect(fetchMock).toHaveBeenCalledTimes(1);
	});

	it('reports a server failure without claiming the source was removed', async () => {
		fetchMock.mockReset();
		fetchMock.mockResolvedValue({ ok: false, status: 503, code: 'unavailable' });
		const form = new FormData();
		form.set('id', 'source-1');
		form.set('remove', '1');
		const result = await actions.sourceChange(
			eventFor('POST', '/papers/paper-b/settings?/sourceChange', form) as never
		);
		expect(result).toMatchObject({
			status: 502,
			data: { message: expect.stringContaining('That change was not saved') }
		});
	});
});
