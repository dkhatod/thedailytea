import { describe, expect, it } from 'vitest';
import {
	anilistUserFromInput,
	googleNewsFromInput,
	googleNewsName,
	parseGoogleNewsLink,
	parseYoutubeLink,
	youtubeFromInput,
	youtubeName,
	asSourceResult,
	cityFromInput,
	cityName,
	citySlug,
	detectSource,
	emptyNote,
	groupOf,
	errorNote,
	feedHost,
	findStarter,
	groupSources,
	isAdded,
	lastSuccessText,
	lastSuccessOf,
	parseTags,
	seedTagFor,
	setupPlugins,
	statusLabel
} from './sources';
import type { PluginOut, Source } from './types';

type PluginFixture = PluginOut & {
	capabilities: { url_extract: boolean; connect: boolean; auth_kind: string; render: boolean };
};

describe('plugins that get a generic setup card', () => {
	const plugin = (id: string): PluginFixture => ({
		id,
		name: id,
		version: '1.0.0',
		config_schema: {},
		timeout_s: 30,
		capabilities: { url_extract: false, connect: false, auth_kind: 'none', render: false }
	});

	it('leaves out substack, which has its own platform (ADR-0043)', () => {
		// Kept in, it would be a second "Substack" platform with the same key,
		// and a setup card that adds a Substack around its own add flow.
		const ids = setupPlugins([
			plugin('all_events'),
			plugin('anilist'),
			plugin('google_news'),
			plugin('rss'),
			plugin('substack'),
			plugin('youtube')
		]).map((p) => p.id);
		expect(ids).toEqual(['all_events', 'anilist', 'google_news', 'rss', 'youtube']);
	});
});

const base = {
	health: 'ok',
	last_run_status: 'ok',
	last_run_error: null,
	last_run_error_detail: null
};

describe('status label', () => {
	it('names each health in a word', () => {
		expect(statusLabel({ ...base })).toBe('OK');
		expect(statusLabel({ ...base, health: 'degraded' })).toBe('Retrying');
		expect(statusLabel({ ...base, health: 'failed' })).toBe('Failing');
		expect(statusLabel({ health: 'unknown', last_run_status: null })).toBe('Not fetched');
	});
});

describe('error note', () => {
	it('says nothing for a healthy source', () => {
		expect(errorNote({ ...base })).toBeNull();
	});

	it('names a private AniList profile, not a missing login', () => {
		// AniList sources have no login (ADR-0045): "Add it in Settings" would
		// send the reader looking for a field that does not exist.
		const failed = {
			health: 'failed',
			last_run_status: 'failed',
			last_run_error: 'auth_required'
		};
		expect(errorNote({ ...failed, plugin_id: 'youtube' })).toMatch(/refused the YouTube API key/);
		expect(errorNote({ ...failed, plugin_id: 'anilist' })).toBe(
			'This AniList profile is private. Make it public on AniList to follow it.'
		);
		expect(errorNote({ ...failed, plugin_id: 'substack' })).toBe(
			'Needs a login. Add it in Settings.'
		);
		// A code AniList does not override keeps the general sentence.
		expect(errorNote({ ...failed, last_run_error: 'parse_error', plugin_id: 'anilist' })).toBe(
			'Did not return a readable feed. Check the address in Settings.'
		);
	});

	it('says a timeout will be retried while the source is retrying', () => {
		expect(
			errorNote({
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'timeout',
				last_run_error_detail: null
			})
		).toBe('Timed out. It will be tried again before your next edition.');
	});

	it('does not promise a retry for a problem the reader must fix', () => {
		expect(
			errorNote({
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'not_found',
				last_run_error_detail: null
			})
		).toBe('Address not found. Check it in Settings.');
	});

	it('does not promise a retry once the source is failing', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'timeout',
				last_run_error_detail: null
			})
		).toBe('Timed out.');
	});

	it('has a fallback for a code it does not know', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'something_new',
				last_run_error_detail: null
			})
		).toBe('Could not be fetched.');
	});

	it('names the status a refusing host answered with', () => {
		expect(
			errorNote({
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'refused',
				last_run_error_detail: 'http 400'
			})
		).toBe('Refused our request (http 400). Nothing on your side will fix it.');
	});

	it('never promises a retry for a refusal, even while it is retrying', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'refused',
				last_run_error_detail: 'http 405'
			})
		).not.toContain('tried again');
	});

	it('says a refusal that carried no detail', () => {
		expect(
			errorNote({
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'refused',
				last_run_error_detail: null
			})
		).toBe('Refused our request. Nothing on your side will fix it.');
	});
});

