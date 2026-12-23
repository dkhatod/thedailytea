import { beforeEach, expect, it, vi } from 'vitest';
import { sourceActions } from './sourceActions';

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock('./api', () => ({ apiFetch: fetchMock, messageFor: (code: string) => code }));

function event(source: string) {
	const body = new FormData();
	body.set('source', source);
	return {
		url: new URL('http://localhost/onboarding'),
		request: new Request('http://localhost/onboarding', { method: 'POST', body }),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof sourceActions.addSource>[0];
}

function suggestionEvent(id: string, label: string, tags = '') {
	const body = new FormData();
	body.set('suggestion_id', id);
	body.set('source', label);
	if (tags) body.set('tags', tags);
	return {
		url: new URL('http://localhost/onboarding'),
		request: new Request('http://localhost/onboarding', { method: 'POST', body }),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof sourceActions.addSuggestion>[0];
}

beforeEach(() => fetchMock.mockReset());

it.each([
	['EthosLab', 'ethoslab', 'youtube'],
	['Space exploration', 'news-space', 'google_news'],
	['Smitten Kitchen', 'smitten-kitchen', 'web_recipe']
])('follows %s through its server-resolved suggestion id', async (name, id, plugin) => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { items: [{ id, name, plugin_id: plugin, added_to_paper: false, source_id: null }] }
	});
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name, already_following: false } });
	await expect(sourceActions.addSource(event(name))).resolves.toMatchObject({ added: name });
	expect(fetchMock).toHaveBeenNthCalledWith(1, expect.anything(), '/v1/source-catalog');
	expect(fetchMock).toHaveBeenLastCalledWith(
		expect.anything(),
		`/v1/source-catalog/${id}/add`,
		{ method: 'POST', body: {} }
	);
});

it('adds a suggested card by its id with no client-supplied config', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name: 'Platformer', already_following: false } });
	await expect(
		sourceActions.addSuggestion(suggestionEvent('platformer', 'Platformer', 'tech'))
	).resolves.toMatchObject({ added: 'Platformer' });
	expect(fetchMock).toHaveBeenLastCalledWith(
		expect.anything(),
		'/v1/source-catalog/platformer/add',
		{ method: 'POST', body: { tags: ['tech'] } }
	);
});

it('follows a source on the paper addressed by the page, not the default paper', async () => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { items: [{ id: 'news', name: 'News', plugin_id: 'google_news' }] }
	});
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name: 'News', already_following: false } });
	const request = { ...event('News'), params: { slug: 'paper-b' } };
	await sourceActions.addSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(
		expect.anything(),
		'/v1/source-catalog/news/add',
		{ method: 'POST', body: { profile_id: 'paper-b' } }
	);
});

it('removes only the addressed paper link rather than archiving the account source', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: null });
	const body = new FormData();
	body.set('id', 'source-1');
	body.set('name', 'News');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await sourceActions.removeSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/profiles/paper-b/sources/source-1', { method: 'DELETE' });
});

it('files a source added from a section on the addressed paper', async () => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { items: [{ id: 'news', name: 'News', plugin_id: 'google_news' }] }
	});
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', profile_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: {} });
	const body = new FormData(); body.set('source', 'News'); body.set('section', 'world');
	const request = { ...event('News'), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await sourceActions.addSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/profiles/paper-b/sources/source-1', { method: 'PUT', body: { desk: 'world' } });
});

it('reports when a newly added source could not be filed', async () => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { items: [{ id: 'news', name: 'News', plugin_id: 'google_news' }] }
	});
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', profile_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: false, status: 500 });
	const body = new FormData(); body.set('source', 'News'); body.set('section', 'world');
	const request = { ...event('News'), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	const result = await sourceActions.addSource(request);
	expect(result).toMatchObject({ status: 502, data: { message: expect.stringContaining('source was added') } });
});

it('files the source made by the section setup card', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ id: 'google_news', config_schema: { type: 'object', properties: { feed: { type: 'string', readOnly: true } } } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', profile_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: {} });
	const body = new FormData(); body.set('plugin_id', 'google_news'); body.set('identity', 'Technology'); body.set('section', 'technology');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.setupSource(request)).rejects.toMatchObject({ status: 303, location: '/papers/paper-b/sources' });
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/profiles/paper-b/sources/source-1', { method: 'PUT', body: { desk: 'technology' } });
});

it('lets a topic added from News reach its generated subsection', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ id: 'google_news', config_schema: { type: 'object', properties: { feed: { type: 'string', readOnly: true } } } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', profile_id: 'paper-b', name: 'Archaeology', already_following: false } });
	const body = new FormData(); body.set('plugin_id', 'google_news'); body.set('identity', 'Archaeology'); body.set('section', 'news');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.setupSource(request)).rejects.toMatchObject({ status: 303 });
	expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('keeps a starter Google News topic automatic when added from News', async () => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { items: [{ id: 'space', name: 'Space', plugin_id: 'google_news' }] }
	});
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', profile_id: 'paper-b', name: 'Space', already_following: false } });
	const body = new FormData(); body.set('source', 'Space'); body.set('section', 'news');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.addSource(request)).resolves.toMatchObject({ added: 'Space' });
	expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('adds a pasted feed through the discriminated source route', async () => {
	const body = new FormData();
	body.set('source', 'https://example.com/feed.xml');
	body.set('tags', 'tech, local');
	const request = {
		...event(''),
		params: { slug: 'paper-b' },
		request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body })
	};
	fetchMock.mockResolvedValueOnce({ ok: true, data: { items: [] } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name: 'Example', already_following: false } });
	await expect(sourceActions.addSource(request as never)).resolves.toMatchObject({ added: 'Example' });
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/sources', {
		method: 'POST',
		body: { type: 'feed', url: 'https://example.com/feed.xml', profile_id: 'paper-b', tags: ['tech', 'local'] }
	});
});

it('adds a pasted Substack handle through the discriminated source route', async () => {
	const body = new FormData();
	body.set('source', 'demo');
	fetchMock.mockResolvedValueOnce({ ok: true, data: { items: [] } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name: 'Demo', already_following: false } });
	await expect(sourceActions.addSource(event('demo') as never)).resolves.toMatchObject({ added: 'Demo' });
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/sources', {
		method: 'POST',
		body: { type: 'substack', handle_or_url: 'demo' }
	});
});
