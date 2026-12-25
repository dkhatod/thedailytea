import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import type { Connection, PluginOut, ProviderStatus, StarterSource } from '../paper/types';
import {
	buildCapabilities,
	localPreview,
	mergePreview,
	previewRequest,
	quickAddPlan,
	quickMenuItems,
	safeHttpUrl
} from './quickAdd';

const schema = (name: string) => {
	try {
		return JSON.parse(readFileSync(new URL('../../../../plugins/' + name + '/config.schema.json', import.meta.url), 'utf8'));
	} catch {
		return { title: name, type: 'object', properties: {}, required: [] };
	}
};
const plugin = (id: string, name: string, extra: Partial<PluginOut> = {}, patch: Record<string, unknown> = {}): PluginOut => ({
	id,
	name,
	version: '1.0.0',
	config_schema: { ...schema(id), ...patch },
	timeout_s: 30,
	...extra
});
const PLUGINS: PluginOut[] = [
	plugin('substack', 'Substack'),
	plugin('youtube', 'YouTube'),
	plugin('google_news', 'Google News'),
	plugin('anilist', 'AniList'),
	plugin('all_events', 'AllEvents city'),
	plugin('rss', 'RSS / Atom feed'),
	plugin('spotify', 'Spotify', { auth_provider: 'spotify' })
];
const PROVIDERS: ProviderStatus[] = [{ provider: 'spotify', configured: true, can_manage: false }];
const CONNECTIONS: Connection[] = [];
const CATALOG: StarterSource[] = [
	{ alias: 'platformer', name: 'Platformer', plugin_id: 'substack', genre: 'technology', description: 'Technology and the platforms that shape it.', feed_url: 'https://platformer.news/feed' },
	{ alias: 'the-verge', name: 'The Verge', plugin_id: 'rss', genre: 'technology', description: 'Technology news.', feed_url: 'https://www.theverge.com/rss/index.xml' },
	{ alias: 'gone', name: 'Gone Source', plugin_id: 'removed_plugin', genre: 'old', description: 'No plugin loaded.', feed_url: 'https://gone.example/feed' }
];
const caps = (plugins: PluginOut[] = PLUGINS) =>
	buildCapabilities({ plugins, providers: PROVIDERS, connections: CONNECTIONS, actionPath: '/papers/p/settings', slug: 'p' });
const plan = (query: string, plugins: PluginOut[] = PLUGINS) => quickAddPlan(query, { capabilities: caps(plugins), catalog: CATALOG });

describe('capabilities from live plugin data', () => {
	it('derives every capability from the loaded plugins and their schema', () => {
		const list = caps();
		expect(list.map((cap) => cap.name)).toEqual([
			'Substack', 'YouTube', 'Google News', 'AniList', 'AllEvents city', 'RSS / Atom feed', 'Spotify'
		]);
		expect(list.find((cap) => cap.id === 'substack')).toMatchObject({ inputMode: 'url', submit: 'add', search: false });
		expect(list.find((cap) => cap.id === 'youtube')).toMatchObject({ inputMode: 'url', submit: 'setup', atHandle: true, search: false });
		expect(list.find((cap) => cap.id === 'google_news')).toMatchObject({ inputMode: 'topic', submit: 'setup' });
		expect(list.find((cap) => cap.id === 'anilist')).toMatchObject({ inputMode: 'handle', submit: 'setup' });
		expect(list.find((cap) => cap.id === 'all_events')).toMatchObject({ inputMode: 'city', submit: 'setup' });
		expect(list.find((cap) => cap.id === 'rss')).toMatchObject({ inputMode: 'url', submit: 'add' });
		expect(list.find((cap) => cap.id === 'spotify')).toMatchObject({ inputMode: 'account-connect', submit: 'connect', configured: true });
		expect(list.find((cap) => cap.id === 'youtube')?.href).toBe('/papers/p/settings?setup=youtube');
		expect(list.find((cap) => cap.id === 'spotify')?.href).toBe('/papers/p/sources');
	});

	it('does not invent capabilities when no plugin is loaded', () => {
		expect(caps([])).toEqual([]);
	});

	it('derives guided and search capabilities from schema metadata and traits', () => {
		const guided = plugin('web_recipe', 'Web recipe');
		expect(caps([...PLUGINS, guided]).find((cap) => cap.id === 'web_recipe')).toMatchObject({
			inputMode: 'guided', submit: 'guided', search: false
		});
		const synthetic = plugin(
			'synthetic_wire',
			'Synthetic Wire',
			{},
			{
				'x-tdt-capability': { mode: 'handle', search: true },
				properties: {
					handle: { type: 'string', readOnly: true, title: 'Handle', description: 'The account to follow.' }
				},
				required: ['handle']
			}
		);
		const added = caps([...PLUGINS, synthetic]);
		expect(added.find((cap) => cap.id === 'synthetic_wire')).toMatchObject({
			name: 'Synthetic Wire', inputMode: 'handle', submit: 'setup', search: true
		});
		expect(caps(PLUGINS).find((cap) => cap.id === 'synthetic_wire')).toBeUndefined();
	});

	it('keeps the live starter catalog as hints only and drops stale plugin entries', () => {
		const menu = quickMenuItems('', caps(), CATALOG);
		expect(menu.filter((item) => item.kind === 'catalog').map((item) => item.label)).toEqual(['Platformer', 'The Verge']);
		expect(menu.filter((item) => item.kind === 'capability').map((item) => item.label)).toContain('@YouTube');
		expect(quickMenuItems('', caps(PLUGINS.filter((one) => one.id !== 'substack')), CATALOG).map((item) => item.label)).not.toContain('Platformer');
	});
});