describe('a YouTube source that did not answer', () => {
	// The plugin reads the public feed when a configured key's API call fails,
	// so the kind alone cannot say what to do: the run's detail does.
	const DOWN =
		'YouTube did not answer. This is usually their outage; the next fetch will try again.';
	const unreachable = (last_run_error_detail: string | null) =>
		errorNote({
			health: 'degraded',
			last_run_status: 'failed',
			last_run_error: 'unreachable',
			last_run_error_detail,
			plugin_id: 'youtube'
		});

	it('states the fact, with no advice, when no detail says which path failed', () => {
		expect(unreachable(null)).toBe(DOWN);
		expect(unreachable('http 503')).toBe(DOWN);
	});

	it('offers the API key as a possibility when the public feed is the one that failed', () => {
		expect(unreachable('youtube feed answered 404')).toBe(
			`${DOWN} A key in Settings may read the API instead.`
		);
	});

	it('names clearing the key when the API is the one that failed', () => {
		expect(unreachable('youtube api answered 429')).toBe(
			'The API key was refused or the quota is spent. Clearing it returns this source to the public feed.'
		);
	});

	it('never promises that a key avoids it', () => {
		for (const detail of [null, 'http 503', 'youtube feed answered 404']) {
			expect(unreachable(detail)).not.toMatch(/avoids it|will fix|always/i);
		}
	});
});

describe('a Spotify source that needs a connection', () => {
	// The plugin gives the same typed code for a revoked token and for an
	// account outside this app's allowlist. Only the detail says who can fix it.
	const authRequired = (last_run_error_detail: string) =>
		errorNote({
			health: 'failed',
			last_run_status: 'failed',
			last_run_error: 'auth_required',
			last_run_error_detail,
			plugin_id: 'spotify'
		});

	it('sends an account outside the app allowlist to the operator (ADR-0118)', () => {
		expect(authRequired('http 403: account not allowed for this app')).toBe(
			'This Spotify account has not been added to this app yet. Ask whoever runs this instance.'
		);
	});

	it('still asks for Reconnect when the connection was revoked', () => {
		expect(authRequired('no access token')).toBe(
			'Spotify needs to be connected again. Use Add a source, then Spotify, then Reconnect.'
		);
	});
});

describe('last successful fetch', () => {
	it('says Never before the first success', () => {
		expect(lastSuccessText(null, () => 'x')).toBe('Never');
	});

	it('formats a time with the given formatter', () => {
		expect(lastSuccessText('2026-10-23T10:00:00Z', (d) => String(d.getUTCHours()))).toBe('10');
	});

	it('finds the open card\'s own row, and answers null when there is no clock to show', () => {
		const rows = [src({ id: 'a', last_success_at: '2026-10-23T10:00:00Z' }), src({ id: 'b' })];
		expect(lastSuccessOf(rows, 'a')).toBe('2026-10-23T10:00:00Z');
		// A row that exists but never worked, and a row that is gone: both say Never.
		expect(lastSuccessOf(rows, 'b')).toBeNull();
		expect(lastSuccessOf(rows, 'missing')).toBeNull();
		expect(lastSuccessOf(rows, null)).toBeNull();
	});
});

describe('feed host', () => {
	it('shows the host, and nothing for a missing or broken url', () => {
		expect(feedHost('https://platformer.news/feed')).toBe('platformer.news');
		expect(feedHost(null)).toBe('');
		expect(feedHost('nope')).toBe('');
	});
});

