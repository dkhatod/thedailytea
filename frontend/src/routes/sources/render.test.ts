import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { Source, SourceCatalogItem } from '../../lib/paper/types';
import Home from './+page.svelte';

const PAPER = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

const CATALOG: SourceCatalogItem[] = [
	{
		id: 'platformer',
		name: 'Platformer',
		topic: 'technology',
		description: 'Technology and the platforms that shape it.',
		url: 'https://platformer.news',
		plugin_id: 'substack',
		type_label: 'Substack',
		added_to_paper: false,
		source_id: null
	}
];

const SOURCE: Source = {
	id: 's-1',
	alias: 'platformer',
	name: 'Platformer',
	plugin_id: 'rss',
	tags: ['substack'],
	channels: [],
	feed_url: 'https://platformer.news/feed',
	health: 'ok',
	last_run_status: 'ok',
	last_run_error: null,
	last_run_error_detail: null,
	last_run_at: '2026-10-23T10:00:00Z',
	last_success_at: '2026-10-23T10:00:00Z',
	last_run_items: 5
};

/** The server-rendered HTML of home: what a reader without JavaScript gets. */
function html(
	latest: { id: string; number: number; item_count: number } | null,
	sources: Source[] = [],
	form: object | null = null,
	job: { status: string; error: string | null } | null = null,
	pageLimitFailure = false
): string {
	return render(Home, {
		props: {
			data: {
				paper: { id: PAPER, name: 'My Tea', timezone: 'UTC', as_of: '2026-10-23T10:00:00Z', today: '2026-10-23' },
				sources,
				tags: [],
				catalog: CATALOG,
				plugins: [],
				job,
				pageLimitFailure,
				latest,
				error: null,
				openSettings: null,
				settingsError: null,
				openSetup: null,
				setupLink: null
			},
			form: form as never,
			params: {}
		}
	}).body.replace(/\s+/g, ' ');
}

describe('the sources overview', () => {
	it('shows an unresolved scheduled page-limit failure without a job URL', () => {
		const body = html(null, [], null, null, true);
		expect(body).toContain('page limit');
		expect(body).toContain('Reduce the number of stories');
	});

	it('explains a page-limit failure and how to recover', () => {
		const body = html(null, [], null, { status: 'failed', error: 'edition_page_limit' });
		expect(body).toContain('page limit');
		expect(body).toContain('Reduce the number of stories');
	});

	it('shows the tags a source carries, under its name', () => {
		const page = html(null, [{ ...SOURCE, channels: ['Tech', 'Local'] }]);
		expect(page).toContain('tag-chip');
		expect(page).toContain('Tech');
		expect(page).toContain('Local');
	});

	it('keeps the list free of bulk channel controls', () => {
		// One tag per source for now: a bulk bar crowded the page (TASK-DK0102).
		const page = html(null, [SOURCE]);
		expect(page).not.toContain('?/channels');
		expect(page).not.toContain('Add to selected');
		expect(page).not.toContain('for a channel');
	});

	it('keeps source-management actions on Sources', () => {
		const body = html(null);
		for (const action of ['addSource', 'generate', 'logout']) {
			expect(body).toContain(`action="/sources?/${action}"`);
		}
		expect(body).not.toContain('action="/home');
	});
	it('keeps fetch now and remove on Sources too', () => {
		const body = html(null, [SOURCE]);
		for (const action of ['fetchNow', 'removeSource']) {
			expect(body).toContain(`action="/sources?/${action}"`);
		}
	});
	it('links the edition to its reader page', () => {
		const body = html({ id: 'e-1', number: 3, item_count: 5 });
		expect(body).toContain(`href="/papers/${PAPER}/editions/3"`);
	});
});