describe('quick add plans', () => {
	it('asks for a source or link when empty', () => {
		expect(plan('').kind).toBe('empty');
	});

	it('tries a bare handle for an @handle-capable URL plugin and says name search is not available', () => {
		const result = plan('@YouTube MrBeast');
		expect(result).toMatchObject({ kind: 'setup', formAction: '?/setupSource', pluginId: 'youtube', identity: '@MrBeast' });
		expect(result.hint).toContain('Name search is not available');
		expect(result.hint).toContain('@MrBeast');
		expect(result.label).toContain('@MrBeast');
	});

	it('takes a YouTube link without claiming a name search', () => {
		const result = plan('@YouTube https://www.youtube.com/@mkbhd');
		expect(result).toMatchObject({ kind: 'setup', formAction: '?/setupSource', pluginId: 'youtube', identity: 'https://www.youtube.com/@mkbhd' });
		expect(result.hint).not.toContain('Name search is not available');
	});

	it('blocks an empty provider value with an honest instruction', () => {
		const result = plan('@YouTube');
		expect(result.kind).toBe('blocked');
		expect(result.hint).toContain('after @YouTube');
	});

	it('passes Google News words raw for the server to parse, and names the preview', () => {
		const result = plan('@Google News climate change');
		expect(result).toMatchObject({ kind: 'setup', formAction: '?/setupSource', pluginId: 'google_news', identity: 'climate change' });
		expect(result.hint).toContain('Google News');
		expect(result.label).toContain('climate change');
	});

	it('sends AniList usernames and AllEvents cities through generic plugin setup', () => {
		expect(plan('@AniList someone')).toMatchObject({ kind: 'setup', pluginId: 'anilist', identity: 'someone' });
		expect(plan('@AllEvents blacksburg')).toMatchObject({ kind: 'setup', pluginId: 'all_events', identity: 'blacksburg' });
	});

	it('adds a Substack handle or link through the real addSource action', () => {
		expect(plan('@Substack platformer')).toMatchObject({ kind: 'add', formAction: '?/addSource', source: 'platformer', via: 'substack' });
		expect(plan('@someone')).toMatchObject({ kind: 'add', formAction: '?/addSource', source: '@someone', via: 'substack' });
	});

	it('takes a feed address for RSS and tries unknown URLs as feeds with a warning', () => {
		expect(plan('@RSS https://example.com/feed.xml')).toMatchObject({ kind: 'add', formAction: '?/addSource', source: 'https://example.com/feed.xml', via: 'feed' });
		const raw = plan('https://example.com/blog');
		expect(raw).toMatchObject({ kind: 'add', formAction: '?/addSource', source: 'https://example.com/blog', via: 'feed' });
		expect(raw.hint).toContain('We will try this address as a feed');
		expect(raw.hint).toContain('no guarantee');
	});

	it('names supported links that open a setup card instead of pretending they add directly', () => {
		const raw = plan('https://www.youtube.com/@mkbhd');
		expect(raw).toMatchObject({ kind: 'add', formAction: '?/addSource', source: 'https://www.youtube.com/@mkbhd', via: 'setup-card' });
		expect(raw.hint).toContain('setup card');
	});

	it('reports a known unsupported host instead of promising support', () => {
		const raw = plan('https://instagram.com/foo');
		expect(raw.kind).toBe('blocked');
		expect(raw.hint).toContain('No plugin found for instagram.com.');
	});

	it('uses the live catalog entry by exact name or alias', () => {
		const result = plan('Platformer');
		expect(result).toMatchObject({ kind: 'add', formAction: '?/addSource', source: 'Platformer', via: 'catalog' });
		expect(result.hint).toContain('Platformer');
	});

	it('does not fake an account connect: it points at the real connect flow', () => {
		const result = plan('@Spotify');
		expect(result).toMatchObject({ kind: 'connect', formAction: null, href: '/papers/p/sources', link: 'Open Sources to connect' });
		expect(result.hint).toContain('connects');
	});

	it('sends a multi-value plugin to its real setup instead of guessing a value', () => {
		const withGuided = [...PLUGINS, plugin('web_recipe', 'Web recipe')];
		const result = plan('@Web recipe', withGuided);
		expect(result).toMatchObject({ kind: 'link', formAction: null, href: '/papers/p/settings?setup=web_recipe', link: 'Open setup' });
	});

	it('adds or removes a synthetic plugin with no code change and degrades honestly when gone', () => {
		const synthetic = plugin(
			'synthetic_wire',
			'Synthetic Wire',
			{},
			{
				title: 'Synthetic',
				properties: {
					place: { type: 'string', readOnly: true, title: 'City', description: 'A city to follow.' }
				},
				required: ['place']
			}
		);
		expect(plan('@Synthetic Wire Madison', [...PLUGINS, synthetic])).toMatchObject({
			kind: 'setup', pluginId: 'synthetic_wire', identity: 'Madison'
		});
		expect(plan('@Synthetic Wire Madison', PLUGINS)).toMatchObject({ kind: 'blocked' });
	});
});