describe('finding a catalog entry', () => {
	const catalog = [
		{
			alias: 'platformer',
			name: 'Platformer',
			genre: 'technology',
			description: 'Technology.',
			feed_url: 'https://platformer.news/feed',
			plugin_id: 'substack'
		}
	];

	it('matches by name or alias, ignoring case and spaces', () => {
		expect(findStarter(catalog, ' platformer ')?.name).toBe('Platformer');
		expect(findStarter(catalog, 'PLATFORMER')?.alias).toBe('platformer');
	});

	it('does not match a partial name or an empty entry', () => {
		expect(findStarter(catalog, 'plat')).toBeUndefined();
		expect(findStarter(catalog, '')).toBeUndefined();
	});
});

describe('reading a page form result', () => {
	it('keeps results about sources', () => {
		const added = { action: 'addSource', added: 'Platformer', already: false };
		expect(asSourceResult(added)).toBe(added);
		expect(asSourceResult({ action: 'removeSource', removed: 'x' })).not.toBeNull();
		expect(asSourceResult({ action: 'fetchNow', id: 's', finished: true })).not.toBeNull();
	});

	it('ignores another action, an empty form and nothing', () => {
		expect(asSourceResult({ action: 'generate', message: 'no' })).toBeNull();
		expect(asSourceResult({})).toBeNull();
		expect(asSourceResult(null)).toBeNull();
		expect(asSourceResult(undefined)).toBeNull();
	});
});

const src = (over: Partial<Source>): Source => ({
	id: 's',
	alias: 'a',
	name: 'A',
	plugin_id: 'rss',
	tags: [],
	channels: [],
	feed_url: 'https://a.example/feed',
	health: 'ok',
	last_run_status: 'ok',
	last_run_error: null,
	last_run_error_detail: null,
	last_run_at: null,
	last_success_at: null,
	last_run_items: 5,
	...over
});

describe('containers by platform', () => {
	it('puts Substacks in one container, local events in their own, other feeds in another', () => {
		const groups = groupSources([
			src({ id: '1', tags: ['substack'] }),
			src({ id: '5', plugin_id: 'anilist' }),
			src({ id: '2', plugin_id: 'all_events' }),
			src({ id: '3' }),
			src({ id: '4', tags: ['substack'] })
		]);
		expect(groups.map((g) => [g.label, g.sources.length])).toEqual([
			['Substack', 2],
			['Local events', 1],
			['Anime & manga', 1],
			['Website feeds', 1]
		]);
	});

	it('leaves out a container with nothing in it', () => {
		expect(groupSources([src({ tags: ['substack'] })]).map((g) => g.key)).toEqual(['substack']);
		expect(groupSources([])).toEqual([]);
	});

	it('gives a plugin with no entry its own container, never the feeds one', () => {
		// A third configured plugin must appear as itself without a frontend
		// change, and its update must not read as a broken website feed.
		const groups = groupSources([
			src({ id: '1' }),
			src({ id: '2', plugin_id: 'local_weather' }),
			src({ id: '3', plugin_id: 'all_events' })
		]);
		expect(groups.map((g) => [g.key, g.label, g.sources.length])).toEqual([
			['events', 'Local events', 1],
			['local_weather', 'local weather', 1],
			['feeds', 'Website feeds', 1]
		]);
	});

	it('keeps Substack a tag, whatever plugin the source came from', () => {
		expect(groupOf(src({ tags: ['substack'] })).key).toBe('substack');
	});
});

describe('which catalog entries are already followed', () => {
	const entry = {
		alias: 'platformer',
		name: 'Platformer',
		genre: 'technology',
		description: 'x.',
		feed_url: 'https://platformer.news/feed',
			plugin_id: 'substack'
	};

	it('matches by feed address or by name', () => {
		expect(isAdded(entry, [src({ feed_url: 'https://platformer.news/feed' })])).toBe(true);
		expect(isAdded(entry, [src({ name: 'platformer', feed_url: 'https://other.example/f' })])).toBe(
			true
		);
		expect(isAdded(entry, [src({})])).toBe(false);
	});
});

