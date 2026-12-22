/**
 * What the source list says about each source, in plain words.
 *
 * Pure, so the wording is unit-tested. Health comes from the API
 * (`unknown | ok | degraded | failed`, docs/plugins.md §6); the error is a
 * typed code, never prose.
 */
import type { PluginOut, Source, SourceCatalogItem } from './types';

export type SourceKind = 'substack' | 'feed';

/**
 * Plugins added through a platform of their own on the sources page, never a
 * generic setup card: Substack is added by handle, link or starter, and the
 * `substack` plugin (ADR-0043) only fetches what that flow creates.
 */
const OWN_PLATFORM = new Set(['substack']);

/** The loaded plugins that get a generic platform and setup card. */
export function setupPlugins(plugins: PluginOut[]): PluginOut[] {
	return plugins.filter((plugin) => !OWN_PLATFORM.has(plugin.id));
}

/** A container on the sources page: the sources on one platform. */
export interface SourceGroup {
	key: string;
	label: string;
	sources: Source[];
}

/**
 * A container's label, per plugin. A plugin absent from this table still gets
 * its own container, labelled from its id — a new plugin needs no frontend
 * change to appear (docs/plugins.md §3's promise, applied to sources).
 */
export const PLUGIN_GROUPS: Record<string, { key: string; label: string }> = {
	all_events: { key: 'events', label: 'Local events' },
	anilist: { key: 'anime', label: 'Anime & manga' },
	youtube: { key: 'video', label: 'Video' },
	google_news: { key: 'news', label: 'News' },
	spotify: { key: 'music', label: 'Spotify' },
	web_recipe: { key: 'recipes', label: 'Recipes' }
};

/** The container a source belongs to. Substack is a tag; the rest is its plugin. */
export function groupOf(source: Source): { key: string; label: string } {
	if (source.tags.includes('substack')) return { key: 'substack', label: 'Substack' };
	const known = PLUGIN_GROUPS[source.plugin_id];
	if (known) return known;
	if (source.plugin_id === 'rss') return { key: 'feeds', label: 'Website feeds' };
	// A configured plugin with no entry: name it after the plugin, never drop it
	// into "Website feeds" where its update would read as a broken feed.
	return { key: source.plugin_id, label: source.plugin_id.replace(/[_-]+/g, ' ') };
}

/**
 * Containers by platform, in a stable order: Substack, the known plugin
 * containers, any other plugin, then plain feeds. An empty container is left out.
 */
export function groupSources(sources: Source[]): SourceGroup[] {
	const order = ['substack', 'news', 'events', 'anime', 'video'];
	const groups = new Map<string, SourceGroup>();
	for (const source of sources) {
		const { key, label } = groupOf(source);
		const group = groups.get(key) ?? { key, label, sources: [] };
		group.sources.push(source);
		groups.set(key, group);
	}
	return [...groups.values()].sort((a, b) => {
		const rank = (key: string) => {
			const at = order.indexOf(key);
			if (at !== -1) return at;
			return 90;
		};
		const byRank = rank(a.key) - rank(b.key);
		if (byRank !== 0) return byRank;
		return a.label.localeCompare(b.label);
	});
}

/**
 * Common sites a pasted link is never a readable feed for. Kept in step with
 * `UNSUPPORTED_HOSTS` in `backend/app/core/sources/__init__.py`, which is the
 * authority: this list only lets the page name the site without a round trip.
 */
const UNSUPPORTED_HOSTS = [
	'youtube.com',
	'youtu.be',
	'vimeo.com',
	'twitch.tv',
	'netflix.com',
	'facebook.com',
	'fb.com',
	'fb.me',
	'instagram.com',
	'twitter.com',
	'x.com',
	'threads.net',
	'tiktok.com',
	'linkedin.com',
	'pinterest.com',
	'snapchat.com',
	'whatsapp.com',
	'discord.com',
	'discord.gg',
	't.me',
	'telegram.org',
	'amazon.com',
	'ebay.com',
	'google.com'
];

/** The blocked sites that do serve feeds at an address of their own. */
const SOME_FEEDS = ['youtube.com', 'vimeo.com', 'google.com'];

const onList = (host: string, names: string[]) =>
	names.some((name) => host === name || host.endsWith(`.${name}`));

/** Whether an address reads like a feed's own address, not a web page. */
export function looksLikeFeedAddress(pathAndQuery: string): boolean {
	const value = pathAndQuery.toLowerCase();
	const path = value.split('?')[0];
	return (
		['.rss', '.xml', '.atom'].some((suffix) => path.endsWith(suffix)) ||
		['/feed', '/rss', '/atom', 'videos.xml', 'format=rss', 'format=atom'].some((marker) =>
			value.includes(marker)
		)
	);
}

