/**
 * What the source list says about each source, in plain words.
 *
 * Pure, so the wording is unit-tested. Health comes from the API
 * (`unknown | ok | degraded | failed`, docs/plugins.md §6); the error is a
 * typed code, never prose.
 */
import type { Source, StarterSource } from './types';

export type SourceKind = 'substack' | 'feed';

/** A container on the sources page: the sources on one platform. */
export interface SourceGroup {
	key: 'substack' | 'feeds' | 'events';
	label: string;
	sources: Source[];
}

/**
 * Containers by platform. Substack sources are tagged by the API; all_events
 * sources are recognized by plugin; everything else is a plain feed. An empty
 * container is left out.
 */
export function groupSources(sources: Source[]): SourceGroup[] {
	const substack = sources.filter((source) => source.tags.includes('substack'));
	const events = sources.filter((source) => source.plugin_id === 'all_events');
	const feeds = sources.filter(
		(source) => !source.tags.includes('substack') && source.plugin_id !== 'all_events'
	);
	const groups: SourceGroup[] = [
		{ key: 'substack', label: 'Substack', sources: substack },
		{ key: 'events', label: 'Local events', sources: events },
		{ key: 'feeds', label: 'Website feeds', sources: feeds }
	];
	return groups.filter((group) => group.sources.length > 0);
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

export type Detected = { kind: 'allevents'; city: string } | { kind: SourceKind } | { error: string };

/**
 * Which plugin takes what was pasted, from the text alone: the API never
 * fetches (ADR-0009), so a link is never opened here. A handle or a
 * `*.substack.com` address is a Substack. An `allevents.in/<city>` link is an
 * AllEvents source, and the city is read from the path. Any other link is
 * taken as a feed and shows a failing status if it is not one. A platform
 * with no plugin is named.
 */
export function detectSource(typed: string): Detected {
	const value = typed.trim();
	if (!value) return { error: 'Paste a link first.' };
	if (/^@?[a-z0-9-]{1,63}$/i.test(value)) return { kind: 'substack' };
	if (/\s/.test(value) || /^(ftp|file):/i.test(value)) {
		return { error: 'That is not a link we can read.' };
	}
	const parts = /^(?:[a-z][a-z0-9+.-]*:\/\/)?(?:www\.)?([^/?#:]+)(\S*)/i.exec(value);
	const host = parts?.[1]?.toLowerCase();
	if (!host || !host.includes('.')) return { error: 'That is not a link we can read.' };
	if (host === 'allevents.in' || host.endsWith('.allevents.in')) {
		// The city is the first path segment, whole: https://allevents.in/
		// winston-salem is one city. Dashes are part of the slug, not separators.
		const city = (parts?.[2] ?? '')
			.split(/[?#]/)[0]
			.replace(/^\/+/, '')
			.split('/')[0]
			?.toLowerCase();
		if (!city || !/^[a-z0-9][a-z0-9-]*$/.test(city)) {
			return { error: 'That needs a city, like https://allevents.in/blacksburg.' };
		}
		return { kind: 'allevents', city };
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
 * The slug is the source's identity, so the answer is either a slug or a
 * typed reason, never a guess.
 */
export function cityFromInput(value: string): { city: string } | { error: string } {
	const trimmed = value.trim();
	if (!trimmed) return { error: 'Paste the city link, or type the city.' };
	if (/^(?:https?:)?\/\//i.test(trimmed)) {
		// A pasted protocol-relative link ("//allevents.in/…") gets a scheme.
		const asUrl = trimmed.startsWith('//') ? `https:${trimmed}` : trimmed;
		const parts = /^(?:[a-z][a-z0-9+.-]*:\/\/)?(?:www\.)?([^/?#:]*)?(\S*)/i.exec(asUrl);
		const host = parts?.[1]?.toLowerCase() ?? '';
		if (!host || !(host === 'allevents.in' || host.endsWith('.allevents.in'))) {
			return { error: 'That link is not an allevents.in city page.' };
		}
		const city = parts?.[2]
			.replace(/^\/+/, '')
			.split('/')[0]
			?.toLowerCase();
		if (!city || !/^[a-z0-9][a-z0-9-]*$/.test(city)) {
			return { error: 'That link needs a city, like https://allevents.in/blacksburg.' };
		}
		if (city.length > 63) return { error: 'That city is too long.' };
		// Dashes are not separators: "winston-salem" is one city.
		return { city };
	}
	// A pasted host ("allevents.in/blacksburg", no scheme) is the same city
	// page, not a city name: the city is the first path segment, whole.
	if (/^(?:www\.)?(?:[a-z0-9-]+\.)?allevents\.in\//i.test(trimmed)) {
		const city = citySlug(trimmed.split('/').slice(1).join('/') || '');
		if (!city) return { error: 'That link needs a city, like https://allevents.in/blacksburg.' };
		if (city.length > 63) return { error: 'That city is too long.' };
		return { city };
	}
	const city = citySlug(trimmed.replace(/^\//, ''));
	if (!city) return { error: 'Type the city, like blacksburg.' };
	if (city.length > 63) return { error: 'That city is too long.' };
	return { city };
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

const RETRY = 'It will be tried again before your next edition.';

/** The "Last error" line, or null when the source is fine or has no error. */
export function errorNote(
	source: Pick<Source, 'health' | 'last_run_status' | 'last_run_error'>
): string | null {
	if (source.health === 'ok' || source.last_run_status !== 'failed') return null;
	const known = source.last_run_error ? ERRORS[source.last_run_error] : undefined;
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