describe('a city, as the allevents.in URL spells it', () => {
	it('slugs a label the way the site does', () => {
		expect(citySlug('Blacksburg')).toBe('blacksburg');
		expect(citySlug('  washington DC ')).toBe('washington-dc');
		expect(citySlug('St. Louis')).toBe('st-louis');
		expect(citySlug('Blacksburg, Virginia, United States')).toBe('blacksburg');
		expect(citySlug('')).toBe('');
	});

	it('names a slug for the source list', () => {
		expect(cityName('blacksburg')).toBe('Blacksburg');
		expect(cityName('winston-salem')).toBe('Winston Salem');
	});

	describe('cityFromInput', () => {
		it('reads the city from an allevents.in link, whatever follows it', () => {
			expect(cityFromInput('https://allevents.in/blacksburg')).toEqual({ city: 'blacksburg' });
			expect(cityFromInput('https://allevents.in/blacksburg/all?ref=cityhome_tab')).toEqual({
				city: 'blacksburg'
			});
		});

		describe('typed cities and pasted paths', () => {
			it('slugs them', () => {
				expect(cityFromInput('Blacksburg')).toEqual({ city: 'blacksburg' });
				expect(cityFromInput('/blacksburg')).toEqual({ city: 'blacksburg' });
				// The site's slugs are not the city: a bare host is the city, never a prefix.
				expect(cityFromInput('www.allevents.in/blacksburg/')).toEqual({
					city: 'blacksburg'
				});
				expect(cityFromInput('allevents.in/winston-salem')).toEqual({ city: 'winston-salem' });
			});

			it('refuses non-allevents links with a typed reason', () => {
				expect(cityFromInput('https://example.com/blacksburg')).toEqual({
					error: 'That link is not an allevents.in city page.'
				});
				expect(cityFromInput('example.com/blacksburg')).toEqual({
					error: 'That link is not an allevents.in city page.'
				});
				expect('error' in cityFromInput('https://allevents.in/')).toBe(true);
				expect('error' in cityFromInput('   ')).toBe(true);
			});

			it('uses the one allevents parse the detector uses', () => {
				// Same input, same answer: two parsers drifted apart before.
				for (const value of [
					'https://allevents.in/blacksburg',
					'https://allevents.in/blacksburg/all?ref=cityhome_tab',
					'allevents.in/winston-salem',
					'//allevents.in/blacksburg'
				]) {
					const detected = detectSource(value);
					expect(detected).toEqual({ kind: 'allevents', ...cityFromInput(value) });
				}
			});

			it('refuses a city slug longer than the schema allows', () => {
				const long = `https://allevents.in/${'a'.repeat(64)}`;
				expect(cityFromInput(long)).toEqual({ error: 'That city is too long.' });
			});
		});
	});
});

describe('an AniList profile, as the plugin stores its user', () => {
	it('reads the user from a profile link, lowercased', () => {
		// AniList names are case-insensitive: the lowercase name is one source.
		expect(anilistUserFromInput('https://anilist.co/user/Lif428/')).toEqual({ username: 'lif428' });
		expect(anilistUserFromInput('anilist.co/user/reader/animelist')).toEqual({ username: 'reader' });
		expect(anilistUserFromInput('https://www.anilist.co/user/reader?x=1')).toEqual({
			username: 'reader'
		});
	});

	it('takes a typed username, with or without @', () => {
		expect(anilistUserFromInput('Reader')).toEqual({ username: 'reader' });
		expect(anilistUserFromInput('@reader')).toEqual({ username: 'reader' });
	});

	it('refuses what is not an AniList user', () => {
		expect(anilistUserFromInput('')).toHaveProperty('error');
		expect(anilistUserFromInput('two words')).toHaveProperty('error');
		expect(anilistUserFromInput('a'.repeat(21))).toHaveProperty('error');
		// A link to another site is never slugged into a username.
		expect(anilistUserFromInput('https://example.com/user/reader')).toEqual({
			error: 'That link is not an AniList profile.'
		});
		// An AniList link that is not a profile names what to paste.
		expect(anilistUserFromInput('https://anilist.co/anime/1')).toHaveProperty('error');
	});
});

