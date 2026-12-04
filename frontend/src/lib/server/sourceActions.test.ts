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