describe('live confidence preview', () => {
	it('shows real catalog metadata and blocks a duplicate already in the paper', () => {
		const catalogPlan = plan('Platformer');
		const fresh = localPreview(catalogPlan, { capabilities: caps(), catalog: CATALOG, existing: [] });
		expect(fresh).toMatchObject({
			status: 'ready', provider: 'Substack', title: 'Platformer', feeds: ['https://platformer.news/feed'],
			duplicate: false, submitAllowed: true, submitLabel: 'Add source'
		});
		const duplicate = localPreview(catalogPlan, {
			capabilities: caps(), catalog: CATALOG, existing: [{ name: 'Platformer', alias: 'platformer' }]
		});
		expect(duplicate).toMatchObject({ duplicate: true, submitAllowed: false, submitLabel: 'Already added' });
	});

	it('shows the best-effort feed warning and explicit try-anyway label for an unknown URL', () => {
		const preview = localPreview(plan('https://example.com/blog'), { capabilities: caps(), catalog: CATALOG });
		expect(preview).toMatchObject({
			status: 'try', provider: 'Feed address', canonical: 'https://example.com/blog', title: 'example.com',
			submitAllowed: true, submitLabel: 'Try adding as feed'
		});
		expect(preview.message).toContain('no guarantee');
		expect(preview.warnings.join(' ')).toContain('server after Add');
	});

	it('shows the provider, identity and honest no-preview state for a provider value', () => {
		const preview = localPreview(plan('@YouTube MrBeast'), { capabilities: caps(), catalog: CATALOG });
		expect(preview).toMatchObject({
			status: 'try', provider: 'YouTube', canonical: '@MrBeast', duplicate: false,
			submitAllowed: true, submitLabel: 'Try adding'
		});
		expect(preview.message).toContain('Name search is not available');
		expect(preview.message).toContain('No live item preview is connected yet');
	});

	it('blocks empty, unsupported and connect states', () => {
		expect(localPreview(plan(''), { capabilities: caps(), catalog: CATALOG })).toMatchObject({ status: 'idle', submitAllowed: false });
		expect(localPreview(plan('https://instagram.com/foo'), { capabilities: caps(), catalog: CATALOG })).toMatchObject({ status: 'unsupported', submitAllowed: false });
		expect(localPreview(plan('@Spotify'), { capabilities: caps(), catalog: CATALOG })).toMatchObject({
			status: 'unsupported', submitAllowed: false, link: '/papers/p/sources', linkLabel: 'Open Sources to connect'
		});
	});

	it('builds typed preview requests only for previewable plans', () => {
		const ctx = { capabilities: caps(), catalog: CATALOG };
		const setup = previewRequest(plan('@YouTube MrBeast'), ctx);
		expect(setup).toMatchObject({ kind: 'capability', plugin_id: 'youtube', identity: '@MrBeast', query: '@MrBeast' });
		expect(previewRequest(plan('Platformer'), ctx)?.kind).toBe('catalog');
		expect(previewRequest(plan('https://example.com/blog'), ctx)).toMatchObject({ kind: 'url', url: 'https://example.com/blog' });
		expect(previewRequest(plan(''), ctx)).toBeNull();
		expect(previewRequest(plan('@Spotify'), ctx)).toBeNull();
	});

	it('merges real hook results, sanitises URLs and blocks empty or unsupported results', () => {
		const base = localPreview(plan('@YouTube MrBeast'), { capabilities: caps(), catalog: CATALOG });
		const ready = mergePreview(base, {
			status: 'ready',
			capability: { plugin_id: 'youtube', provider_name: 'YouTube', input_mode: 'url' },
			source: { name: '@MrBeast', canonical_url: 'https://www.youtube.com/@MrBeast', feed_urls: ['https://www.youtube.com/feeds/videos.xml?channel_id=UC1'] },
			preview: {
				item_count: 2,
				items: [
					{ id: '1', title: '<script>alert(1)</script>', url: 'javascript:alert(1)', image_url: 'https://i.example/1.jpg' },
					{ id: '2', title: 'Second video', url: 'https://www.youtube.com/watch?v=abc', image_url: 'javascript:bad' }
				]
			}
		});
		expect(ready).toMatchObject({ status: 'ready', duplicate: false, submitAllowed: true, submitLabel: 'Add source', itemCount: 2 });
		expect(ready.items[0].title).toBe('<script>alert(1)</script>');
		expect(ready.items[0].url).toBeUndefined();
		expect(ready.items[0].image_url).toBe('https://i.example/1.jpg');
		expect(ready.items[1].image_url).toBeUndefined();
		expect(safeHttpUrl('javascript:alert(1)')).toBeNull();
		expect(safeHttpUrl('https://example.com/a')).toBe('https://example.com/a');

		const empty = mergePreview(base, { status: 'empty', error: { code: 'no_items', message: 'No recent videos.' } });
		expect(empty).toMatchObject({ status: 'empty', submitAllowed: false, submitLabel: 'No items found', message: 'No recent videos.' });

		const unsupported = mergePreview(base, {
			status: 'unsupported',
			search: { supported: false, requires: 'api_key', message: 'YouTube channel search needs an API key.' }
		});
		expect(unsupported).toMatchObject({ status: 'unsupported', submitAllowed: false, requires: 'api_key' });
		expect(unsupported.message).toContain('API key');
		expect(unsupported.warnings.join(' ')).toContain('API key');

		const duplicate = mergePreview(base, { status: 'ready', source: { duplicate: true, name: '@MrBeast' } });
		expect(duplicate).toMatchObject({ duplicate: true, submitAllowed: false, submitLabel: 'Already added' });

		const error = mergePreview(base, { status: 'error', error: { code: 'timeout', message: 'The provider took too long.', retryable: true } });
		expect(error).toMatchObject({ status: 'try', submitAllowed: true });
		expect(error.message).toContain('took too long');
		expect(error.warnings.join(' ')).toContain('timeout');
	});
});

describe('quick add menu filtering', () => {
	it('filters capabilities while typing @ and live catalog entries for plain words', () => {
		expect(quickMenuItems('@you', caps(), CATALOG).map((item) => item.value)).toContain('@YouTube ');
		expect(quickMenuItems('plat', caps(), CATALOG).map((item) => item.label)).toEqual(['Platformer']);
		expect(quickMenuItems('', caps(), CATALOG).length).toBe(caps().length + 2);
	});
});