describe('a YouTube link, as the youtube plugin stores it', () => {
	const channel = 'UCBJycsmduvYEL83R_U4JriQ';

	it('reads every channel form', () => {
		expect(parseYoutubeLink('https://www.youtube.com/@MKBHD/videos')).toEqual({
			url: 'https://www.youtube.com/@mkbhd'
		});
		expect(parseYoutubeLink(`youtube.com/channel/${channel}/featured`)).toEqual({
			url: `https://www.youtube.com/channel/${channel}`
		});
		expect(parseYoutubeLink('https://m.youtube.com/c/mkbhd')).toEqual({
			url: 'https://www.youtube.com/c/mkbhd'
		});
		expect(parseYoutubeLink('https://www.youtube.com/user/marquesbrownlee')).toEqual({
			url: 'https://www.youtube.com/user/marquesbrownlee'
		});
		expect(
			parseYoutubeLink(`https://www.youtube.com/feeds/videos.xml?channel_id=${channel}`)
		).toEqual({ url: `https://www.youtube.com/channel/${channel}` });
	});

	it('reads a playlist and its feed', () => {
		const list = 'PLBsP89CPrMeM2MmF4suOeT0vsic9nEC2Y';
		const url = `https://www.youtube.com/playlist?list=${list}`;
		expect(parseYoutubeLink(`https://music.youtube.com/playlist?list=${list}&si=x`)).toEqual({ url });
		expect(
			parseYoutubeLink(`https://www.youtube.com/feeds/videos.xml?playlist_id=${list}`)
		).toEqual({ url });
	});

	it('keeps a video as its watch address, from any video link', () => {
		const url = 'https://www.youtube.com/watch?v=g6Die8gVFn0';
		for (const link of [
			'https://www.youtube.com/watch?v=g6Die8gVFn0&t=42s',
			'https://youtu.be/g6Die8gVFn0?si=abc',
			'https://www.youtube.com/shorts/g6Die8gVFn0',
			'https://www.youtube.com/live/g6Die8gVFn0',
			'https://www.youtube.com/embed/g6Die8gVFn0'
		]) {
			expect(parseYoutubeLink(link)).toEqual({ url });
		}
	});

	it('names what it cannot follow, and leaves other sites alone', () => {
		expect(parseYoutubeLink('https://www.youtube.com/')).toHaveProperty('error');
		expect(parseYoutubeLink('https://www.youtube.com/watch?v=short')).toHaveProperty('error');
		expect(parseYoutubeLink('https://youtu.be/')).toHaveProperty('error');
		expect(parseYoutubeLink('https://notyoutube.com/@someone')).toBeNull();
		expect(parseYoutubeLink('https://www.youtube.com.evil.example/@x')).toBeNull();
		expect(parseYoutubeLink('https://hnrss.org/frontpage')).toBeNull();
	});

	it('takes a bare @handle in the setup card, and refuses another site', () => {
		expect(youtubeFromInput('@MKBHD')).toEqual({ url: 'https://www.youtube.com/@mkbhd' });
		expect(youtubeFromInput('')).toHaveProperty('error');
		expect(youtubeFromInput('https://vimeo.com/123')).toEqual({
			error: 'That link is not a YouTube channel, playlist or video.'
		});
	});

	it('names a new source from its address', () => {
		expect(youtubeName('https://www.youtube.com/@mkbhd')).toBe('@mkbhd');
		expect(youtubeName('https://www.youtube.com/c/mkbhd')).toBe('mkbhd');
		expect(youtubeName(`https://www.youtube.com/channel/${channel}`)).toBe('YouTube channel');
		expect(youtubeName('https://www.youtube.com/playlist?list=PLx0000000')).toBe('YouTube playlist');
		expect(youtubeName('https://www.youtube.com/watch?v=g6Die8gVFn0')).toBe('YouTube channel');
	});
});