describe('the source manager', () => {
	it('lists each source with its status, last successful fetch and actions', () => {
		const body = html(null, [SOURCE]);
		expect(body).toContain('Platformer');
		expect(body).toContain('platformer.news');
		expect(body).toContain('>OK<');
		expect(body).toContain('Last successful fetch');
		expect(body).toContain('Fetch now');
		expect(body).toContain('href="/sources?settings=s-1"');
		expect(body).toContain('action="/sources?/removeSource"');
	});

	it('says Never and Not fetched for a source that has not worked yet', () => {
		const body = html(null, [
			{
				...SOURCE,
				health: 'unknown',
				last_run_status: null,
				last_success_at: null
			}
		]);
		expect(body).toContain('Not fetched');
		expect(body).toContain('Never');
		expect(body).not.toContain('Last error');
	});

	it('tells you when a feed reads fine but adds nothing to the paper', () => {
		const body = html(null, [{ ...SOURCE, last_run_items: 0 }]);
		expect(body).toContain('No full articles in this feed, so it adds nothing to your paper.');
		expect(html(null, [SOURCE])).not.toContain('No full articles');
	});

	it('words an empty plugin source in its own terms, never as a feed', () => {
		// A quiet city is not a broken feed: the row must not borrow the feed's
		// sentence, and it must say what this source would have printed (Q76).
		const city = html(null, [
			{ ...SOURCE, plugin_id: 'all_events', tags: [], feed_url: null, last_run_items: 0 }
		]);
		expect(city).toContain('No events in your window right now.');
		expect(city).not.toContain('No full articles');

		const video = html(null, [
			{ ...SOURCE, plugin_id: 'youtube', tags: [], feed_url: null, last_run_items: 0 }
		]);
		expect(video).toContain('No videos since the last edition.');
		expect(video).not.toContain('No full articles');
	});

	it('explains a failure under its row and keeps the last success', () => {
		const body = html(null, [
			{
				...SOURCE,
				health: 'degraded',
				last_run_status: 'failed',
				last_run_error: 'timeout'
			}
		]);
		expect(body).toContain('Retrying');
		// The line says when it failed, then why, in plain words.
		expect(body).toMatch(
			/Last error \([^)]+\): Timed out\. It will be tried again before your next edition\./
		);
	});

	it('names the status a host answered with, and promises no retry', () => {
		const body = html(null, [
			{
				...SOURCE,
				health: 'failed',
				last_run_status: 'failed',
				last_run_error: 'refused',
				last_run_error_detail: 'http 400'
			}
		]);
		expect(body).toMatch(
			/Last error \([^)]+\): Refused our request \(http 400\)\. Nothing on your side will fix it\./
		);
		expect(body).not.toContain(
			'Refused our request (http 400). Nothing on your side will fix it. It will be tried again'
		);
	});

	it('confirms before removing, and says past editions are kept', () => {
		const body = html(null, [SOURCE]);
		expect(body).toContain('Its posts will not appear in your next edition.');
		expect(body).toContain('Editions you already have are not changed.');
	});

	it('puts sources in a container per platform', () => {
		const body = html(null, [SOURCE, { ...SOURCE, id: 's-2', name: 'HN', tags: [] }]);
		expect(body).toContain('>Substack<');
		expect(body).toContain('>Website feeds<');
		expect(body).toContain('1 creator');
	});

	it('offers a link field and a card for each starter, with no From choice', () => {
		const body = html(null);
		expect(body).toContain('Paste a link');
		expect(body).toContain('name="source"');
		expect(body).not.toContain('name="from"');
		expect(body).toContain('Technology and the platforms that shape it.');
		expect(body).toContain('Showing 1 source');
	});

	it('marks a suggestion the API says is added without heuristics', () => {
		const body = render(Home, {
			props: {
				data: {
					paper: { id: PAPER, name: 'My Tea', timezone: 'UTC', as_of: '2026-10-23T10:00:00Z', today: '2026-10-23' },
					sources: [SOURCE],
					tags: [],
					catalog: [{ ...CATALOG[0], added_to_paper: true, source_id: 's-1' }],
					plugins: [],
					job: null,
					pageLimitFailure: false,
					latest: null,
					error: null,
					openSettings: null,
					settingsError: null,
					openSetup: null,
					setupLink: null
				},
				form: null,
				params: {}
			}
		}).body.replace(/\s+/g, ' ');
		expect(body).toContain('>Added<');
		expect(body).toContain('disabled');
	});

	it('shows the add error and keeps what was typed', () => {
		const body = html(null, [], {
			action: 'addSource',
			message: 'That is not a source we can follow.',
			source: 'ftp://nope'
		});
		expect(body).toContain('That is not a source we can follow.');
		expect(body).toContain('value="ftp://nope"');
	});

	it('says Following for a new add and Already following when nothing changed', () => {
		const fresh = html(null, [], { action: 'addSource', added: 'Doomberg', already: false });
		expect(fresh).toMatch(/Following <strong[^>]*>Doomberg<\/strong>/);
		expect(fresh).not.toContain('Already following');
		const same = html(null, [], { action: 'addSource', added: 'Doomberg', already: true });
		expect(same).toMatch(/Already following <strong[^>]*>Doomberg<\/strong>/);
	});

	it('adds no extra row after a fetch that finished on a healthy source', () => {
		const body = html(null, [SOURCE], { action: 'fetchNow', id: 's-1', finished: true });
		expect(body).not.toContain('Still fetching.');
		expect(body).not.toContain('Last error');
	});

	it('shows a message under the row whose Fetch now did not finish', () => {
		const body = html(null, [SOURCE], {
			action: 'fetchNow',
			id: 's-1',
			finished: false
		});
		expect(body).toContain('Still fetching.');
	});
});