export type Detected =
	| { kind: 'allevents'; city: string }
	| { kind: 'anilist'; username: string }
	| { kind: 'youtube'; url: string }
	| { kind: 'google_news'; feed: string }
	| { kind: SourceKind }
	| { error: string };

/**
 * Which plugin takes what was pasted, from the text alone: the API never
 * fetches (ADR-0009), so a link is never opened here. A handle or a
 * `*.substack.com` address is a Substack. An `allevents.in/<city>` link is an
 * AllEvents source, and the city is read from the path. An
 * `anilist.co/user/<name>` link is an AniList source. A YouTube channel,
 * playlist or video link is a YouTube source (ADR-0046). A Google News topic or
 * search link is a Google News source (ADR-0078). Any other link is
 * taken as a feed and shows a failing status if it is not one. A platform
 * with no plugin is named.
 */
/**
 * The tags a reader typed while adding a source: one per comma, trimmed, with
 * blanks dropped. The paper trims, deduplicates and bounds them again, so this
 * only spares the reader a second pass.
 */
export function parseTags(text: string): string[] {
	return text
		.split(',')
		.map((part) => part.trim())
		.filter(Boolean);
}

/**
 * The tag a new source starts with, so the add form can show what leaving the
 * field blank will do. It mirrors the service's seed: `substack`, `feed`, or
 * the plugin's own id.
 */
export function seedTagFor(
	kind: 'substack' | 'feed' | 'allevents' | 'anilist' | 'youtube' | 'google_news'
): string {
	if (kind === 'substack') return 'substack';
	if (kind === 'allevents') return 'all_events';
	// A plugin's own kind seeds its own tag, which is what a blank field means.
	return kind;
}