describe('a Google News topic or search, as the google_news plugin stores it', () => {
	const topicId = 'CAAqKggKIiRDQkFTRlFvSUwyMHZNRGRqTVhZU0JXVnVMVlZUR2dKVlV5Z0FQAQ';

	it('reads search and topic links, with or without /rss', () => {
		expect(parseGoogleNewsLink('https://news.google.com/search?q=climate%20change&hl=en-US')).toEqual({
			feed: 'search:climate change'
		});
		expect(parseGoogleNewsLink('news.google.com/rss/search?q=  taylor   swift ')).toEqual({
			feed: 'search:taylor swift'
		});
		expect(parseGoogleNewsLink(`https://news.google.com/topics/${topicId}?hl=en-US`)).toEqual({
			feed: `topic-id:${topicId}`
		});
		expect(
			parseGoogleNewsLink('https://news.google.com/rss/headlines/section/topic/technology')
		).toEqual({ feed: 'topic:TECHNOLOGY' });
	});

	it('names what to do for a Google News page with no topic or search', () => {
		for (const link of [
			'https://news.google.com/',
			'https://news.google.com/search?q=',
			'https://news.google.com/rss/articles/CBMi',
			'https://news.google.com/rss/headlines/section/topic/POLITICS'
		]) {
			expect(parseGoogleNewsLink(link)).toHaveProperty('error');
		}
		// Other hosts are not Google News, look-alikes included.
		expect(parseGoogleNewsLink('https://www.google.com/search?q=x')).toBeNull();
		expect(parseGoogleNewsLink('https://news.google.com.evil.example/search?q=x')).toBeNull();
	});

	it('takes a topic name, an alias, a link, or else search words in the setup card', () => {
		expect(googleNewsFromInput('Technology')).toEqual({ feed: 'topic:TECHNOLOGY' });
		expect(googleNewsFromInput('tech')).toEqual({ feed: 'topic:TECHNOLOGY' });
		expect(googleNewsFromInput('U.S.')).toEqual({ feed: 'topic:NATION' });
		expect(googleNewsFromInput('  climate   change ')).toEqual({ feed: 'search:climate change' });
		expect(googleNewsFromInput('')).toHaveProperty('error');
		expect(googleNewsFromInput('x'.repeat(201))).toEqual({
			error: 'Those search words are too long.'
		});
		expect(googleNewsFromInput('https://example.com/x')).toEqual({
			error: 'That link is not a Google News topic or search.'
		});
	});

	it('names a new source from its topic or search', () => {
		expect(googleNewsName('topic:TECHNOLOGY')).toBe('Google News · Technology');
		expect(googleNewsName('search:climate change')).toBe('Google News · climate change');
		expect(googleNewsName(`topic-id:${topicId}`)).toBe('Google News topic');
	});
});

