import { describe, expect, it } from 'vitest';
import {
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
	parseTags,
	seedTagFor,
	setupPlugins,
	statusLabel
} from './sources';
import type { PluginOut, Source } from './types';

describe('plugins that get a generic setup card', () => {
	const plugin = (id: string): PluginOut => ({
		id,
		name: id,
		version: '1.0.0',
		config_schema: {},
		timeout_s: 30
	});

	it('leaves out substack, which has its own platform (ADR-0043)', () => {
		// Kept in, it would be a second "Substack" platform with the same key,
		// and a setup card that adds a Substack around its own add flow.
		const ids = setupPlugins([plugin('all_events'), plugin('rss'), plugin('substack')]).map(
			(p) => p.id
		);
		expect(ids).toEqual(['all_events', 'rss']);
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

describe('last successful fetch', () => {
	it('says Never before the first success', () => {
		expect(lastSuccessText(null, () => 'x')).toBe('Never');
	});

	it('formats a time with the given formatter', () => {
		expect(lastSuccessText('2026-10-23T10:00:00Z', (d) => String(d.getUTCHours()))).toBe('10');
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
			feed_url: 'https://platformer.news/feed'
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
			src({ id: '2', plugin_id: 'all_events' }),
			src({ id: '3' }),
			src({ id: '4', tags: ['substack'] })
		]);
		expect(groups.map((g) => [g.label, g.sources.length])).toEqual([
			['Substack', 2],
			['Local events', 1],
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
		feed_url: 'https://platformer.news/feed'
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

describe('which plugin takes a pasted link', () => {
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

	it('takes any other link as a feed', () => {
		expect(detectSource('https://hnrss.org/frontpage')).toEqual({ kind: 'feed' });
		expect(detectSource('simonwillison.net/atom/everything')).toEqual({ kind: 'feed' });
	});

	it('names a platform that has no plugin yet', () => {
		expect(detectSource('https://www.youtube.com/@someone')).toEqual({
			error: 'No plugin found for youtube.com.'
		});
		expect(detectSource('vimeo.com/123')).toEqual({ error: 'No plugin found for vimeo.com.' });
		expect(detectSource('https://open.spotify.com/show/1')).toEqual({
			error: 'No plugin found for open.spotify.com.'
		});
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
		expect(detectSource('https://www.youtube.com/feeds/videos.xml?channel_id=UCabc')).toEqual({
			kind: 'feed'
		});
		expect(detectSource('https://news.google.com/rss')).toEqual({ kind: 'feed' });
		expect(detectSource('https://vimeo.com/channels/staffpicks/videos/rss')).toEqual({
			kind: 'feed'
		});
		// ...but a page on the same site is refused.
		expect(detectSource('https://www.youtube.com/@someone')).toHaveProperty('error');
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

describe('a feed that reads fine but gives the paper nothing', () => {
	it('says so, plainly', () => {
		expect(emptyNote({ health: 'ok', last_run_items: 0 })).toBe(
			'No full articles in this feed, so it adds nothing to your paper.'
		);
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
