/**
 * What the source list says about each source, in plain words.
 *
 * Pure, so the wording is unit-tested. Health comes from the API
 * (`unknown | ok | degraded | failed`, docs/plugins.md §6); the error is a
 * typed code, never prose.
 */
import type { PluginOut, Source, StarterSource } from './types';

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
	anilist: { key: 'anime', label: 'Anime & manga' }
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
	const order = ['substack', 'events', 'anime'];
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

/** Whether the reader already follows a catalog entry (by its feed, or its name). */
export function isAdded(entry: StarterSource, sources: Source[]): boolean {
	const name = entry.name.toLowerCase();
	return sources.some(
		(source) => source.feed_url === entry.feed_url || source.name.toLowerCase() === name
	);
}

/**
 * Common sites a pasted link is never a readable feed for. Kept in step with
 * `UNSUPPORTED_HOSTS` in `backend/app/core/sources/__init__.py`, which is the
 * authority: this list only lets the page name the site without a round trip.
 */
const UNSUPPORTED_HOSTS = [
	'youtube.com',
	'youtu.be',
	'spotify.com',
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
	| { kind: SourceKind }
	| { error: string };

/**
 * Which plugin takes what was pasted, from the text alone: the API never
 * fetches (ADR-0009), so a link is never opened here. A handle or a
 * `*.substack.com` address is a Substack. An `allevents.in/<city>` link is an
 * AllEvents source, and the city is read from the path. An
 * `anilist.co/user/<name>` link is an AniList source. Any other link is
 * taken as a feed and shows a failing status if it is not one. A platform
 * with no plugin is named.
 */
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
	if (
		onList(host, UNSUPPORTED_HOSTS) &&
		!(onList(host, SOME_FEEDS) && looksLikeFeedAddress(parts?.[2] ?? ''))
	) {
		return { error: `No plugin found for ${host}.` };
	}
	return { kind: host.endsWith('.substack.com') ? 'substack' : 'feed' };
}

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
const ERRORS: Record<string, { text: string; retries: boolean }> = {
	timeout: { text: 'Timed out.', retries: true },
	unreachable: { text: 'Could not be reached.', retries: true },
	rate_limited: { text: 'Asked us to slow down.', retries: true },
	plugin_crash: { text: 'Failed unexpectedly.', retries: true },
	not_found: {
		text: 'Address not found. Check it in Settings.',
		retries: false
	},
	parse_error: {
		text: 'Did not return a readable feed. Check the address in Settings.',
		retries: false
	},
	auth_required: { text: 'Needs a login. Add it in Settings.', retries: false },
	schema_violation: {
		text: 'Its settings are not valid. Check them in Settings.',
		retries: false
	}
};

/**
 * Where a code means something more specific for one plugin. AniList has no
 * login here (public profiles only, ADR-0045): `auth_required` is a private
 * profile, which only the reader can change, on AniList.
 */
const PLUGIN_ERRORS: Record<string, Record<string, { text: string; retries: boolean }>> = {
	anilist: {
		auth_required: {
			text: 'This AniList profile is private. Make it public on AniList to follow it.',
			retries: false
		},
		not_found: { text: 'There is no AniList user with that name.', retries: false }
	}
};

const RETRY = 'It will be tried again before your next edition.';

/** The "Last error" line, or null when the source is fine or has no error. */
export function errorNote(
	source: Pick<Source, 'health' | 'last_run_status' | 'last_run_error'> & { plugin_id?: string }
): string | null {
	if (source.health === 'ok' || source.last_run_status !== 'failed') return null;
	const own = source.plugin_id ? PLUGIN_ERRORS[source.plugin_id] : undefined;
	const code = source.last_run_error;
	const known = code ? (own?.[code] ?? ERRORS[code]) : undefined;
	const text = known?.text ?? 'Could not be fetched.';
	return known?.retries && source.health === 'degraded' ? `${text} ${RETRY}` : text;
}

/**
 * The note for a source that reads fine but gives the paper nothing: the reader
 * keeps only entries with full article text, so a feed of headlines and links
 * yields no items. Null for any other source.
 */
export function emptyNote(source: Pick<Source, 'health' | 'last_run_items'>): string | null {
	return source.health === 'ok' && source.last_run_items === 0
		? 'No full articles in this feed, so it adds nothing to your paper.'
		: null;
}

/** "Never" for a source that has not worked yet, otherwise the formatted time. */
export function lastSuccessText(iso: string | null | undefined, format: (d: Date) => string) {
	return iso ? format(new Date(iso)) : 'Never';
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

/** The catalog entry the user typed, by name or alias, ignoring case. */
export function findStarter(catalog: StarterSource[], typed: string): StarterSource | undefined {
	const wanted = typed.trim().toLowerCase();
	if (!wanted) return undefined;
	return catalog.find(
		(entry) => entry.name.toLowerCase() === wanted || entry.alias.toLowerCase() === wanted
	);
}

/** What the add, fetch-now and remove actions answer with (`lib/server/sourceActions.ts`). */
export type SourceFormResult =
	| { action: 'addSource'; message: string; source: string; card?: boolean }
	| { action: 'addSource'; added: string; already: boolean }
	| { action: 'fetchNow'; id: string; message: string }
	| { action: 'fetchNow'; id: string; finished: boolean }
	| { action: 'removeSource'; id: string; message: string }
	| { action: 'removeSource'; removed: string };

/** A page's whole form result, which may also hold another action's answer. */
export type ActionResultLike = { action?: unknown; [key: string]: unknown };

const SOURCE_ACTIONS = ['addSource', 'fetchNow', 'removeSource'];

/** The part of a page's form result that is about sources, or null. */
export function asSourceResult(form: ActionResultLike | null | undefined): SourceFormResult | null {
	return form && typeof form.action === 'string' && SOURCE_ACTIONS.includes(form.action)
		? (form as SourceFormResult)
		: null;
}