describe('which plugin takes a pasted link', () => {
	it('takes a Google News link as a Google News source, before the unsupported list', () => {
		expect(detectSource('https://news.google.com/search?q=climate')).toEqual({
			kind: 'google_news',
			feed: 'search:climate'
		});
		// Google's other pages still have no plugin.
		expect(detectSource('https://www.google.com/search?q=x')).toEqual({
			error: 'No plugin found for google.com.'
		});
	});

	it('takes an AniList profile link as an AniList source', () => {
		expect(detectSource('https://anilist.co/user/Reader/')).toEqual({
			kind: 'anilist',
			username: 'reader'
		});
		expect(detectSource('https://anilist.co/anime/1')).toHaveProperty('error');
		// A look-alike host is just a link, not AniList.
		expect(detectSource('https://notanilist.co/user/reader')).toEqual({ kind: 'feed' });
	});

	it('reads the city from an allevents.in link', () => {
		expect(detectSource('https://allevents.in/blacksburg')).toEqual({
			kind: 'allevents',
			city: 'blacksburg'
		});
		expect(detectSource('allevents.in/winston-salem')).toEqual({
			kind: 'allevents',
			city: 'winston-salem'
		});
		// Tracking junk after the city is dropped, not mistaken for it.
		expect(detectSource('https://allevents.in/blacksburg?fbclid=abc')).toEqual({
			kind: 'allevents',
			city: 'blacksburg'
		});
		// The slug the site gave is the city, whole: dashes are part of it.
		expect(detectSource('https://allevents.in/blacksburg-virginia-united-states')).toEqual({
			kind: 'allevents',
			city: 'blacksburg-virginia-united-states'
		});
		// The expanded listing is the same city, and so is a deep event page.
		expect(detectSource('https://allevents.in/blacksburg/all?ref=cityhome_tab')).toEqual({
			kind: 'allevents',
			city: 'blacksburg'
		});
		expect(detectSource('https://allevents.in/blacksburg/e/123456')).toEqual({
			kind: 'allevents',
			city: 'blacksburg'
		});
		expect(detectSource('https://allevents.in/')).toHaveProperty('error');
		expect(detectSource('https://allevents.in/Black%20Burg')).toHaveProperty('error');
	});

	it('takes a bare handle and a substack address as a Substack', () => {
		expect(detectSource('astralcodexten')).toEqual({ kind: 'substack' });
		expect(detectSource('@astralcodexten')).toEqual({ kind: 'substack' });
		expect(detectSource('https://name.substack.com/p/a-post')).toEqual({ kind: 'substack' });
	});

	it('takes every Substack link a reader copies as a Substack (ADR-0077)', () => {
		// A writer's profile, the app's share link, and a post on a custom domain.
		expect(detectSource('https://substack.com/@astralcodexten')).toEqual({ kind: 'substack' });
		expect(detectSource('https://www.substack.com/@caseynewton/posts')).toEqual({
			kind: 'substack'
		});
		expect(detectSource('https://open.substack.com/pub/astralcodexten/p/a-post')).toEqual({
			kind: 'substack'
		});
		expect(detectSource('https://www.slowboring.com/p/a-post?utm_source=x')).toEqual({
			kind: 'substack'
		});
		// A custom domain's home page could be any site: it is still tried as a feed.
		expect(detectSource('https://www.slowboring.com')).toEqual({ kind: 'feed' });
	});

	it('names what to paste for a Substack page that is no publication', () => {
		for (const link of ['https://substack.com/home/post/p-12345', 'https://substack.com/']) {
			expect(detectSource(link)).toEqual({
				error:
					'That Substack link is to a page in the app, not a publication. Paste the publication’s own link, like name.substack.com, or the writer’s profile, substack.com/@name.'
			});
		}
	});

	it('takes any other link as a feed', () => {
		expect(detectSource('https://hnrss.org/frontpage')).toEqual({ kind: 'feed' });
		expect(detectSource('simonwillison.net/atom/everything')).toEqual({ kind: 'feed' });
	});

	it('names a platform that has no plugin yet', () => {
		expect(detectSource('vimeo.com/123')).toEqual({ error: 'No plugin found for vimeo.com.' });
	});

	it('sends a Spotify link to Connect Spotify instead of reading it as a feed', () => {
		for (const link of ['https://open.spotify.com/show/1', 'spotify.com/artist/2']) {
			const result = detectSource(link);
			expect('error' in result && result.error).toMatch(/Spotify is added by connecting/);
		}
	});

	it('groups and explains Spotify sources', () => {
		const spotify = src({ plugin_id: 'spotify', feed_url: null });
		expect(groupOf(spotify)).toEqual({ key: 'music', label: 'Spotify' });
		const failing = { ...spotify, health: 'failed', last_run_status: 'failed' };
		expect(errorNote({ ...failing, last_run_error: 'auth_required' })).toMatch(/connected again/);
	});

	it('refuses common sites that can never be a feed, with no fetch', () => {
		for (const link of [
			'https://www.facebook.com/somepage',
			'https://www.facebook.com/feed',
			'instagram.com/someone',
			'https://www.linkedin.com/in/someone',
			'https://x.com/someone/rss',
			'https://discord.gg/abc',
			'https://www.amazon.com/dp/B000',
			'https://www.google.com/search?q=rss'
		]) {
			expect(detectSource(link)).toHaveProperty('error');
		}
		expect(detectSource('https://www.facebook.com/somepage')).toEqual({
			error: 'No plugin found for facebook.com.'
		});
	});

	it('still tries a blocked site that serves feeds when the address is a feed', () => {
		// Google News's own feeds go to the google_news plugin (ADR-0078); its front
		// page is not a topic or search, so the reader is told what to paste.
		expect(detectSource('https://news.google.com/rss')).toEqual({
			error: 'Pick a topic, like Technology, or type the words to search for.'
		});
		expect(detectSource('https://vimeo.com/channels/staffpicks/videos/rss')).toEqual({
			kind: 'feed'
		});
		// ...but a page on the same site is refused.
		expect(detectSource('https://vimeo.com/someone')).toHaveProperty('error');
	});

	it('takes a YouTube link as a YouTube source, before the unsupported list', () => {
		// ADR-0046: the plugin reads it; a YouTube feed added as a plain feed
		// printed nothing (it has no article text).
		expect(detectSource('https://www.youtube.com/@MKBHD')).toEqual({
			kind: 'youtube',
			url: 'https://www.youtube.com/@mkbhd'
		});
		expect(
			detectSource('https://www.youtube.com/feeds/videos.xml?channel_id=UCBJycsmduvYEL83R_U4JriQ')
		).toEqual({ kind: 'youtube', url: 'https://www.youtube.com/channel/UCBJycsmduvYEL83R_U4JriQ' });
		expect(detectSource('https://www.youtube.com/results?search_query=x')).toHaveProperty('error');
	});

	it('does not mistake a look-alike host for a blocked site', () => {
		expect(detectSource('https://notyoutube.com/feed')).toEqual({ kind: 'feed' });
	});

	it('rejects what is not a link', () => {
		expect(detectSource('')).toEqual({ error: 'Paste a link first.' });
		expect(detectSource('ftp://example.com/feed')).toEqual({
			error: 'That is not a link we can read.'
		});
		expect(detectSource('two words')).toEqual({ error: 'That is not a link we can read.' });
		expect(detectSource('localhost:8000')).toEqual({ error: 'That is not a link we can read.' });
	});
});