export function detectSource(typed: string): Detected {
	// A protocol-relative paste ("//allevents.in/blacksburg") is the same link.
	const value = typed.trim().replace(/^\/\//, 'https://');
	if (!value) return { error: 'Paste a link first.' };
	if (/^@?[a-z0-9-]{1,63}$/i.test(value)) return { kind: 'substack' };
	if (/\s/.test(value) || /^(ftp|file):/i.test(value)) {
		return { error: 'That is not a link we can read.' };
	}
	const parts = /^(?:[a-z][a-z0-9+.-]*:\/\/)?(?:www\.)?([^/?#:]+)(\S*)/i.exec(value);
	const host = parts?.[1]?.toLowerCase();
	if (!host || !host.includes('.')) return { error: 'That is not a link we can read.' };
	const allevents = parseAlleventsCity(value);
	if (allevents !== null) {
		return 'error' in allevents
			? { error: allevents.error }
			: { kind: 'allevents', city: allevents.city };
	}
	const anilist = parseAnilistUser(value);
	if (anilist !== null) {
		return 'error' in anilist
			? { error: anilist.error }
			: { kind: 'anilist', username: anilist.username };
	}
	// Before the unsupported list, which still names YouTube for the feed and
	// Substack adds: a YouTube link goes to the YouTube plugin.
	const youtube = parseYoutubeLink(value);
	if (youtube !== null) {
		return 'error' in youtube ? { error: youtube.error } : { kind: 'youtube', url: youtube.url };
	}
	// Also before the unsupported list, which names google.com for the feed add.
	const news = parseGoogleNewsLink(value);
	if (news !== null) {
		return 'error' in news ? { error: news.error } : { kind: 'google_news', feed: news.feed };
	}
	// Spotify is added by connecting an account, not by a link (ADR-0118): a link
	// names one artist or show, and the source reads everything the account follows.
	if (onList(host, ['spotify.com'])) {
		return {
			error:
				'Spotify is added by connecting your account: open Add a source, then Spotify, then Connect Spotify.'
		};
	}
	if (
		onList(host, UNSUPPORTED_HOSTS) &&
		!(onList(host, SOME_FEEDS) && looksLikeFeedAddress(parts?.[2] ?? ''))
	) {
		return { error: `No plugin found for ${host}.` };
	}
	const path = (parts?.[2] ?? '').split(/[?#]/)[0];
	if (host === 'substack.com') {
		// Substack's own site (ADR-0077): a writer's profile, `/@name`, is a
		// Substack (the plugin looks up which publication it writes). Any other
		// page, like the app's `/home/post/p-…`, names no publication.
		return SUBSTACK_PROFILE.test(path) ? { kind: 'substack' } : { error: SUBSTACK_PAGE };
	}
	// `open.substack.com/pub/<name>/…` share links included.
	if (host.endsWith('.substack.com')) return { kind: 'substack' };
	// A post link, `/p/<slug>`, is Substack's shape on any domain: a custom-domain
	// Substack. The plugin passes a feed Substack did not make through unfiltered.
	if (SUBSTACK_POST.test(path)) return { kind: 'substack' };
	return { kind: 'feed' };
}

const SUBSTACK_PROFILE = /^\/@[a-z0-9_][a-z0-9_-]{0,62}(?:\/|$)/i;
const SUBSTACK_POST = /^\/p\/[^/]+\/?$/;
const SUBSTACK_PAGE =
	'That Substack link is to a page in the app, not a publication. Paste the publication’s own link, like name.substack.com, or the writer’s profile, substack.com/@name.';

/**
 * A weather location label, or any city the user types, into the slug the
 * allevents.in URL uses: lowercase, one run of dashes between words. A
 * weather label is `"City, State, Country"` and only the city part is used.
 * `"Blacksburg, Virginia, United States"` -> `"blacksburg"`,
 * `"Washington DC"` -> `"washington-dc"`.
 */
export function citySlug(label: string): string {
	return label
		.split(',')[0]
		.trim()
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, '-')
		.replace(/^-+|-+$/g, '');
}

/** The display name a city slug becomes: `"blacksburg"` -> `"Blacksburg"`.
 * Used as a new source's name, so the name never exceeds the API's.
 */
export function cityName(slug: string): string {
	return slug
		.split('-')
		.filter(Boolean)
		.map((part) => part[0].toUpperCase() + part.slice(1))
		.join(' ');
}

/**
 * The setup card's link-or-city input into the city slug it stores: a full
 * allevents.in link gives the first path segment (`https://allevents.in/
 * blacksburg/all?ref=…` -> `blacksburg`), anything else is slugged whole
 * (the user typed a city, so `"Blacksburg, Virginia"` -> `blacksburg`).
 *
 * The slug is the source's identity, so the answer is either a slug or a typed
 * reason, never a guess. Delegates to `parseAlleventsCity`, the same parse
 * `detectSource` uses: one rule, one place.
 */
export function cityFromInput(value: string): { city: string } | { error: string } {
	const trimmed = value.trim();
	if (!trimmed) return { error: 'Paste the city link, or type the city.' };
	const parsed = parseAlleventsCity(trimmed);
	if (parsed !== null) return parsed;
	// A link to some other site is not a city, and slugging it would store
	// "https-example-com" as the source's identity.
	if (/^(?:https?:)?\/\//i.test(trimmed) || /^[a-z0-9.-]+\.[a-z]{2,}(?:\/|$)/i.test(trimmed)) {
		return { error: 'That link is not an allevents.in city page.' };
	}
	const city = citySlug(trimmed.replace(/^\/+/, ''));
	if (!city) return { error: 'Type the city, like blacksburg.' };
	if (city.length > MAX_CITY_SLUG) return { error: 'That city is too long.' };
	return { city };
}

/** Longest city slug the plugin's schema accepts (`config.schema.json`). */
const MAX_CITY_SLUG = 63;

const ALLEVENTS_HOST = /^(?:[a-z0-9-]+\.)*allevents\.in$/i;

/**
 * One allevents.in parse for every caller. Returns `null` when the value is not
 * an allevents address at all, and a typed reason when it is one but names no
 * usable city.
 *
 * A bare host (`allevents.in/blacksburg`) counts as the city page; a plain
 * city name does not. Dashes are part of the slug, never separators:
 * `winston-salem` is one city.
 */
export function parseAlleventsCity(
	value: string
): { city: string } | { error: string } | null {
	const trimmed = value.trim();
	const hasScheme = /^(?:https?:)?\/\//i.test(trimmed);
	if (hasScheme) {
		// A pasted protocol-relative link ("//allevents.in/…") gets a scheme.
		const asUrl = trimmed.startsWith('//') ? `https:${trimmed}` : trimmed;
		const parts = /^(?:[a-z][a-z0-9+.-]*:\/\/)?(?:www\.)?([^/?#:]*)?(\S*)/i.exec(asUrl);
		if (!ALLEVENTS_HOST.test(parts?.[1] ?? '')) return null;
		return cityOfPath(parts?.[2] ?? '');
	}
	if (/^(?:www\.)?(?:[a-z0-9-]+\.)*allevents\.in(?:\/|$)/i.test(trimmed)) {
		return cityOfPath(trimmed.slice(trimmed.indexOf('/')));
	}
	return null;
}

/** The first path segment of an allevents.in address, as its city slug. */
function cityOfPath(path: string): { city: string } | { error: string } {
	const city = path
		.split(/[?#]/)[0]
		.replace(/^\/+/, '')
		.split('/')[0]
		?.toLowerCase();
	if (!city || !/^[a-z0-9][a-z0-9-]*$/.test(city)) {
		return { error: 'That needs a city, like https://allevents.in/blacksburg.' };
	}
	if (city.length > MAX_CITY_SLUG) return { error: 'That city is too long.' };
	return { city };
}

const YOUTUBE_HOST = /^(?:(?:www|m|music)\.)?youtube\.com$/i;
const YOUTU_BE = /^(?:www\.)?youtu\.be$/i;
const VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
const CHANNEL_ID = /^UC[A-Za-z0-9_-]{22}$/;
const PLAYLIST_ID = /^[A-Za-z0-9_-]{10,64}$/;
const YOUTUBE_NAME = /^[^/?#\s]{1,100}$/;
const SITE = 'https://www.youtube.com';
const YOUTUBE_HELP = 'Paste a YouTube channel, playlist or video link, like https://www.youtube.com/@name.';

/**
 * One YouTube parse for every caller: any link a reader might paste, as the
 * one canonical address the `youtube` plugin stores (its schema's pattern).
 * `null` when the value is not a YouTube address at all; a typed reason when
 * it is one but names nothing to follow.
 *
 * - channels: `/@handle` (lowercased: handles are case-insensitive),
 *   `/channel/UC…`, `/c/name`, `/user/name`, and the channel's `videos.xml`;
 * - playlists: `/playlist?list=…` and the playlist's `videos.xml`;
 * - a video (`/watch?v=`, `youtu.be/`, `/shorts/`, `/live/`, `/embed/`):
 *   kept as the video's address; the plugin follows the channel that posted it.
 */
export function parseYoutubeLink(value: string): { url: string } | { error: string } | null {
	const trimmed = value.trim().replace(/^\/\//, 'https://');
	const withScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
	let url: URL;
	try {
		url = new URL(withScheme);
	} catch {
		return null;
	}
	const host = url.hostname;
	if (YOUTU_BE.test(host)) {
		const id = url.pathname.split('/').filter(Boolean)[0] ?? '';
		return VIDEO_ID.test(id) ? { url: `${SITE}/watch?v=${id}` } : { error: YOUTUBE_HELP };
	}
	if (!YOUTUBE_HOST.test(host)) return null;
	const segments = url.pathname.split('/').filter(Boolean).map(decodeURIComponent);
	const [first = '', second = ''] = segments;
	const params = url.searchParams;
	if (first.startsWith('@') && YOUTUBE_NAME.test(first.slice(1))) {
		return { url: `${SITE}/${first.toLowerCase()}` };
	}
	if (first === 'channel' && CHANNEL_ID.test(second)) return { url: `${SITE}/channel/${second}` };
	if ((first === 'c' || first === 'user') && YOUTUBE_NAME.test(second)) {
		return { url: `${SITE}/${first}/${second}` };
	}
	if (first === 'playlist' && PLAYLIST_ID.test(params.get('list') ?? '')) {
		return { url: `${SITE}/playlist?list=${params.get('list')}` };
	}
	if (first === 'watch' && VIDEO_ID.test(params.get('v') ?? '')) {
		return { url: `${SITE}/watch?v=${params.get('v')}` };
	}
	if (['shorts', 'live', 'embed'].includes(first) && VIDEO_ID.test(second)) {
		return { url: `${SITE}/watch?v=${second}` };
	}
	if (first === 'feeds' && second === 'videos.xml') {
		const channel = params.get('channel_id') ?? '';
		const playlist = params.get('playlist_id') ?? '';
		const user = params.get('user') ?? '';
		if (CHANNEL_ID.test(channel)) return { url: `${SITE}/channel/${channel}` };
		if (PLAYLIST_ID.test(playlist)) return { url: `${SITE}/playlist?list=${playlist}` };
		if (YOUTUBE_NAME.test(user)) return { url: `${SITE}/user/${user}` };
	}
	return { error: YOUTUBE_HELP };
}

/**
 * The YouTube setup card's input: any link `parseYoutubeLink` reads, or a bare
 * `@handle`. A link to another site is refused, never turned into a channel.
 */
export function youtubeFromInput(value: string): { url: string } | { error: string } {
	const trimmed = value.trim();
	if (!trimmed) return { error: 'Paste a YouTube channel, playlist or video link.' };
	if (/^@[^/?#\s]{1,100}$/.test(trimmed)) return { url: `${SITE}/${trimmed.toLowerCase()}` };
	const parsed = parseYoutubeLink(trimmed);
	if (parsed !== null) return parsed;
	return { error: 'That link is not a YouTube channel, playlist or video.' };
}

/** A new YouTube source's name, from its address: `@mkbhd`, a name, or a kind. */
export function youtubeName(url: string): string {
	const path = url.replace(SITE, '');
	if (path.startsWith('/@')) return path.slice(1);
	const named = /^\/(?:c|user)\/(.+)$/.exec(path);
	if (named) return named[1];
	if (path.startsWith('/playlist')) return 'YouTube playlist';
	return 'YouTube channel';
}

/**
 * Google News's topics, as the `google_news` plugin names them (ADR-0078), with
 * the words a reader may type for each.
 */
export const GOOGLE_NEWS_TOPICS: Record<string, string> = {
	world: 'WORLD',
	nation: 'NATION',
	'u.s.': 'NATION',
	us: 'NATION',
	business: 'BUSINESS',
	technology: 'TECHNOLOGY',
	tech: 'TECHNOLOGY',
	entertainment: 'ENTERTAINMENT',
	sports: 'SPORTS',
	science: 'SCIENCE',
	health: 'HEALTH'
};
const NEWS_HOST = /^news\.google\.com$/i;
const NEWS_TOPIC_ID = /^[A-Za-z0-9_-]{10,200}$/;
const NEWS_SEARCH_MAX = 200;
const NEWS_HELP = 'Pick a topic, like Technology, or type the words to search for.';

/**
 * One Google News parse for every caller: a pasted news.google.com link as the
 * `feed` value the plugin stores. `null` when it is not a Google News address;
 * a typed reason when it is one but names no topic or search (the front page,
 * a single story).
 */
export function parseGoogleNewsLink(value: string): { feed: string } | { error: string } | null {
	const trimmed = value.trim().replace(/^\/\//, 'https://');
	const withScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
	let url: URL;
	try {
		url = new URL(withScheme);
	} catch {
		return null;
	}
	if (!NEWS_HOST.test(url.hostname)) return null;
	const segments = url.pathname.split('/').filter(Boolean);
	const path = segments[0] === 'rss' ? segments.slice(1) : segments;
	if (path[0] === 'search') return newsSearch(url.searchParams.get('q') ?? '');
	if (path[0] === 'topics' && NEWS_TOPIC_ID.test(path[1] ?? '')) {
		return { feed: `topic-id:${path[1]}` };
	}
	if (path[0] === 'headlines' && path[1] === 'section' && path[2] === 'topic') {
		const topic = (path[3] ?? '').toUpperCase();
		if (Object.values(GOOGLE_NEWS_TOPICS).includes(topic)) return { feed: `topic:${topic}` };
	}
	return { error: NEWS_HELP };
}

function newsSearch(words: string): { feed: string } | { error: string } {
	const query = words.split(/\s+/).filter(Boolean).join(' ');
	if (!query) return { error: NEWS_HELP };
	if (query.length > NEWS_SEARCH_MAX) return { error: 'Those search words are too long.' };
	return { feed: `search:${query}` };
}

/**
 * The Google News setup card's input: a topic's name (any case, a few aliases),
 * a Google News link, or else the words to search for.
 */
export function googleNewsFromInput(value: string): { feed: string } | { error: string } {
	const trimmed = value.trim();
	if (!trimmed) return { error: NEWS_HELP };
	const topic = GOOGLE_NEWS_TOPICS[trimmed.toLowerCase()];
	if (topic) return { feed: `topic:${topic}` };
	const parsed = parseGoogleNewsLink(trimmed);
	if (parsed !== null) return parsed;
	if (/^(?:https?:)?\/\//i.test(trimmed)) {
		return { error: 'That link is not a Google News topic or search.' };
	}
	return newsSearch(trimmed);
}

/** A new Google News source's name: "Google News · Technology", "… · climate change". */
export function googleNewsName(feed: string): string {
	const [kind, ...rest] = feed.split(':');
	const value = rest.join(':');
	if (kind === 'topic') return `Google News · ${value[0]}${value.slice(1).toLowerCase()}`;
	if (kind === 'search') return `Google News · ${value}`.slice(0, 100);
	return 'Google News topic';
}

/** An AniList username as the plugin stores it (`config.schema.json`). */
const ANILIST_NAME = /^[a-z0-9_-]{1,20}$/;
const ANILIST_HOST = /^(?:www\.)?anilist\.co$/i;

/**
 * One AniList parse for every caller. `null` when the value is not an
 * anilist.co address at all; a typed reason when it is one but names no user.
 * `https://anilist.co/user/Name/animelist` -> `name`: AniList names are
 * case-insensitive, and the lowercase name is the source's identity, so
 * `Name` and `name` are one source.
 */
export function parseAnilistUser(value: string): { username: string } | { error: string } | null {
	const trimmed = value.trim().replace(/^\/\//, 'https://');
	const parts = /^(?:https?:\/\/)?([^/?#:\s]+)(\S*)$/i.exec(trimmed);
	if (!parts || !ANILIST_HOST.test(parts[1])) return null;
	const segments = parts[2].split(/[?#]/)[0].split('/').filter(Boolean);
	const name = segments[0]?.toLowerCase() === 'user' ? segments[1]?.toLowerCase() : undefined;
	if (!name || !ANILIST_NAME.test(name)) {
		return { error: 'Paste an AniList profile link, like https://anilist.co/user/yourname.' };
	}
	return { username: name };
}

/**
 * The AniList setup card's input: a profile link, or the username alone
 * (`@` allowed). A link to another site is refused, never slugged into a name.
 */
export function anilistUserFromInput(value: string): { username: string } | { error: string } {
	const trimmed = value.trim();
	if (!trimmed) return { error: 'Paste your AniList profile link, or type your username.' };
	const parsed = parseAnilistUser(trimmed);
	if (parsed !== null) return parsed;
	if (/^(?:https?:)?\/\//i.test(trimmed) || /^[a-z0-9.-]+\.[a-z]{2,}(?:\/|$)/i.test(trimmed)) {
		return { error: 'That link is not an AniList profile.' };
	}
	const name = trimmed.replace(/^@/, '').toLowerCase();
	if (!ANILIST_NAME.test(name)) {
		return { error: 'An AniList username is letters and numbers, up to 20 of them.' };
	}
	return { username: name };
}

export function statusLabel(source: Pick<Source, 'health' | 'last_run_status'>): string {
	if (source.health === 'ok') return 'OK';
	if (source.health === 'degraded') return 'Retrying';
	if (source.health === 'failed') return 'Failing';
	return 'Not fetched';
}

/** A typed failure in a sentence, and what the reader can do about it. */
const ERRORS: Record<string, ErrorNote> = {
	timeout: { text: 'Timed out', retries: true },
	unreachable: { text: 'Could not be reached', retries: true },
	rate_limited: { text: 'Asked us to slow down', retries: true },
	plugin_crash: { text: 'Failed unexpectedly', retries: true },
	// The host answered and refused, so the note names the status it answered
	// with and promises nothing about retrying (docs/adr/0061).
	refused: {
		text: 'Refused our request',
		detail: true,
		then: 'Nothing on your side will fix it.',
		retries: false
	},
	not_found: {
		text: 'Address not found. Check it in Settings',
		retries: false
	},
	parse_error: {
		text: 'Did not return a readable feed. Check the address in Settings',
		retries: false
	},
	auth_required: { text: 'Needs a login. Add it in Settings', retries: false },
	schema_violation: {
		text: 'Its settings are not valid. Check them in Settings',
		retries: false
	}
};

/**
 * A YouTube source that did not answer. The fact only: the plugin reads the
 * public feed when a configured key's API call fails, and it also resolves a
 * channel page, so a key may already be the thing that failed and adding one is
 * never promised to help.
 */
const YOUTUBE_DOWN =
	'YouTube did not answer. This is usually their outage; the next fetch will try again.';

/**
 * The sentence for a YouTube `unreachable`, chosen from what the detail names.
 * The kind says "did not answer"; only the detail says which path did, and each
 * path has its own remedy.
 */
function youTubeUnreachable(detail: string): ErrorNote {
	const named = detail.toLowerCase();
	// The API failed: a key is what stopped answering, so clearing it is the fix.
	if (/\bapi\b|\bquota\b/.test(named)) {
		return {
			text: 'The API key was refused or the quota is spent. Clearing it returns this source to the public feed.',
			retries: false
		};
	}
	// The public feed failed: the API is an option, never a promise.
	if (/\bfeed\b/.test(named)) {
		return {
			text: YOUTUBE_DOWN,
			retries: false,
			then: 'A key in Settings may read the API instead.'
		};
	}
	// A detail that names neither path (a bare `http 503`) leaves the fact alone.
	return { text: YOUTUBE_DOWN, retries: false };
}

const SPOTIFY_RECONNECT =
	'Spotify needs to be connected again. Use Add a source, then Spotify, then Reconnect.';
const SPOTIFY_NOT_ON_APP =
	'This Spotify account has not been added to this app yet. Ask whoever runs this instance.';

/**
 * A Spotify `auth_required` has two remedies (ADR-0118 decision 7): the reader
 * reconnects a revoked account, but only the operator can add an account that
 * is not on this app's allowlist.
 */
function spotifyAuthRequired(detail: string): ErrorNote {
	if (/account not allowed for this app/i.test(detail)) {
		return { text: SPOTIFY_NOT_ON_APP, retries: false };
	}
	return { text: SPOTIFY_RECONNECT, retries: false };
}

/**
 * Where a code means something more specific for one plugin. AniList has no
 * login here (public profiles only, ADR-0045): `auth_required` is a private
 * profile, which only the reader can change, on AniList.
 */
const PLUGIN_ERRORS: Record<string, Record<string, ErrorNote>> = {
	anilist: {
		auth_required: {
			text: 'This AniList profile is private. Make it public on AniList to follow it.',
			retries: false
		},
		not_found: { text: 'There is no AniList user with that name.', retries: false }
	},
	// A topic added from a link is Google's encoded id (ADR-0078).
	google_news: {
		not_found: {
			text: 'Google News does not know that topic any more. Add it again from Google News.',
			retries: false
		}
	},
	// The API key is the only thing a YouTube source can have refused (ADR-0046).
	youtube: {
		// The public feed has outages of hours (ADR-0046). Which path failed is in
		// the run's detail, so the sentence reads it (`youTubeUnreachable`).
		unreachable: { text: YOUTUBE_DOWN, retries: false, byDetail: youTubeUnreachable },
		auth_required: {
			text: 'Google refused the YouTube API key. Replace it in Settings, or clear it to use the public feed.',
			retries: false
		},
		not_found: {
			text: 'YouTube says this channel, playlist or video is missing or private.',
			retries: false
		}
	},
	// `auth_required` here is the connection, not a login typed into the source: it
	// was disconnected or revoked, or the account is not allowed for this app.
	spotify: {
		auth_required: {
			text: SPOTIFY_RECONNECT,
			retries: false,
			byDetail: spotifyAuthRequired
		}
	}
};

const RETRY = 'It will be tried again before your next edition.';

/** One entry of the error tables: what to say, whether it is retried, and what to add. */
type ErrorNote = {
	text: string;
	retries: boolean;
	detail?: boolean;
	then?: string;
	/** A sentence read off the run's detail, for a kind the detail says more about. */
	byDetail?: (detail: string) => ErrorNote;
};

/** The "Last error" line, or null when the source is fine or has no error. */
export function errorNote(
	source: Pick<Source, 'health' | 'last_run_status' | 'last_run_error'> & {
		plugin_id?: string;
		last_run_error_detail?: string | null;
	}
): string | null {
	if (source.health === 'ok' || source.last_run_status !== 'failed') return null;
	// A plugin may explain its own codes better than the host can (ADR-0045, 0046),
	// and the host's table is the fallback so an unlisted plugin still says something.
	const own = source.plugin_id ? PLUGIN_ERRORS[source.plugin_id] : undefined;
	const code = source.last_run_error;
	const entry = code ? (own?.[code] ?? ERRORS[code]) : undefined;
	if (!entry) return 'Could not be fetched.';
	const detail = source.last_run_error_detail ?? null;
	// A kind the detail can explain further (YouTube's `unreachable`) says so here.
	const refined = detail ? entry.byDetail?.(detail) : null;
	const known = refined ?? entry;
	// A plugin's line is a sentence already; the host's is a phrase. Only the phrase
	// needs the full stop, and a status detail belongs inside it, not after it.
	let text = known.text;
	if (known.detail && detail) {
		text = `${text.replace(/\.$/, '')} (${detail}).`;
	} else if (!text.endsWith('.')) {
		text = `${text}.`;
	}
	if (known.then) text = `${text} ${known.then}`;
	if (known.retries && source.health === 'degraded') text = `${text} ${RETRY}`;
	return text;
}

/** What an empty feed says: the paper keeps only items it has the full text of. */
const EMPTY_FEED = 'No full articles in this feed, so it adds nothing to your paper.';

/** What an empty plugin source says when the plugin has no wording of its own. */
const EMPTY_PLUGIN = 'Nothing to print from this source yet.';

/**
 * What an empty source says, per plugin. A healthy source with no items is
 * allowed (`allow_empty`), so a quiet plugin source states its own fact and
 * never a problem: AllEvents has no event in the reader's window, YouTube no
 * video since the last edition, AniList nothing new on the list.
 */
const EMPTY_NOTES: Record<string, string> = {
	all_events: 'No events in your window right now.',
	youtube: 'No videos since the last edition.',
	anilist: 'Nothing new on this list.'
};

/**
 * The note for a source that reads fine but gives the paper nothing: a feed of
 * headlines and links yields no items, and a plugin's own sentence says what it
 * would have printed. Null for any other source.
 */
export function emptyNote(
	source: Pick<Source, 'health' | 'last_run_items'> & { plugin_id?: string }
): string | null {
	if (source.health !== 'ok' || source.last_run_items !== 0) return null;
	const plugin = source.plugin_id;
	// A feed, and a Substack (a feed too, ADR-0043), has articles to have none of.
	if (!plugin || plugin === 'rss' || plugin === 'substack') return EMPTY_FEED;
	return EMPTY_NOTES[plugin] ?? EMPTY_PLUGIN;
}

/** "Never" for a source that has not worked yet, otherwise the formatted time. */
export function lastSuccessText(iso: string | null | undefined, format: (d: Date) => string) {
	return iso ? format(new Date(iso)) : 'Never';
}

/** The reader's own date and clock: one voice for every surface that states a fetch time. */
const FETCH_TIME = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
export function fetchFormat(at: Date): string {
	return FETCH_TIME.format(at);
}

/**
 * When one source was last fetched successfully, from the page's own rows: a
 * source settings card is opened over a page that already holds them. Null when
 * the row is gone or the fetch never worked, so `lastSuccessText` says "Never".
 */
export function lastSuccessOf(sources: Source[], id: string | null | undefined): string | null {
	return (id && sources.find((one) => one.id === id)?.last_success_at) || null;
}

/** The host a feed lives on, for the line under a source's name. */
export function feedHost(url: string | null | undefined): string {
	if (!url) return '';
	try {
		return new URL(url).host;
	} catch {
		return '';
	}
}

/** The suggestion cards the current platform or all-suggestions view shows. */
export function visibleCatalog(
	catalog: SourceCatalogItem[],
	shown: string,
	query: string,
	onlyAdded: boolean
): SourceCatalogItem[] {
	const q = query.trim().toLowerCase();
	return catalog.filter((entry) => {
		const text = `${entry.name} ${entry.topic ?? ''} ${entry.description}`.toLowerCase();
		const inShown = shown === 'all' || shown !== 'substack' || entry.plugin_id === 'substack';
		return inShown && (!q || text.includes(q)) && (!onlyAdded || entry.added_to_paper);
	});
}

/** The catalog entry the user typed, by name or slug, ignoring case. */
export function findStarter(catalog: SourceCatalogItem[], typed: string): SourceCatalogItem | undefined {
	const wanted = typed.trim().toLowerCase();
	if (!wanted) return undefined;
	return catalog.find(
		(entry) => entry.name.toLowerCase() === wanted || entry.id.toLowerCase() === wanted
	);
}

/** What the add, fetch-now and remove actions answer with (`lib/server/sourceActions.ts`). */
export type SourceFormResult =
	| { action: 'addSource'; message: string; source: string; card?: boolean }
	| { action: 'addSource'; added: string; already: boolean }
	| { action: 'fetchNow'; id: string; message: string }
	| { action: 'fetchNow'; id: string; finished: boolean }
	| { action: 'removeSource'; id: string; message: string }
	| { action: 'removeSource'; removed: string }
	| { action: 'channels'; message: string }
	| { action: 'channels'; saved: boolean; message: string };

/** A page's whole form result, which may also hold another action's answer. */
export type ActionResultLike = { action?: unknown; [key: string]: unknown };

const SOURCE_ACTIONS = ['addSource', 'fetchNow', 'removeSource', 'channels'];

/** The part of a page's form result that is about sources, or null. */
export function asSourceResult(form: ActionResultLike | null | undefined): SourceFormResult | null {
	return form && typeof form.action === 'string' && SOURCE_ACTIONS.includes(form.action)
		? (form as SourceFormResult)
		: null;
}
