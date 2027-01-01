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

beforeEach(() => fetchMock.mockReset());

it.each([
	['EthosLab', 'youtube', { url: 'https://www.youtube.com/user/EthosLab' }],
	['Space exploration', 'google_news', { feed: 'search:space exploration' }],
	['Smitten Kitchen', 'web_recipe', { url: 'https://smittenkitchen.com/', items: 'article' }]
])('follows %s through its plugin, not Substack', async (name, plugin, config) => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ alias: name, name, plugin_id: plugin, config }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name, already_following: false } });
	await expect(sourceActions.addSource(event(name))).resolves.toMatchObject({ added: name });
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/sources/plugin', {
		method: 'POST', body: { plugin_id: plugin, config, name }
	});
});

it('follows a source on the paper addressed by the page, not the default paper', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ alias: 'News', name: 'News', plugin_id: 'google_news', config: { feed: 'topic:WORLD' } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { name: 'News', already_following: false } });
	const request = { ...event('News'), params: { slug: 'paper-b' } };
	await sourceActions.addSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/sources/plugin', {
		method: 'POST', body: { plugin_id: 'google_news', config: { feed: 'topic:WORLD' }, name: 'News', paper_id: 'paper-b' }
	});
});

it('removes only the addressed paper link rather than archiving the account source', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: null });
	const body = new FormData();
	body.set('id', 'source-1');
	body.set('name', 'News');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await sourceActions.removeSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/papers/paper-b/sources/source-1', { method: 'DELETE' });
});

it('files a source added from a section on the addressed paper', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ alias: 'News', name: 'News', plugin_id: 'google_news', config: { feed: 'topic:WORLD' } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', paper_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: {} });
	const body = new FormData(); body.set('source', 'News'); body.set('section', 'world');
	const request = { ...event('News'), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await sourceActions.addSource(request);
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/papers/paper-b/sources/source-1', { method: 'PUT', body: { desk: 'world' } });
});

it('reports when a newly added source could not be filed', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ alias: 'News', name: 'News', plugin_id: 'google_news', config: { feed: 'topic:WORLD' } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', paper_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: false, status: 500 });
	const body = new FormData(); body.set('source', 'News'); body.set('section', 'world');
	const request = { ...event('News'), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	const result = await sourceActions.addSource(request);
	expect(result).toMatchObject({ status: 502, data: { message: expect.stringContaining('source was added') } });
});

it('files the source made by the section setup card', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ id: 'google_news', config_schema: { type: 'object', properties: { feed: { type: 'string', readOnly: true } } } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', paper_id: 'paper-b', name: 'News', already_following: false } });
	fetchMock.mockResolvedValueOnce({ ok: true, data: {} });
	const body = new FormData(); body.set('plugin_id', 'google_news'); body.set('identity', 'Technology'); body.set('section', 'technology');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.setupSource(request)).rejects.toMatchObject({ status: 303, location: '/papers/paper-b/sources' });
	expect(fetchMock).toHaveBeenLastCalledWith(expect.anything(), '/v1/papers/paper-b/sources/source-1', { method: 'PUT', body: { desk: 'technology' } });
});

it('lets a topic added from News reach its generated subsection', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ id: 'google_news', config_schema: { type: 'object', properties: { feed: { type: 'string', readOnly: true } } } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', paper_id: 'paper-b', name: 'Archaeology', already_following: false } });
	const body = new FormData(); body.set('plugin_id', 'google_news'); body.set('identity', 'Archaeology'); body.set('section', 'news');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.setupSource(request)).rejects.toMatchObject({ status: 303 });
	expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('keeps a starter Google News topic automatic when added from News', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [{ alias: 'Space', name: 'Space', plugin_id: 'google_news', config: { feed: 'search:space' } }] });
	fetchMock.mockResolvedValueOnce({ ok: true, data: { source_id: 'source-1', paper_id: 'paper-b', name: 'Space', already_following: false } });
	const body = new FormData(); body.set('source', 'Space'); body.set('section', 'news');
	const request = { ...event(''), params: { slug: 'paper-b' }, request: new Request('http://localhost/papers/paper-b/sources', { method: 'POST', body }) };
	await expect(sourceActions.addSource(request)).resolves.toMatchObject({ added: 'Space' });
	expect(fetchMock).toHaveBeenCalledTimes(2);
});

it('keeps a platform link on onboarding instead of jumping to the full sources page', async () => {
	fetchMock.mockResolvedValueOnce({ ok: true, data: [] });
	await expect(
		sourceActions.addSource(event('https://www.youtube.com/@veritasium'))
	).rejects.toMatchObject({
		status: 303,
		location: `/onboarding?setup=youtube&link=${encodeURIComponent('https://www.youtube.com/@veritasium')}`
	});
});

it('returns to onboarding after the setup card creates the source', async () => {
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: [{ id: 'google_news', config_schema: { type: 'object', properties: { feed: { type: 'string', readOnly: true } } } }]
	});
	fetchMock.mockResolvedValueOnce({
		ok: true,
		data: { source_id: 'source-1', paper_id: 'paper-b', name: 'News', already_following: false }
	});
	const body = new FormData();
	body.set('plugin_id', 'google_news');
	body.set('identity', 'News');
	const request = { ...event(''), request: new Request('http://localhost/onboarding', { method: 'POST', body }) };
	await expect(sourceActions.setupSource(request)).rejects.toMatchObject({
		status: 303,
		location: '/onboarding'
	});
});