describe('a source that reads fine but gives the paper nothing', () => {
	const FEED = 'No full articles in this feed, so it adds nothing to your paper.';

	// One table keyed by plugin id: a quiet plugin source says what it would
	// have printed, and a feed keeps the sentence that is true of a feed.
	const OWN_WORDS: [string, string][] = [
		['all_events', 'No events in your window right now.'],
		['youtube', 'No videos since the last edition.'],
		['anilist', 'Nothing new on this list.']
	];

	for (const [plugin, sentence] of OWN_WORDS) {
		it(`gives a quiet ${plugin} source its own sentence`, () => {
			expect(emptyNote({ health: 'ok', last_run_items: 0, plugin_id: plugin })).toBe(sentence);
		});
	}

	it('keeps the feed sentence for a feed and for a Substack', () => {
		expect(emptyNote({ health: 'ok', last_run_items: 0 })).toBe(FEED);
		expect(emptyNote({ health: 'ok', last_run_items: 0, plugin_id: 'rss' })).toBe(FEED);
		expect(emptyNote({ health: 'ok', last_run_items: 0, plugin_id: 'substack' })).toBe(FEED);
	});

	it('gives a plugin with no wording of its own a sentence about printing', () => {
		expect(emptyNote({ health: 'ok', last_run_items: 0, plugin_id: 'letterboxd' })).toBe(
			'Nothing to print from this source yet.'
		);
	});

	it('never says "articles" about a plugin source', () => {
		for (const plugin_id of ['all_events', 'youtube', 'anilist', 'letterboxd']) {
			expect(emptyNote({ health: 'ok', last_run_items: 0, plugin_id })).not.toMatch(/article/i);
		}
	});

	it('says nothing for a feed with items, one not yet fetched, or one that is failing', () => {
		expect(emptyNote({ health: 'ok', last_run_items: 5 })).toBeNull();
		expect(emptyNote({ health: 'ok', last_run_items: null })).toBeNull();
		expect(emptyNote({ health: 'failed', last_run_items: 0 })).toBeNull();
	});
});

describe('tags typed while adding', () => {
	it('splits on commas, trims each name and drops blanks', () => {
		expect(parseTags('tech, design ,,  ')).toEqual(['tech', 'design']);
		expect(parseTags('#tech, #design')).toEqual(['#tech', '#design']);
	});

	it('gives nothing back for an empty field, so the seed stands', () => {
		expect(parseTags('')).toEqual([]);
		expect(parseTags('   ,  ')).toEqual([]);
	});

	it('names the tag a blank field leaves behind', () => {
		expect(seedTagFor('substack')).toBe('substack');
		expect(seedTagFor('feed')).toBe('feed');
		expect(seedTagFor('allevents')).toBe('all_events');
	});
});
